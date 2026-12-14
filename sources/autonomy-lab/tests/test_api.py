import os,tempfile,time,importlib
from fastapi.testclient import TestClient

def test_http_workflow(tmp_path,monkeypatch):
    monkeypatch.setenv('AUTONOMY_DATA',str(tmp_path/'api'))
    from autonomy.server import app,lab
    with TestClient(app) as c:
        assert c.get('/').status_code==200
        assert c.get('/static/app.js').status_code==200
        assert c.get('/api/state').status_code==200
        corp=c.get('/api/corpus').json();assert corp['terminal']['episodes']==1373 and corp['gui']['episodes']==30
        broad=c.post('/api/task/generate',json={'seed':4,'family':'gui_form'});assert broad.status_code==200 and broad.json()['fixture']=='tk-ui'
        assert c.post('/api/run',json={**broad.json(),'backend':'workspace','policy':'reference'}).status_code==400
        spec=c.post('/api/task/generate',json={'seed':3,'level':2}).json()
        run=c.post('/api/run',json={**spec,'mode':'evaluation','policy':'reference','backend':'workspace','count':2})
        assert run.status_code==200,run.text
        for _ in range(100):
            agents=[c.get('/api/agent/'+i).json() for i in run.json()['agents']]
            if all(a['status']=='passed' for a in agents):break
            time.sleep(.05)
        assert all(a['status']=='passed' for a in agents)
        assert c.get('/api/agent/'+agents[0]['id']+'/frame').status_code==404
        r=c.post('/api/model/init',json={'name':'tiny','preset':'smoke'});assert r.status_code==200,r.text
        r=c.post('/api/model/train',json={'checkpoint':'tiny','output':'tiny-trained','examples':2,'epochs':1});assert r.status_code==200,r.text
        for _ in range(200):
            state=c.get('/api/state').json()
            if state['training']['status'] in ('complete','error'):break
            time.sleep(.05)
        assert state['training']['status']=='complete',state['training']
        assert len(state['checkpoints'])==2
        assert c.post('/api/memory',json={'text':'Keep test records'}).status_code==200
        assert c.get('/api/memory').json()[0]['text']=='Keep test records'
        assert c.post('/api/run',json={'objective':'test','mode':'personal','policy':'teacher','backend':'workspace'}).status_code==400
    lab.shutdown=True;lab.pool.shutdown(wait=True)
