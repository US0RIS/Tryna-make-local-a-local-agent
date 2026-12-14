"""Rebuild original terminal corpus on Linux/WSL. Runs only bundled, trusted
reference commands in temporary workspaces. Never runs model/imported commands.
Not a security sandbox: rebuild inside a disposable Linux VM if desired.
"""
import argparse,collections,gzip,hashlib,json,os,subprocess,sys,tempfile,concurrent.futures
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from autonomy.broad_tasks import FAMILIES,task
from autonomy.tasks import generate,verify
from autonomy.environments import Workspace
from autonomy.protocol import prompt
class TrustedReferenceWorkspace(Workspace):
    def act(self,a):
        if a['action']=='shell':
            p=subprocess.run(['/bin/bash','-c',a['command']],cwd=self.root,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=15,env={**os.environ,'LC_ALL':'C','PYTHONDONTWRITEBYTECODE':'1'})
            if p.returncode:raise RuntimeError(p.stdout)
            return p.stdout[-16000:] or '(no output)'
        return super().act(a)
def execute(t):
    with tempfile.TemporaryDirectory() as d:
        env=TrustedReferenceWorkspace(Path(d)/'work')
        for name,v in t['initial'].items():env.write(name,v)
        obs=env.list();hist='';trajectory=[]
        for action in t['reference']:
            response=json.dumps(action,ensure_ascii=False,separators=(',',':'))
            trajectory.append({'prompt':prompt(t['objective'],obs,hist,'virtualbox' if isinstance(t['family'],str) else 'workspace'),'response':response,'family':str(t['family']),'seed':t['seed'],'split':'train','provenance':'bundled deterministic reference executed on Linux workspace','episode':f"{t['family']}:{t['seed']}"})
            if action['action']=='finish':break
            obs=str(env.act(action));hist=(hist+'\n'+response+' => '+obs[-500:])[-3500:]
        verdict=verify(env,t['checks'])
        if not all(x['passed'] for x in verdict):raise RuntimeError((t['family'],t['seed'],verdict))
        return t,trajectory

def main():
    p=argparse.ArgumentParser();p.add_argument('--per-family',type=int,default=128);p.add_argument('--basic',type=int,default=2000);p.add_argument('--workers',type=int,default=8);p.add_argument('--output',default=str(Path(__file__).resolve().parents[1]/'corpus'));a=p.parse_args();out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    counts=collections.Counter();cats=collections.Counter();unique=set();total=0;bytes_=0;episodes=0
    dest=out/'computer-use.jsonl.gz';tmp=dest.with_suffix('.tmp')
    tasks=[task(fam,1000000+idx*10000+i) for idx,fam in enumerate(FAMILIES) for i in range(a.per_family)]
    tasks += [generate(2000000+i,2) for i in range(a.basic)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool,gzip.open(tmp,'wt',encoding='utf8',compresslevel=6) as f:
        for t,trajectory in pool.map(execute,tasks):
            episode_key=hashlib.sha256(json.dumps([t['objective'],t['initial'],t['reference']],sort_keys=True).encode()).hexdigest()
            if episode_key in unique:continue
            unique.add(episode_key);episodes+=1;counts[str(t['family'])]+=1;cats[t.get('category','basic')]+=1
            for row in trajectory:
                f.write(json.dumps(row,ensure_ascii=False,separators=(',',':'))+'\n');total+=1;bytes_+=len(row['prompt'].encode())+len(row['response'].encode())
            if episodes%100==0: print('Verified episodes:',episodes,flush=True)
    os.replace(tmp,dest)
    manifest={'version':2,'available':True,'episodes':episodes,'action_rows':total,'byte_tokens_before_context_truncation':bytes_,'families':dict(counts),'categories':dict(cats),'sha256':hashlib.sha256(dest.read_bytes()).hexdigest(),'source':'Original procedural demonstrations, executed in Linux temporary workspaces; no virtual machine or GUI claims. No third-party dataset content. Held-out families excluded.'}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf8');print(json.dumps(manifest,indent=2))
if __name__=='__main__':main()
