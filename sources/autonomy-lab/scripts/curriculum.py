"""Drive repeated online group rollouts using the local lab API. Each episode appears in the dashboard.
No automatic success claim. A group with identical rewards causes no update.
"""
import argparse,time,random,httpx

def main():
 p=argparse.ArgumentParser();p.add_argument('--checkpoint',required=True);p.add_argument('--rounds',type=int,default=10);p.add_argument('--agents',type=int,default=2);p.add_argument('--backend',choices=['virtualbox','workspace'],default='virtualbox');p.add_argument('--url',default='http://127.0.0.1:8765');p.add_argument('--seed',type=int,default=100000);p.add_argument('--steps',type=int,default=12);a=p.parse_args();c=httpx.Client(base_url=a.url+'/api',timeout=30);name=a.checkpoint;level=1
 def post(path,data):
  r=c.post(path,json=data);r.raise_for_status();return r.json()
 for i in range(a.rounds):
  task=post('/task/generate',{'seed':a.seed+i,'level':level});spec={**task,'count':a.agents,'mode':'training','policy':'student','checkpoint':name,'backend':a.backend,'max_steps':a.steps,'time_limit':600,'temperature':.8};run=post('/run',spec); print('Round',i+1,run['run'],task['objective'],flush=True)
  while True:
   s=c.get('/state').json(); group=[x for x in s['agents'] if x['run']==run['run']];t=s['training'];
   if len(group)==a.agents and all(x['status'] not in ('queued','running','paused','verifying') for x in group) and t['status'] in ('complete','no_update','error','stopped'):break
   time.sleep(2)
  print([(x['status'],x['reward']) for x in group],t['status'],t.get('detail',''),flush=True)
  if t['status']=='error':raise RuntimeError(t['detail'])
  if t['status']=='complete':name=t['output']
  rate=sum(x['status']=='passed' for x in group)/len(group)
  level=min(4 if a.backend=='virtualbox' else 2,level+1) if rate>=.8 else max(1,level-1) if rate<.3 else level
  time.sleep(1)
 print('Last checkpoint:',name)
if __name__=='__main__':main()
