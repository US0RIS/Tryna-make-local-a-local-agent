import base64, concurrent.futures, copy, json, os, random, sqlite3, threading, time, traceback, uuid
from pathlib import Path
import httpx
import torch
from .model import Config,Model,device_for,load,save,train_rows,TOK
from .environments import Workspace,VBox
from .tasks import generate,verify
from .corpus import BUNDLED,GUI_BUNDLED,rows as corpus_rows,text_rows,sample_bundled

from .protocol import prompt
def uid(): return uuid.uuid4().hex[:12]
class Lab:
    def __init__(self,root):
        torch.set_num_threads(max(1,int(os.environ.get('AUTONOMY_CPU_THREADS','4')))); self.root=Path(root).resolve(); self.root.mkdir(parents=True,exist_ok=True); self.lock=threading.RLock(); self.gpu=threading.RLock(); self.pool=concurrent.futures.ThreadPoolExecutor(max_workers=10); self.agents={}; self.runs={}; self.models={}; self.stops={}; self.vm_busy=set(); self.model_job=None; self.shutdown=False
        self.db=sqlite3.connect(self.root/'lab.sqlite3',check_same_thread=False); self.db.row_factory=sqlite3.Row
        with self.db:
            self.db.executescript('CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY, data TEXT); CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT); CREATE TABLE IF NOT EXISTS memory(id INTEGER PRIMARY KEY, text TEXT, created REAL); CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, spec TEXT, due REAL, interval REAL, active INTEGER);')
        for row in self.db.execute('SELECT data FROM records'):
            try:
                a=json.loads(row[0]);
                if a['status'] in ('queued','running','paused','verifying'): a['status']='interrupted'; a['detail']='Host process stopped before verification'; self.persist(a)
                self.agents[a['id']]=a
            except Exception: pass
        self.settings=self.get_setting('config',{'vms':[],'teacher_url':'http://127.0.0.1:11434','teacher_model':'qwen3.8:27b','device':'auto','deployment_model':'','deployment_vm':''})
        self.training=self.get_setting('training',{'status':'idle','metrics':[]});
        if self.training.get('status')=='running': self.training['status']='interrupted'
        threading.Thread(target=self.scheduler,daemon=True).start()
    def get_setting(self,k,default):
        row=self.db.execute('SELECT value FROM settings WHERE key=?',(k,)).fetchone(); return json.loads(row[0]) if row else default
    def set_setting(self,k,v):
        with self.lock,self.db: self.db.execute('INSERT OR REPLACE INTO settings VALUES (?,?)',(k,json.dumps(v)))
    def persist(self,a):
        with self.lock,self.db: self.db.execute('INSERT OR REPLACE INTO records VALUES (?,?)',(a['id'],json.dumps(a)))
    def event(self,a,kind,text,**extra):
        with self.lock:
            a['events'].append({'time':time.time(),'kind':kind,'text':str(text),**extra}); self.persist(a)
    def change(self,a,**kw):
        with self.lock: a.update(kw); self.persist(a)
    def checkpoints(self):
        return [{'name':x.stem,'bytes':x.stat().st_size,'modified':x.stat().st_mtime} for x in sorted((self.root/'checkpoints').glob('*.pt'))]
    def ckpath(self,name):
        if not name or not all(c.isalnum() or c in '-_' for c in name): raise ValueError('Invalid checkpoint name')
        return self.root/'checkpoints'/f'{name}.pt'
    def getmodel(self,name):
        path=self.ckpath(name); key=(name,path.stat().st_mtime); device=device_for(self.settings.get('device','auto'))
        if key not in self.models:
            self.models.clear(); self.models[key]=load(path,device)[0]
        return self.models[key],device
    def make_env(self,a,vm=None):
        root=self.root/'episodes'/a['id']; root.mkdir(parents=True,exist_ok=True)
        return VBox(root,vm) if vm else Workspace(root/'workspace')
    def setup(self,env,spec,reset=True):
        if reset: env.reset()
        elif isinstance(env,VBox): env.start(); env.guest('mkdir -p '+env.quote(env.base))
        for p,text in spec.get('initial',{}).items(): env.write(p,text)
        if spec.get('fixture')=='tk-ui':
            if env.kind!='virtualbox':raise ValueError('Graphical fixtures require a VM')
            from .gui_tasks import APP
            if spec['initial'].get('ui.py')!=APP:raise ValueError('Modified graphical fixture rejected')
            env.guest('cd '+env.quote(env.base)+' && rm -f .gui-ready && export DISPLAY=:0 XAUTHORITY="$HOME/.Xauthority"; cd '+env.quote(env.base)+' && nohup python3 ui.py </dev/null >ui.log 2>&1 &')
            deadline=time.monotonic()+25
            while not env.exists('.gui-ready') and time.monotonic()<deadline:time.sleep(.5)
            if not env.exists('.gui-ready'):raise RuntimeError('GUI fixture did not launch; install python3-tk and check Xorg session')
    def start(self,spec):
        spec=copy.deepcopy(spec); count=int(spec.get('count',1)); backend=spec.get('backend','workspace'); mode=spec.get('mode','evaluation'); policy=spec.get('policy','student'); name=spec.get('checkpoint',''); personal=mode=='personal'
        if spec.get('required_backend') and backend!=spec['required_backend']:raise ValueError('This task requires '+spec['required_backend'])
        if not 1<=count<=8: raise ValueError('Agent count must be 1–8')
        if mode not in ('evaluation','demonstration','training','personal'): raise ValueError('Invalid mode')
        if personal and (policy!='student' or backend!='virtualbox' or count!=1): raise ValueError('Personal mode requires one real VM and local student checkpoint')
        if policy not in ('student','teacher','reference'): raise ValueError('Unknown policy')
        if policy=='student' and not self.ckpath(name).is_file(): raise ValueError('Create or select a checkpoint first')
        if policy=='reference' and not spec.get('reference'): raise ValueError('Reference policy is only for generated tasks')
        if mode=='demonstration' and (policy not in ('teacher','reference') or not spec.get('checks') or spec.get('heldout')): raise ValueError('Demonstrations require verified non-held-out teacher or reference episodes')
        if mode=='training' and policy!='student': raise ValueError('Online training requires student policy')
        if mode=='training' and (float(spec.get('temperature',.8))<=0 or count<2 or not spec.get('checks') or spec.get('heldout')): raise ValueError('Online training needs >=2 agents, verifiable checks, and non-held-out tasks')
        if not isinstance(spec.get('initial',{}),dict) or not isinstance(spec.get('checks',[]),list): raise ValueError('Invalid initial files or checks')
        if not spec.get('objective','').strip(): raise ValueError('Objective required')
        if any(not isinstance(c,dict) or c.get('kind') not in ('exists','absent','sha','contains','equals','command') for c in spec.get('checks',[])): raise ValueError('Invalid check type')
        if not 1<=int(spec.get('max_steps',20))<=200: raise ValueError('Max steps must be 1–200')
        run=uid(); ids=[]; assigned=[]
        with self.lock:
            if policy=='student' and self.model_job: raise ValueError('Another training job is active')
            if mode=='training' and any(x['status'] in ('queued','running','paused','verifying') and x['policy']=='student' for x in self.agents.values()): raise ValueError('Wait for active student rollouts before starting online training')
            if backend=='virtualbox':
                available=[v for v in self.settings.get('vms',[]) if v['name'] not in self.vm_busy and bool(v.get('persistent',False))==personal]
                if personal: available=[v for v in available if v['name']==self.settings.get('deployment_vm')]
                if len(available)<count: raise ValueError(f'Only {len(available)} idle compatible VMs; configure distinct guests first')
                assigned=available[:count]; self.vm_busy.update(v['name'] for v in assigned)
            elif backend=='workspace': assigned=[None]*count
            else: raise ValueError('Unknown environment')
            if mode=='training':
                self.model_job=run; self.update_training(status='running',metrics=[],detail='Collecting online rollouts',run=run)
            for i in range(count):
                aid=uid(); a={'id':aid,'run':run,'index':i+1,'objective':spec['objective'],'status':'queued','events':[],'steps':0,'created':time.time(),'mode':mode,'policy':policy,'checkpoint':name,'backend':backend,'vm':assigned[i]['name'] if assigned[i] else None,'spec':{k:v for k,v in spec.items() if k!='reference'},'screen':False,'reward':None,'checks':[],'detail':'','trajectory':[]}; self.agents[aid]=a; self.stops[aid]=threading.Event(); self.persist(a); ids.append(aid)
            self.runs[run]=ids
        futures=[self.pool.submit(self.episode,self.agents[aid],spec,vm) for aid,vm in zip(ids,assigned)]
        if mode=='training': threading.Thread(target=self.online,args=(run,ids,futures,name),daemon=True).start()
        return {'run':run,'agents':ids}
    def take_screen(self,a,env,step):
        if env.kind!='virtualbox': return None
        try:
            p=self.root/'episodes'/a['id']/f'frame-{step:04d}.png'; env.screen(p); self.change(a,screen=True,frame=p.name); return str(p)
        except Exception as e: self.event(a,'warning','Screenshot unavailable: '+str(e)); return None
    def live_capture(self,a,env,done):
        while not done.wait(1.5):
            try:
                p=self.root/'episodes'/a['id']/'live-tmp.png'; env.screen(p); os.replace(p,p.with_name('live.png')); self.change(a,screen=True,live=True)
            except Exception: pass
    def episode(self,a,spec,vm):
        env=None; done=threading.Event(); capture=None
        try:
            self.change(a,status='running',started=time.time()); env=self.make_env(a,vm); self.setup(env,spec,reset=a['mode']!='personal'); self.event(a,'system','Environment ready: '+env.kind)
            if env.kind=='virtualbox':
                capture=threading.Thread(target=self.live_capture,args=(a,env,done),daemon=True); capture.start()
            obs=env.act({'action':'observe'}); hist=''; personal=a['mode']=='personal'; start=time.monotonic(); max_steps=int(spec.get('max_steps',20)); deadline=float(spec.get('time_limit',600)); reference=spec.get('reference',[])
            if personal:
                obs+='\nPersistent memory:\n'+self.recall(a['objective'])
            for i in range(max_steps):
                if self.stops[a['id']].is_set() or time.monotonic()-start>deadline: break
                while a.get('status')=='paused' and time.monotonic()-start<=deadline and not self.stops[a['id']].wait(.25): pass
                if self.stops[a['id']].is_set() or time.monotonic()-start>deadline: break
                frame=self.take_screen(a,env,i); p=prompt(a['objective'],obs,hist,env.kind,personal); prefix=tokens=None
                if a['policy']=='reference': text=json.dumps(reference[min(i,len(reference)-1)],ensure_ascii=False,separators=(',',':'))
                elif a['policy']=='teacher': text=self.teacher(p,frame)
                else:
                    with self.gpu:
                        m,dev=self.getmodel(a['checkpoint']); text,prefix,tokens=m.generate(p,dev,image=frame,max_new=int(spec.get('max_tokens',256)),temperature=float(spec.get('temperature',.8)),on_token=lambda s:self.change(a,stream=s))
                self.event(a,'action',text,frame=Path(frame).name if frame else None); self.change(a,steps=i+1,stream='')
                row={'prompt':p,'response':text,'image':frame,'prefix':prefix,'tokens':tokens,'temperature':float(spec.get('temperature',.8))}
                with self.lock: a['trajectory'].append(row); self.persist(a)
                try:
                    clean=text.strip();
                    if clean.startswith('```'): clean=clean.strip('`').removeprefix('json').strip()
                    action=json.loads(clean); k=action['action']
                    if k=='finish': self.event(a,'finish',action.get('message','')); self.change(a,claim=True); break
                    if k=='ask': self.event(a,'question',action.get('message','')); self.change(a,claim=False,question=action.get('message','')); break
                    if k in ('recall','remember','schedule'):
                        if not personal: raise ValueError('Persistent services only in personal mode')
                        if k=='recall': obs=self.recall(action['query'])
                        elif k=='remember': self.remember(action['text']); obs='Memory saved'
                        else: self.add_job({'objective':action['objective'],'mode':'personal','backend':'virtualbox','policy':'student','checkpoint':a['checkpoint'],'count':1},time.time()+max(60,int(action['delay_seconds'])),0); obs='Scheduled'
                    else: obs=str(env.act(action))
                except Exception as e: obs='ERROR: '+str(e)
                self.event(a,'observation',obs); hist=(hist+'\n'+text+' => '+obs[-500:])[-3500:]
            self.change(a,status='verifying'); self.take_screen(a,env,max_steps+1); checks=verify(env,spec.get('checks',[])); passed=bool(checks) and all(x['passed'] for x in checks); reward=sum(x['passed'] for x in checks)/len(checks) if checks else None
            if self.stops[a['id']].is_set(): status='stopped'
            elif checks: status='passed' if passed else 'failed'
            elif a.get('question'): status='awaiting_input'
            else: status='unverified'
            self.change(a,status=status,checks=checks,reward=reward,finished=time.time(),detail='Independent checks passed' if passed else 'Independent checks failed' if checks else 'No objective verifier supplied; manual assessment required')
            self.event(a,'result',a['detail'])
        except Exception as e: self.change(a,status='error',detail=str(e),finished=time.time()); self.event(a,'error',str(e))
        finally:
            done.set()
            if capture: capture.join(timeout=25)
            if env: env.close()
            if vm:
                with self.lock: self.vm_busy.discard(vm['name'])
    def teacher(self,p,frame):
        msg={'role':'user','content':p};
        if frame and self.settings.get('teacher_vision',True): msg['images']=[base64.b64encode(Path(frame).read_bytes()).decode()]
        with self.gpu:
            r=httpx.post(self.settings['teacher_url'].rstrip('/')+'/api/chat',json={'model':self.settings['teacher_model'],'messages':[msg],'stream':False,'format':'json','options':{'temperature':.4,'num_predict':512}},timeout=180); r.raise_for_status(); return r.json()['message']['content']
    def online(self,run,ids,futures,name):
        try:
            for f in futures: f.result()
            aa=[self.agents[i] for i in ids if self.agents[i]['status'] in ('passed','failed')]; rewards=[a['reward'] for a in aa]; mean=sum(rewards)/len(rewards) if rewards else 0; sd=(sum((r-mean)**2 for r in rewards)/len(rewards))**.5 if rewards else 0
            if sd<1e-8: self.update_training(status='no_update',detail='Identical rewards; no relative learning signal',run=run); return
            rows=[]
            for a in aa:
                for row in a['trajectory']:
                    if row['tokens']: rows.append(dict(row,advantage=(a['reward']-mean)/(sd+1e-6)))
            self.do_train(name,name+'-rl-'+run,rows,'rl',1,3e-5)
        except Exception as e: self.update_training(status='error',detail=str(e))
        finally:
            with self.lock: self.model_job=None
    def update_training(self,**kwargs):
        with self.lock: self.training.update(kwargs); self.set_setting('training',self.training)
    def initialize(self,name,preset,seed,tokenizer=None):
        with self.lock:
            if self.model_job: raise ValueError('Training in progress')
            path=self.ckpath(name)
            if path.exists(): raise ValueError('Checkpoint already exists')
            torch.manual_seed(seed)
            from .tokenizer import BPETokenizer
            if tokenizer=='byte' or (preset=='smoke' and not tokenizer):tok=None
            else:
                path_token=Path(tokenizer) if tokenizer and tokenizer!='bundled' else BUNDLED.parent/'tokenizer.json'
                tok=BPETokenizer(json.loads(path_token.read_text(encoding='utf8'))['merges'])
            m=Model(Config.preset(preset),tok); save(m,path,extra={'seed':seed,'origin':'random'}); return {'name':name,'parameters':sum(p.numel() for p in m.parameters()),'vocab_size':m.tok.vocab_size}
    def launch_training(self,spec):
        with self.lock:
            if self.model_job or any(a['status'] in ('queued','running','paused','verifying') and a['policy']=='student' for a in self.agents.values()): raise ValueError('Wait for current student runs or training')
            name=spec['checkpoint']; output=spec['output'];
            if not self.ckpath(name).exists() or self.ckpath(output).exists(): raise ValueError('Missing source or output already exists')
            self.model_job=uid(); self.train_stop=threading.Event(); self.update_training(status='running',metrics=[],detail='Preparing dataset',source=name,output=output)
        self.pool.submit(self.prepare_train,spec); return {'job':self.model_job}
    def prepare_train(self,spec):
        try:
            rows=[]; n=min(10000,max(0,int(spec.get('examples',100))))
            if int(spec.get('level',2))>2:raise ValueError('Live terminal/GUI tasks must be collected in a VM; use bundled corpus or verified episodes for training')
            for i in range(n):
                if self.train_stop.is_set(): break
                task=generate(int(spec.get('seed',0))+i,int(spec.get('level',2))); env=Workspace(self.root/'data'/'generator'); env.reset(); self.setup(env,task,False); obs=env.list(); hist=''
                for action in task['reference']:
                    response=json.dumps(action,separators=(',',':'),ensure_ascii=False); rows.append({'prompt':prompt(task['objective'],obs,hist,env.kind),'response':response});
                    if action['action']=='finish': break
                    obs=str(env.act(action)); hist=(hist+'\n'+response+' => '+obs)[-3500:]
                if not all(x['passed'] for x in verify(env,task['checks'])): raise RuntimeError('Reference verification failed')
            if spec.get('include_episodes'):
                with self.lock:
                    for a in self.agents.values():
                        if a['status']=='passed' and a['mode']!='evaluation' and not a['spec'].get('heldout') and not a.get('human_override') and a['mode']!='personal': rows.extend(a['trajectory'])
            seed=int(spec.get('seed',0))
            for source,field in [(BUNDLED,'bundled_rows'),(GUI_BUNDLED,'gui_rows')]:
                count=int(spec.get(field,0))
                if count<0 or count>1000000:raise ValueError('Corpus row limit must be 0–1,000,000')
                if count:
                    self.update_training(detail='Sampling '+source.name)
                    rows.extend(sample_bundled(count,seed,source))
            if spec.get('corpus'):
                path=Path(spec['corpus']);limit=int(spec.get('import_rows',200000))
                if not path.is_file():raise ValueError('Corpus file not found')
                if limit<1 or limit>1000000:raise ValueError('Import row limit must be 1–1,000,000')
                if path.name.endswith(('.jsonl','.jsonl.gz')):rows.extend(corpus_rows(path,limit=limit,skip=max(0,int(spec.get('import_skip',0)))))
                else:rows.extend(text_rows(path,limit=limit,chunk=256))
            if not rows: raise ValueError('No training data')
            random.Random(int(spec.get('seed',0))).shuffle(rows); self.do_train(spec['checkpoint'],spec['output'],rows,'sft',int(spec.get('epochs',1)),float(spec.get('lr',.0003)),self.train_stop,activation_checkpointing=bool(spec.get('activation_checkpointing',False)),resume_optimizer=bool(spec.get('resume_optimizer',False)))
        except Exception as e: self.update_training(status='error',detail=str(e))
        finally:
            with self.lock: self.model_job=None
    def do_train(self,name,output,rows,mode,epochs,lr,stop=None,activation_checkpointing=False,resume_optimizer=False):
        self.update_training(status='running',metrics=[],detail=f'{len(rows)} examples',source=name,output=output)
        def cb(m):
            if m['step']==1 or m['step']%10==0:
                self.training['metrics'].append(m); self.training['metrics']=self.training['metrics'][-2000:]; self.update_training(detail=f"Processed {m['step']} examples")
        with self.gpu:
            self.models.clear(); dev=device_for(self.settings.get('device','auto')); m,ck=load(self.ckpath(name),dev); m.activation_checkpointing=activation_checkpointing; optimizer=None
            if resume_optimizer and ck.get('optimizer'):
                optimizer=torch.optim.AdamW(m.parameters(),lr=lr);optimizer.load_state_dict(ck['optimizer'])
                for group in optimizer.param_groups:group['lr']=lr
            opt,stats=train_rows(m,rows,dev,optimizer=optimizer,epochs=max(1,min(epochs,20)),lr=lr,callback=cb,stop=stop.is_set if stop else None,mode=mode); save(m,self.ckpath(output),ck.get('step',0)+stats['examples'],opt,{'parent':name,'mode':mode,'stats':stats}); del m,opt
            if dev.type=='cuda': torch.cuda.empty_cache()
        self.update_training(status='stopped' if stop and stop.is_set() else 'complete',detail='Checkpoint saved',stats=stats)
    def recall(self,query):
        words=set(query.lower().split());
        with self.lock: rows=self.db.execute('SELECT text FROM memory ORDER BY created DESC LIMIT 2000').fetchall()
        return '\n'.join(sorted((r[0] for r in rows),key=lambda t:len(words&set(t.lower().split())),reverse=True)[:8])[:3000]
    def remember(self,text):
        with self.lock,self.db: self.db.execute('INSERT INTO memory(text,created) VALUES (?,?)',(str(text)[:10000],time.time()))
    def add_job(self,spec,due,interval):
        if spec.get('mode')!='personal': raise ValueError('Schedules are for persistent personal agents')
        jid=uid()
        with self.lock,self.db: self.db.execute('INSERT INTO jobs VALUES (?,?,?,?,1)',(jid,json.dumps(spec),due,interval))
        return jid
    def jobs(self):
        with self.lock: return [dict(r,spec=json.loads(r['spec'])) for r in self.db.execute('SELECT * FROM jobs ORDER BY due')]
    def scheduler(self):
        while not self.shutdown:
            try:
                for job in self.jobs():
                    if job['active'] and job['due']<=time.time():
                        try: self.start(job['spec'])
                        except Exception: continue # retain due item while VM busy / not configured
                        with self.lock,self.db:
                            self.db.execute('UPDATE jobs SET active=?,due=? WHERE id=?',(1 if job['interval'] else 0,time.time()+job['interval'],job['id']))
            except Exception: pass
            time.sleep(3)
    def state(self):
        with self.lock:
            agents=[{k:v for k,v in a.items() if k not in ('trajectory','events','spec')}|{'events_count':len(a['events'])} for a in self.agents.values()]; agents.sort(key=lambda a:a['created'],reverse=True)
            return {'agents':agents[:200],'training':self.training,'checkpoints':self.checkpoints(),'settings':self.settings,'jobs':self.jobs(),'cuda':torch.cuda.is_available()}
