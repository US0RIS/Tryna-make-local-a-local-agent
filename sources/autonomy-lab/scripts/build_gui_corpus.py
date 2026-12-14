"""Collect actual screen-conditioned trajectories on an isolated Xvfb display.
Linux only, Xvfb/Tk/libXtst required. No synthetic screenshot rendering.
"""
import argparse,ctypes as C,ctypes.util,gzip,hashlib,json,os,subprocess,sys,tempfile,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import ImageGrab
from autonomy.gui_tasks import FAMILIES,task
from autonomy.environments import Workspace
from autonomy.protocol import prompt
from autonomy.tasks import verify
class Input:
    def __init__(self,display):
        self.x=C.CDLL(ctypes.util.find_library('X11'));self.t=C.CDLL(ctypes.util.find_library('Xtst'));self.x.XOpenDisplay.argtypes=[C.c_char_p];self.x.XOpenDisplay.restype=C.c_void_p;self.d=self.x.XOpenDisplay(display.encode());assert self.d
        self.x.XStringToKeysym.argtypes=[C.c_char_p];self.x.XStringToKeysym.restype=C.c_ulong;self.x.XKeysymToKeycode.argtypes=[C.c_void_p,C.c_ulong];self.x.XKeysymToKeycode.restype=C.c_uint
        self.x.XSync.argtypes=[C.c_void_p,C.c_int];self.x.XFlush.argtypes=[C.c_void_p];self.x.XCloseDisplay.argtypes=[C.c_void_p]
        self.t.XTestFakeMotionEvent.argtypes=[C.c_void_p,C.c_int,C.c_int,C.c_int,C.c_ulong];self.t.XTestFakeButtonEvent.argtypes=[C.c_void_p,C.c_uint,C.c_int,C.c_ulong];self.t.XTestFakeKeyEvent.argtypes=[C.c_void_p,C.c_uint,C.c_int,C.c_ulong]
    def event(self,key,down):
        code=self.x.XKeysymToKeycode(self.d,self.x.XStringToKeysym(key.encode()));assert code,key;self.t.XTestFakeKeyEvent(self.d,code,down,0)
    def tap(self,key):self.event(key,1);self.event(key,0)
    def act(self,a):
        k=a['action']
        if k=='click':assert self.t.XTestFakeMotionEvent(self.d,0,a['x'],a['y'],0);self.x.XSync(self.d,0);time.sleep(.05);assert self.t.XTestFakeButtonEvent(self.d,1,1,0);self.x.XSync(self.d,0);time.sleep(.06);assert self.t.XTestFakeButtonEvent(self.d,1,0,0)
        elif k=='key':self.event('Control_L',1);self.tap('a');self.event('Control_L',0)
        elif k=='type':
            for char in a['text']:
                if char.isupper():self.event('Shift_L',1);self.tap(char.lower());self.event('Shift_L',0)
                else:self.tap('space' if char==' ' else char)
        else:raise ValueError(k)
        self.x.XSync(self.d,0);time.sleep(.18)
        return {'click':'clicked','key':'pressed','type':'typed'}[k]
    def close(self):self.x.XCloseDisplay(self.d)
def main():
    p=argparse.ArgumentParser();p.add_argument('--per-family',type=int,default=8);p.add_argument('--output',default=str(Path(__file__).resolve().parents[1]/'corpus'));a=p.parse_args();out=Path(a.output);out.mkdir(parents=True,exist_ok=True);(out/'screens').mkdir(exist_ok=True)
    display=':93';x=subprocess.Popen(['Xvfb',display,'-screen','0','800x600x24','-nolisten','tcp'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);time.sleep(.6);assert x.poll() is None,'Xvfb unavailable';inp=Input(display);n=0;episodes=0;counts={}
    try:
        with gzip.open(out/'gui-use.jsonl.gz','wt',encoding='utf8') as f,tempfile.TemporaryDirectory() as d:
            for i,fam in enumerate(FAMILIES):
                for j in range(a.per_family):
                    t=task(fam,3000000+i*1000+j);env=Workspace(Path(d)/'work');env.reset()
                    for name,val in t['initial'].items():env.write(name,val)
                    app=subprocess.Popen([sys.executable,'ui.py'],cwd=env.root,env={**os.environ,'DISPLAY':display},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);
                    deadline=time.monotonic()+15
                    while not env.exists('.gui-ready') and app.poll() is None and time.monotonic()<deadline:time.sleep(.1)
                    assert app.poll() is None and env.exists('.gui-ready'),'GUI app failed';time.sleep(.3);hist='';obs='Graphical application ready. Display 800x600.';trace=[]
                    try:
                        for step,action in enumerate(t['reference']):
                            img=ImageGrab.grab(xdisplay=display);name=f'screens/{fam}-{j:03d}-{step:02d}.png';img.save(out/name,optimize=True)
                            response=json.dumps(action,separators=(',',':'));trace.append({'prompt':prompt(t['objective'],obs,hist,'virtualbox'),'response':response,'image':name,'family':fam,'seed':t['seed'],'split':'train','provenance':'actual Tk GUI, Xvfb display, XTest keyboard/mouse input','episode':f'{fam}:{t["seed"]}'})
                            if action['action']=='finish':break
                            obs=inp.act(action);hist=(hist+'\n'+response+' => '+obs)[-3500:]
                        verdict=verify(env,t['checks']);assert all(v['passed'] for v in verdict),(fam,j,verdict)
                        for row in trace:f.write(json.dumps(row,separators=(',',':'))+'\n');n+=1
                        episodes+=1;counts[fam]=counts.get(fam,0)+1
                    finally:app.terminate();app.wait(timeout=5)
                print(fam,counts[fam],'verified',flush=True)
        (out/'gui-manifest.json').write_text(json.dumps({'episodes':episodes,'action_rows':n,'families':counts,'source':'Actual Tk applications on isolated Xvfb display; real XTest input, captured PNGs, independent output hashes. Not real OSWorld/VirtualBox desktop sessions.','sha256':hashlib.sha256((out/'gui-use.jsonl.gz').read_bytes()).hexdigest()},indent=2),encoding='utf8')
    finally:inp.close();x.terminate();x.wait(timeout=5)
if __name__=='__main__':main()
