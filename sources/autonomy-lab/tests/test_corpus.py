import gzip,hashlib,json,time
from pathlib import Path
import torch
from autonomy.corpus import BUNDLED,GUI_BUNDLED,inventory,rows,export_episodes
from autonomy.broad_tasks import FAMILIES,HELDOUT
from autonomy.gui_tasks import FAMILIES as GUI
from autonomy.tokenizer import train,BPETokenizer
from autonomy.model import Model,Config,save,load,train_rows
from autonomy.tasks import generate
from autonomy.lab import Lab

def test_bundled_manifests():
    inv=inventory()
    for path,info in [(BUNDLED,inv['terminal']),(GUI_BUNDLED,inv['gui'])]:
        assert hashlib.sha256(path.read_bytes()).hexdigest()==info['sha256']
        data=list(rows(path));assert len(data)==info['action_rows']
        with gzip.open(path,'rt') as f:raw=[json.loads(x) for x in f]
        assert len({r['episode'] for r in raw})==info['episodes']
        assert not set(HELDOUT)&{r['family'] for r in raw}
        assert all(json.loads(r['response']).get('action') for r in raw)
        if path==GUI_BUNDLED:
            from PIL import Image
            assert set(GUI)=={r['family'] for r in raw}
            for r in data:
                with Image.open(r['image']) as im:assert im.size==(800,600)
        else:assert set(FAMILIES)<=set(info['families'])

def test_bpe_and_checkpoint(tmp_path):
    tok=BPETokenizer(json.loads((BUNDLED.parent/'tokenizer.json').read_text())['merges'])
    text='Objective: create /tmp/report.txt — 中文\n{"action":"write"}'
    assert tok.decode(tok.encode(text))==text
    assert len(tok.encode(text))<len(text.encode())
    torch.set_num_threads(2);m=Model(Config.preset('smoke'),tok)
    samples=list(rows(BUNDLED,limit=2))+list(rows(GUI_BUNDLED,limit=2))
    opt,stats=train_rows(m,samples,torch.device('cpu'),accum=1)
    assert stats['examples']==4 and stats['tokens']>0 and stats['skipped_overlength']==0
    save(m,tmp_path/'bpe.pt',4,opt);m2,ck=load(tmp_path/'bpe.pt',torch.device('cpu'))
    assert m2.tok.merges==tok.merges and m2.tok.decode(m2.tok.encode(text))==text
    assert torch.equal(m.emb.weight,m2.emb.weight)

def test_import_skip_and_validation(tmp_path):
    p=tmp_path/'rows.jsonl';p.write_text('\n'.join(json.dumps({'prompt':'p','response':r,'split':s}) for r,s in [('a','train'),('b','test'),('c','train')]),encoding='utf8')
    assert [r['response'] for r in rows(p,skip=1,limit=1)]==['c']
    p.write_text(json.dumps({'prompt':'p','response':'r','image':'../bad.png'}));import pytest
    with pytest.raises(ValueError):list(rows(p))

def test_task_catalog_and_export(tmp_path):
    assert generate(42,3)['required_backend']=='virtualbox'
    assert generate(42,4,True)['family'] in HELDOUT
    assert generate(42,family='gui_editor')['fixture']=='tk-ui'
    lab=Lab(tmp_path/'lab')
    try:
        r=lab.start({**generate(2,2),'policy':'reference','mode':'demonstration','backend':'workspace'})
        aid=r['agents'][0];end=time.monotonic()+10
        while time.monotonic()<end and lab.agents[aid]['status'] not in ('passed','failed','error'):time.sleep(.05)
        assert lab.agents[aid]['status']=='passed'
        m=export_episodes(lab.root,'collected',[lab.agents[aid]])
        assert m['episodes']==1 and len(list(rows(m['path'])))==m['action_rows']
        lab.initialize('bpe','smoke',42,'bundled');lab.launch_training({'checkpoint':'bpe','output':'next','examples':0,'bundled_rows':4,'gui_rows':2,'epochs':1})
        end=time.monotonic()+20
        while time.monotonic()<end and lab.training['status'] not in ('complete','error'):time.sleep(.05)
        assert lab.training['status']=='complete',lab.training
        assert lab.training['stats']['examples']==6 and lab.ckpath('next').is_file()
    finally:lab.shutdown=True;lab.pool.shutdown(wait=True)
