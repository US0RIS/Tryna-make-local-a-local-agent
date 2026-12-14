"""Real VirtualBox guests plus a restricted filesystem test backend.
No host shell execution from agent actions. VM network/isolation is administrator controlled.
"""
import base64, hashlib, json, os, shutil, subprocess, time, re
from pathlib import Path, PurePosixPath

class EnvironmentError(RuntimeError): pass

def relative(path):
    p=PurePosixPath(str(path));
    if p.is_absolute() or '..' in p.parts or '\\' in str(path) or '\x00' in str(path): raise EnvironmentError('Workspace-relative path required')
    return str(p)

class Workspace:
    kind='workspace'
    def __init__(self,root,config=None): self.root=Path(root).resolve(); self.root.mkdir(parents=True,exist_ok=True)
    def path(self,p):
        q=(self.root/relative(p)).resolve();
        if not q.is_relative_to(self.root): raise EnvironmentError('Outside workspace')
        return q
    def reset(self):
        shutil.rmtree(self.root,ignore_errors=True); self.root.mkdir(parents=True)
    def write(self,p,text): q=self.path(p); q.parent.mkdir(parents=True,exist_ok=True); q.write_bytes(str(text).encode('utf8')); return 'written'
    def read(self,p): return self.path(p).read_text(encoding='utf8')[:16000]
    def list(self,p='.'): return '\n'.join(str(x.relative_to(self.root))+('/' if x.is_dir() else '') for x in sorted(self.path(p).iterdir()))[:16000]
    def mkdir(self,p): self.path(p).mkdir(parents=True,exist_ok=True); return 'created'
    def move(self,a,b): q=self.path(b); q.parent.mkdir(parents=True,exist_ok=True); self.path(a).rename(q); return 'moved'
    def exists(self,p): return self.path(p).exists()
    def sha(self,p): return hashlib.sha256(self.path(p).read_bytes()).hexdigest()
    def screen(self,path): return None
    def close(self): pass
    def act(self,a):
        k=a['action']; p=a.get('path','.')
        if k=='list': return self.list(p)
        if k=='read': return self.read(p)
        if k=='write': return self.write(p,a['text'])
        if k=='mkdir': return self.mkdir(p)
        if k=='move': return self.move(a['source'],a['destination'])
        if k=='observe': return self.list('.')
        raise EnvironmentError(f'{k} requires a real VM or runtime service')

class VBox:
    kind='virtualbox'
    def __init__(self,root,config):
        self.root=Path(root); self.root.mkdir(parents=True,exist_ok=True); self.c=config; self.name=config['name']; self.user=config['user']; self.password=config.get('password',''); self.base=config.get('workspace','/home/'+self.user+'/agent-workspace'); self.exe=config.get('vboxmanage') or shutil.which('VBoxManage') or r'C:\Program Files\Oracle\VirtualBox\VBoxManage.exe'
        if not Path(self.exe).exists() and not shutil.which(self.exe): raise EnvironmentError('VBoxManage not found; install VirtualBox or set its path')
        self.passfile=self.root/'guest-password.txt'; self.passfile.write_text(self.password,encoding='utf8')
        try: os.chmod(self.passfile,0o600)
        except OSError: pass
    def vb(self,*args,timeout=120):
        r=subprocess.run([self.exe,*map(str,args)],capture_output=True,text=True,encoding='utf8',errors='replace',timeout=timeout); 
        if r.returncode: raise EnvironmentError((r.stderr or r.stdout)[-3000:])
        return r.stdout
    def running(self): return 'VMState="running"' in self.vb('showvminfo',self.name,'--machinereadable')
    def start(self):
        if not self.running(): self.vb('startvm',self.name,'--type','headless')
        last=None
        for _ in range(40):
            try: self.guest('true',timeout=10); return
            except Exception as e: last=e; time.sleep(2)
        raise EnvironmentError(f'Guest Additions/login not ready: {last}')
    def reset(self):
        if self.running(): self.vb('controlvm',self.name,'poweroff')
        snap=self.c.get('snapshot','clean'); self.vb('snapshot',self.name,'restore',snap); self.start(); self.guest('mkdir -p '+self.quote(self.base))
    @staticmethod
    def quote(s):
        import shlex; return shlex.quote(str(s))
    def guest(self,cmd,timeout=60):
        return self.vb('guestcontrol',self.name,'run','--exe','/bin/bash','--username',self.user,'--passwordfile',str(self.passfile),'--timeout',str(timeout*1000),'--wait-stdout','--wait-stderr','--','-lc',cmd,timeout=timeout+10)[-16000:]
    def gp(self,p): return self.quote(self.base+'/'+relative(p))
    def write(self,p,text):
        data=base64.b64encode(str(text).encode()).decode(); q=self.gp(p); return self.guest(f'mkdir -p -- "$(dirname -- {q})"; printf %s {self.quote(data)} | base64 -d > {q}') or 'written'
    def read(self,p): return self.guest('cat -- '+self.gp(p))
    def list(self,p='.'): return self.guest('cd '+self.quote(self.base)+' && find '+self.quote(relative(p))+' -maxdepth 1 -mindepth 1 -printf "%p\\n"')
    def mkdir(self,p): return self.guest('mkdir -p -- '+self.gp(p)) or 'created'
    def move(self,a,b): return self.guest('mkdir -p -- "$(dirname -- '+self.gp(b)+')" && mv -- '+self.gp(a)+' '+self.gp(b)) or 'moved'
    def exists(self,p): return 'YES' in self.guest('if test -e '+self.gp(p)+'; then echo YES; else echo NO; fi')
    def sha(self,p): return self.guest('sha256sum -- '+self.gp(p)).strip().split()[0]
    def screen(self,path):
        path=Path(path).resolve(); path.parent.mkdir(parents=True,exist_ok=True); self.vb('controlvm',self.name,'screenshotpng',str(path),timeout=20); return str(path)
    def close(self):
        try: self.passfile.unlink(missing_ok=True)
        except OSError: pass
    def act(self,a):
        k=a['action']; p=a.get('path','.')
        if k in ('list','read','write','mkdir','move'): return Workspace.act(self,a)
        if k=='shell': return self.guest('cd '+self.quote(self.base)+' && '+a['command'],timeout=min(60,max(1,int(a.get('timeout',30))))) or '(no output)'
        display='export DISPLAY=:0; export XAUTHORITY="$HOME/.Xauthority"; '
        if k=='click':
            x,y=int(a['x']),int(a['y']); return self.guest(display+f'xdotool mousemove {x} {y} click {int(a.get("button",1))}') or 'clicked'
        if k=='type': return self.guest(display+'xdotool type --clearmodifiers -- '+self.quote(a['text'])) or 'typed'
        if k=='key': return self.guest(display+'xdotool key --clearmodifiers '+self.quote(a['key'])) or 'pressed'
        if k=='scroll': return self.guest(display+f'xdotool click --repeat {min(20,abs(int(a.get("amount",3))))} '+('5' if int(a.get('amount',3))>0 else '4')) or 'scrolled'
        if k=='observe': return self.guest(display+'xdotool getactivewindow getwindowname; xrandr | head -15; pwd')
        if k=='navigate': return self.guest(display+'xdg-open '+self.quote(a['url'])) or 'opened'
        raise EnvironmentError('Unknown action: '+k)
