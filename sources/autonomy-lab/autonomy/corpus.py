"""Versioned corpus ingestion; imports are not automatically environment-verified."""
import gzip,json,random
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
BUNDLED=ROOT/'corpus'/'computer-use.jsonl.gz'
def open_text(path):
    p=Path(path); return gzip.open(p,'rt',encoding='utf8') if p.suffix=='.gz' else p.open(encoding='utf8')
def rows(path,limit=None,skip=0):
    path=Path(path).resolve(); n=0
    if limit==0:return
    with open_text(path) as f:
        for line in f:
            if not line.strip():continue
            x=json.loads(line)
            if x.get('heldout') or x.get('split') in ('test','validation','eval'):continue
            if not isinstance(x.get('prompt'),str) or not isinstance(x.get('response'),str):raise ValueError('JSONL rows require string prompt and response')
            if skip:skip-=1;continue
            y={'prompt':x['prompt'],'response':x['response']}
            if x.get('image'):
                img=(path.parent/x['image']).resolve()
                if not img.is_relative_to(path.parent) or not img.is_file():raise ValueError('Missing or unsafe corpus image: '+str(img))
                y['image']=str(img)
            yield y;n+=1
            if limit is not None and n>=limit:break
def manifest():
    p=BUNDLED.parent/'manifest.json';return json.loads(p.read_text(encoding='utf8')) if p.exists() else {'available':False}
def sample_bundled(count,seed,path=BUNDLED):
    if count<=0:return []
    r=random.Random(seed);out=[]
    for i,x in enumerate(rows(path)):
        if i<count:out.append(x)
        else:
            j=r.randrange(i+1)
            if j<count:out[j]=x
    return out
def text_rows(path,limit,chunk=1024):
    if limit<=0:return
    n=0;buf=''
    with open_text(path) as f:
        for line in f:
            buf+=line
            while len(buf)>=chunk:
                yield {'prompt':'','response':buf[:chunk]};buf=buf[chunk:];n+=1
                if n>=limit:return
        if buf and n<limit:yield {'prompt':'','response':buf}

GUI_BUNDLED=BUNDLED.parent/'gui-use.jsonl.gz'
def inventory():
    data={'terminal':manifest()}
    p=BUNDLED.parent/'gui-manifest.json'
    data['gui']=json.loads(p.read_text(encoding='utf8')) if p.exists() else {'available':False}
    return data


def export_episodes(root,name,episodes):
    import shutil,hashlib
    if not name or not all(c.isalnum() or c in '-_' for c in name):raise ValueError('Invalid export name')
    out=Path(root)/'exports'/name
    if out.exists():raise ValueError('Export name already exists')
    out.mkdir(parents=True);(out/'screens').mkdir();total=0;count=0
    dest=out/'trajectories.jsonl.gz'
    with gzip.open(dest,'wt',encoding='utf8') as f:
        for a in episodes:
            if a['status']!='passed' or a['mode'] not in ('demonstration','training') or a.get('human_override') or a['spec'].get('heldout') or not a.get('checks') or not all(x['passed'] for x in a['checks']):continue
            count+=1
            for i,r in enumerate(a['trajectory']):
                x={'prompt':r['prompt'],'response':r['response'],'split':'train','episode':a['id'],'checkpoint':a['checkpoint'],'provenance':{'backend':a['backend'],'policy':a['policy'],'verified':True}}
                if r.get('image'):
                    img=Path(r['image']);expected=(Path(root)/'episodes'/a['id']).resolve()
                    if img.is_file() and img.resolve().is_relative_to(expected):
                        path=f'screens/{a["id"]}-{i:04d}.png';shutil.copyfile(img,out/path);x['image']=path
                f.write(json.dumps(x,ensure_ascii=False,separators=(',',':'))+'\n');total+=1
    m={'episodes':count,'action_rows':total,'sha256':hashlib.sha256(dest.read_bytes()).hexdigest(),'path':str(dest)}
    (out/'manifest.json').write_text(json.dumps(m,indent=2),encoding='utf8');return m
