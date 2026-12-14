"""Collect verified live VirtualBox trajectories through the lab API.
All active computers and results remain visible in the dashboard.
Requires configured disposable VMs and a running app. No arbitrary code on host.
"""
import argparse,time,httpx,collections

def main():
 p=argparse.ArgumentParser();p.add_argument('--per-family',type=int,default=10);p.add_argument('--parallel',type=int,default=2);p.add_argument('--policy',choices=['reference','teacher'],default='reference');p.add_argument('--seed',type=int,default=7000000);p.add_argument('--url',default='http://127.0.0.1:8765');p.add_argument('--export',default='vm-collection');a=p.parse_args();c=httpx.Client(base_url=a.url+'/api',timeout=60)
 def get(path):r=c.get(path);r.raise_for_status();return r.json()
 def post(path,data):r=c.post(path,json=data);r.raise_for_status();return r.json()
 cat=get('/corpus');families=cat['families']+cat['gui_families'];pending=[(family,a.seed+i*100000+j) for j in range(a.per_family) for i,family in enumerate(families)];active={};counts=collections.Counter();ids=[]
 while pending or active:
  while pending and len(active)<a.parallel:
   family,seed=pending[0];spec=post('/task/generate',{'family':family,'seed':seed});r=c.post('/run',json={**spec,'backend':'virtualbox','mode':'demonstration','policy':a.policy,'count':1,'max_steps':40,'time_limit':600})
   if r.status_code==400:
    if active:break
    raise RuntimeError(r.text)
   r.raise_for_status();pending.pop(0);aid=r.json()['agents'][0];active[aid]=family;print('Started',aid,family,flush=True)
  for aid,family in list(active.items()):
   ep=get('/agent/'+aid)
   if ep['status'] not in ('queued','running','paused','verifying'):
    counts[ep['status']]+=1;print(aid,family,ep['status'],flush=True);del active[aid]
    if ep['status']=='passed':ids.append(aid)
  if active:time.sleep(2)
 print('Outcome counts:',dict(counts));print(post('/corpus/export',{'name':a.export,'agents':ids}))
if __name__=='__main__':main()
