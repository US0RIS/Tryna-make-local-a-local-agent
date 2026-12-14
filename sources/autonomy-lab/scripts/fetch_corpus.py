"""Optional streaming import of public language/instruction datasets.
Requires `pip install datasets`. Review source licenses and privacy terms first.
No external model weights are downloaded. No imported text/actions are executed.
"""
import argparse,gzip,hashlib,json,os,sys
from pathlib import Path

def main():
 p=argparse.ArgumentParser();p.add_argument('--dataset',default='HuggingFaceFW/fineweb-edu');p.add_argument('--config',default=None);p.add_argument('--revision',default=None);p.add_argument('--mode',choices=['text','messages'],default='text');p.add_argument('--split',default='train');p.add_argument('--records',type=int,default=10000);p.add_argument('--max-chars',type=int,default=20000000);p.add_argument('--output',required=True);p.add_argument('--accept-source-terms',action='store_true');a=p.parse_args()
 if not a.accept_source_terms:raise SystemExit('Review the source dataset license and terms; explicitly pass --accept-source-terms to proceed.')
 if a.split!='train':raise SystemExit('Only training splits are accepted; keep test/validation data separate.')
 from datasets import load_dataset
 kw={'split':a.split,'streaming':True}
 if a.config:kw['name']=a.config
 if a.revision:kw['revision']=a.revision
 ds=load_dataset(a.dataset,**kw);out=Path(a.output).resolve();out.parent.mkdir(parents=True,exist_ok=True)
 if not out.name.endswith('.jsonl.gz'):raise SystemExit('Output must end in .jsonl.gz')
 if out.exists():raise SystemExit('Refusing to overwrite an existing corpus shard')
 tmp=out.with_suffix('.tmp');seen=set();records=0;rows=0;chars=0
 with gzip.open(tmp,'wt',encoding='utf8') as f:
  for item in ds:
   if records>=a.records or chars>=a.max_chars:break
   candidates=[]
   if a.mode=='text':
    text=item.get('text')
    if isinstance(text,str):
     # Original document segments, not fake computer demonstrations.
     text=text.strip();candidates=[{'prompt':'','response':text[i:i+512]} for i in range(0,len(text),512)]
   else:
    messages=item.get('messages',[]);history=[]
    for m in messages:
     role=m.get('role');content=m.get('content')
     if not isinstance(content,str):continue
     if role=='assistant' and history:candidates.append({'prompt':'\n'.join(history)+'\nAssistant: ','response':content})
     if role in ('user','assistant','system'):history.append(role.capitalize()+': '+content)
   for row in candidates:
    if chars>=a.max_chars:break
    if not row['response'].strip():continue
    key=hashlib.sha256((row['prompt']+'\0'+row['response']).encode()).digest()
    if key in seen:continue
    seen.add(key);row.update(split='train',provenance={'dataset':a.dataset,'config':a.config,'revision':a.revision,'verification':'external text; not lab-verified'})
    f.write(json.dumps(row,ensure_ascii=False,separators=(',',':'))+'\n');rows+=1;chars+=len(row['prompt'])+len(row['response'])
   records+=1
   if records%1000==0:print(records,rows,chars,flush=True)
 if not rows:tmp.unlink(missing_ok=True);raise SystemExit('No compatible rows found; inspect dataset schema/config.')
 os.replace(tmp,out);meta={'dataset':a.dataset,'config':a.config,'revision':a.revision,'records':records,'rows':rows,'characters':chars,'mode':a.mode,'sha256':hashlib.sha256(out.read_bytes()).hexdigest()};out.with_suffix('.manifest.json').write_text(json.dumps(meta,indent=2),encoding='utf8');print(meta)
if __name__=='__main__':main()
