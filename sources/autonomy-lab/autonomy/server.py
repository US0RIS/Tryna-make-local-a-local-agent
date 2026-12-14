import os,time,json,threading
from pathlib import Path
from fastapi import FastAPI,HTTPException
from fastapi.responses import FileResponse,HTMLResponse
from fastapi.staticfiles import StaticFiles
from .lab import Lab
from .tasks import generate
from .corpus import inventory,export_episodes
from .broad_tasks import FAMILIES,HELDOUT
from .gui_tasks import FAMILIES as GUI

ROOT=Path(os.environ.get('AUTONOMY_DATA',str(Path.home()/'.autonomy-lab')))
lab=Lab(ROOT)
app=FastAPI(title='Autonomy Lab',docs_url='/api/docs')
static=Path(__file__).resolve().parent.parent/'static'
app.mount('/static',StaticFiles(directory=static),name='static')

def safe(f):
    try: return f()
    except Exception as e: raise HTTPException(400,str(e)) from e
@app.get('/')
def home(): return FileResponse(static/'index.html')
@app.get('/api/state')
def state():
    s=lab.state(); s['settings']={**s['settings'],'vms':[{k:v for k,v in vm.items() if k!='password'}|{'password_set':bool(vm.get('password'))} for vm in s['settings']['vms']]}; return s
@app.get('/api/agent/{aid}')
def agent(aid:str):
    if aid not in lab.agents: raise HTTPException(404)
    with lab.lock: return {k:v for k,v in lab.agents[aid].items() if k!='trajectory'}
@app.get('/api/agent/{aid}/frame')
def frame(aid:str,name:str='live'):
    a=lab.agents.get(aid)
    if not a: raise HTTPException(404)
    root=lab.root/'episodes'/aid
    if name=='live': p=root/'live.png' if a.get('status') in ('running','paused') and (root/'live.png').exists() else root/a.get('frame','missing.png')
    else:
        import re
        if not re.fullmatch(r'frame-\d{4}\.png',name): raise HTTPException(400)
        p=root/name
    if not p.is_file(): raise HTTPException(404)
    return FileResponse(p,media_type='image/png',headers={'Cache-Control':'no-store'})
@app.post('/api/task/generate')
def generated(spec:dict): return safe(lambda:generate(int(spec.get('seed',0)),int(spec.get('level',1)),bool(spec.get('heldout',False)),spec.get('family')))
@app.get('/api/corpus')
def corpora():return {**inventory(),'families':FAMILIES,'gui_families':GUI,'heldout_families':HELDOUT}
@app.post('/api/corpus/export')
def export(s:dict):
    with lab.lock:
        import copy
        ids=s.get('agents');selected=[copy.deepcopy(a) for a in lab.agents.values() if ids is None or a['id'] in ids]
    return safe(lambda:export_episodes(lab.root,s['name'],selected))
@app.post('/api/run')
def run(spec:dict): return safe(lambda:lab.start(spec))
@app.post('/api/agent/{aid}/control')
def control(aid:str,spec:dict):
    a=lab.agents.get(aid)
    if not a: raise HTTPException(404)
    op=spec.get('action')
    if op=='stop' and aid in lab.stops: lab.stops[aid].set(); lab.event(a,'system','Stop requested')
    elif op=='pause' and a['status']=='running': lab.change(a,status='paused')
    elif op=='resume' and a['status']=='paused': lab.change(a,status='running')
    elif op=='grade' and a['status'] in ('unverified','awaiting_input','failed','passed'):
        if a['mode']=='training': raise HTTPException(400,'Cannot alter an online training reward')
        lab.change(a,status='passed' if spec.get('passed') else 'failed',human_override=True,detail='Human assessment: '+str(spec.get('reason',''))); lab.event(a,'human','Manual grade recorded')
    elif op=='continue' and a['mode']=='personal' and a['status'] in ('interrupted','awaiting_input','unverified','failed','stopped'):
        s=a['spec'].copy(); s['initial']={}; s['objective']=a['objective']+'\nPrevious episode '+aid+' status: '+a['status']+'. Continue in the existing VM. User update: '+str(spec.get('message','')); return safe(lambda:lab.start(s))
    else: raise HTTPException(400,'Action not allowed for current state')
    return {'ok':True}
@app.post('/api/model/init')
def initialize(s:dict): return safe(lambda:lab.initialize(s['name'],s.get('preset','small'),int(s.get('seed',42)),s.get('tokenizer')))
@app.post('/api/model/train')
def train(s:dict): return safe(lambda:lab.launch_training(s))
@app.post('/api/model/stop')
def stop_train():
    if getattr(lab,'train_stop',None): lab.train_stop.set()
    return {'ok':True}
@app.post('/api/settings')
def settings(s:dict):
    with lab.lock:
        if lab.vm_busy or lab.model_job or any(a['status'] in ('running','queued','paused','verifying') for a in lab.agents.values()): raise HTTPException(400,'Stop current runs before editing settings')
        prev={v['name']:v for v in lab.settings['vms']}; vms=s.get('vms',lab.settings['vms']); names=set()
        for v in vms:
            if not v.get('name') or not v.get('user') or v['name'] in names: raise HTTPException(400,'VM names must be unique; username required')
            names.add(v['name']); v.pop('password_set',None)
            if not v.get('password'): v['password']=prev.get(v['name'],{}).get('password','')
        s['vms']=vms; lab.settings.update(s); lab.set_setting('config',lab.settings); lab.models.clear(); return {'ok':True}
@app.get('/api/memory')
def memory():
    with lab.lock: return [dict(r) for r in lab.db.execute('SELECT * FROM memory ORDER BY created DESC')]
@app.post('/api/memory')
def remember(s:dict): lab.remember(s.get('text','')); return {'ok':True}
@app.delete('/api/memory/{mid}')
def forget(mid:int):
    with lab.lock,lab.db: lab.db.execute('DELETE FROM memory WHERE id=?',(mid,)); return {'ok':True}
@app.post('/api/jobs')
def job(s:dict): return safe(lambda:{'id':lab.add_job(s['spec'],float(s.get('due',time.time())),max(0,float(s.get('interval',0))))})
@app.delete('/api/jobs/{jid}')
def delete_job(jid:str):
    with lab.lock,lab.db: lab.db.execute('DELETE FROM jobs WHERE id=?',(jid,)); return {'ok':True}
