import json,time,os,tempfile
from pathlib import Path
import pytest,torch
from autonomy.environments import Workspace,EnvironmentError
from autonomy.tasks import generate,verify
from autonomy.model import Config,Model,device_for,save,load,train_rows
from autonomy.lab import Lab

def wait(fn,seconds=60):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        x=fn()
        if x: return x
        time.sleep(.05)
    raise AssertionError('Timed out')

def test_generator(tmp_path):
    env=Workspace(tmp_path/'work')
    families=set()
    for seed in range(80):
        task=generate(seed,2); families.add(task['family']); env.reset()
        for p,v in task['initial'].items(): env.write(p,v)
        for a in task['reference'][:-1]: env.act(a)
        assert all(x['passed'] for x in verify(env,task['checks']))
    assert families==set(range(5)); assert generate(3,2,True)['family']==5
    with pytest.raises(EnvironmentError): env.write('../outside','no')
    assert not (tmp_path/'outside').exists()

def test_model_sft_and_rl(tmp_path):
    torch.set_num_threads(2); torch.manual_seed(1); d=device_for('cpu'); m=Model(Config.preset('smoke')).to(d); before=m.emb.weight.detach().clone()
    opt,stats=train_rows(m,[{'prompt':'Objective: write hi','response':'{"action":"finish","message":"ok"}'}]*2,d,accum=1)
    assert stats['examples']==2 and not torch.equal(before,m.emb.weight)
    save(m,tmp_path/'model.pt',2,opt); m2,ck=load(tmp_path/'model.pt',d); assert ck['step']==2 and torch.equal(m.emb.weight,m2.emb.weight)
    _,prefix,tokens=m2.generate('hello',d,max_new=5); before=m2.emb.weight.detach().clone()
    _,stats=train_rows(m2,[{'prefix':prefix,'tokens':tokens,'advantage':1.,'temperature':.7}],d,mode='rl',accum=1)
    assert stats['examples']==1 and torch.isfinite(m2.emb.weight).all() and not torch.equal(before,m2.emb.weight)

def test_lab_execution_and_persistence(tmp_path):
    lab=Lab(tmp_path/'lab'); task=generate(10,2)
    r=lab.start(dict(task,mode='demonstration',policy='reference',backend='workspace',count=2));
    wait(lambda:all(lab.agents[i]['status'] in ('passed','failed','error') for i in r['agents']))
    assert all(lab.agents[i]['status']=='passed' for i in r['agents'])
    fail=lab.start(dict(task,mode='evaluation',policy='reference',backend='workspace',count=1,checks=[{'kind':'exists','path':'nonexistent'}]));
    a=wait(lambda:lab.agents[fail['agents'][0]] if lab.agents[fail['agents'][0]]['status'] in ('passed','failed','error') else None); assert a['status']=='failed'
    result=lab.initialize('tiny','smoke',42); assert result['parameters']>0
    lab.launch_training({'checkpoint':'tiny','output':'trained','examples':3,'epochs':1,'include_episodes':True})
    wait(lambda:lab.training['status'] in ('complete','error')); assert lab.training['status']=='complete',lab.training
    assert lab.ckpath('trained').exists()
    lab.remember('The preferred editor is Mousepad'); assert 'Mousepad' in lab.recall('editor')
    lab.add_job({'mode':'personal','objective':'future'},time.time()+999,0); assert len(lab.jobs())==1
    lab.shutdown=True; lab.pool.shutdown(wait=True)
    restored=Lab(tmp_path/'lab'); assert 'Mousepad' in restored.recall('editor') and len(restored.jobs())==1 and restored.agents[r['agents'][0]]['status']=='passed'; restored.shutdown=True; restored.pool.shutdown(wait=True)

def test_image_forward(tmp_path):
    from PIL import Image
    torch.set_num_threads(2); p=tmp_path/'shot.png'; Image.new('RGB',(320,240),'blue').save(p); m=Model(Config.preset('smoke')); im=m.image(p,torch.device('cpu')); logits=m(torch.tensor([[257,65,66]]),im); assert logits.shape==(1,3,259)

def test_cached_decoding_matches_full():
    torch.set_num_threads(2); torch.manual_seed(7); m=Model(Config.preset('smoke')).eval(); ids=torch.tensor([[257,67,68,69,70]]); im=torch.rand(1,3,64,64)
    with torch.no_grad():
        full=m(ids,im); logits,cache=m.decode_step(ids[:,:3],im)
        assert torch.allclose(logits[:,-1],full[:,2],atol=1e-5)
        for i in (3,4):
            logits,cache=m.decode_step(ids[:,i:i+1],None,cache)
            assert torch.allclose(logits[:,-1],full[:,i],atol=1e-5)
