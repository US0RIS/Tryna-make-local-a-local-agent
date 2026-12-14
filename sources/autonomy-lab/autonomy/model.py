"""Random-initialized multimodal decoder. No downloaded weights required."""
import base64, io, json, math, os, random, time
from dataclasses import dataclass, asdict
from pathlib import Path
import numpy as np
from PIL import Image
import torch
from torch import nn
from torch.nn import functional as F

from .tokenizer import ByteTokenizer,BPETokenizer
TOK=ByteTokenizer()
@dataclass
class Config:
    dim:int=384; layers:int=8; heads:int=6; kv_heads:int=2; ff:int=1024
    context:int=2048; image_size:int=128; patch:int=16
    @classmethod
    def preset(cls,name):
        if name=='smoke': return cls(64,2,4,2,128,512,64,16)
        if name=='small': return cls(384,8,6,2,1024,2048,128,16)
        if name=='150m': return cls(768,16,12,4,2048,4096,192,16)
        if name=='350m': return cls(1024,24,16,4,3072,4096,192,16)
        raise ValueError('Unknown model preset')

class Block(nn.Module):
    def __init__(self,c):
        super().__init__(); self.h=c.heads; self.k=c.kv_heads; self.d=c.dim//c.heads
        self.n1=nn.RMSNorm(c.dim); self.n2=nn.RMSNorm(c.dim)
        self.q=nn.Linear(c.dim,self.h*self.d,bias=False); self.kv=nn.Linear(c.dim,2*self.k*self.d,bias=False)
        self.out=nn.Linear(c.dim,c.dim,bias=False); self.g=nn.Linear(c.dim,c.ff,bias=False); self.u=nn.Linear(c.dim,c.ff,bias=False); self.down=nn.Linear(c.ff,c.dim,bias=False)
    def rope(self,x,offset=0):
        n=x.shape[-2]; d=x.shape[-1]; pos=torch.arange(offset,offset+n,device=x.device,dtype=torch.float32); inv=10000**(-torch.arange(0,d,2,device=x.device,dtype=torch.float32)/d)
        a=pos[:,None]*inv[None,:]; cos=a.cos().to(x.dtype); sin=a.sin().to(x.dtype); even=x[...,::2]; odd=x[...,1::2]
        return torch.stack((even*cos-odd*sin,even*sin+odd*cos),dim=-1).flatten(-2)
    def forward(self,x):
        b,t,_=x.shape; z=self.n1(x); q=self.q(z).view(b,t,self.h,self.d).transpose(1,2); k,v=self.kv(z).chunk(2,-1)
        k=k.reshape(b,t,self.k,self.d).transpose(1,2); v=v.reshape(b,t,self.k,self.d).transpose(1,2)
        q=self.rope(q); k=self.rope(k); k=k.repeat_interleave(self.h//self.k,dim=1); v=v.repeat_interleave(self.h//self.k,dim=1)
        x=x+self.out(F.scaled_dot_product_attention(q,k,v,is_causal=True).transpose(1,2).reshape(b,t,-1)); z=self.n2(x)
        return x+self.down(F.silu(self.g(z))*self.u(z))

    def cached(self,x,cache=None):
        b,t,_=x.shape; z=self.n1(x); q=self.q(z).view(b,t,self.h,self.d).transpose(1,2); k,v=self.kv(z).chunk(2,-1)
        k=k.reshape(b,t,self.k,self.d).transpose(1,2); v=v.reshape(b,t,self.k,self.d).transpose(1,2); offset=0 if cache is None else cache[0].shape[-2]
        q=self.rope(q,offset); k=self.rope(k,offset)
        if cache is not None: k=torch.cat((cache[0],k),dim=-2); v=torch.cat((cache[1],v),dim=-2)
        kv=(k,v); kr=k.repeat_interleave(self.h//self.k,dim=1); vr=v.repeat_interleave(self.h//self.k,dim=1)
        if cache is not None and t!=1: raise ValueError('Cached decoding requires one new token')
        x=x+self.out(F.scaled_dot_product_attention(q,kr,vr,is_causal=cache is None).transpose(1,2).reshape(b,t,-1)); z=self.n2(x)
        return x+self.down(F.silu(self.g(z))*self.u(z)),kv

class Model(nn.Module):
    def __init__(self,c,tokenizer=None):
        super().__init__(); self.c=c; self.tok=tokenizer or TOK; self.activation_checkpointing=False; self.emb=nn.Embedding(self.tok.vocab_size,c.dim); self.patch=nn.Conv2d(3,c.dim,c.patch,stride=c.patch); self.vision_pos=nn.Parameter(torch.zeros(1,(c.image_size//c.patch)**2,c.dim)); self.blocks=nn.ModuleList(Block(c) for _ in range(c.layers)); self.norm=nn.RMSNorm(c.dim); self.apply(self.init)
    @staticmethod
    def init(m):
        if isinstance(m,(nn.Linear,nn.Embedding,nn.Conv2d)): nn.init.normal_(m.weight,std=.02)
        if getattr(m,'bias',None) is not None: nn.init.zeros_(m.bias)
    def forward(self,ids,img=None):
        x=self.emb(ids); p=0
        if img is not None:
            z=self.patch(img).flatten(2).transpose(1,2)+self.vision_pos; p=z.shape[1]; x=torch.cat((z,x),1)
        for block in self.blocks:
            if self.activation_checkpointing and self.training:
                from torch.utils.checkpoint import checkpoint
                x=checkpoint(block,x,use_reentrant=False)
            else:x=block(x)
        return F.linear(self.norm(x[:,p:]),self.emb.weight)
    def decode_step(self,ids,img=None,caches=None):
        x=self.emb(ids)
        if img is not None and caches is None: x=torch.cat((self.patch(img).flatten(2).transpose(1,2)+self.vision_pos,x),1)
        new=[]
        for i,block in enumerate(self.blocks):
            x,kv=block.cached(x,None if caches is None else caches[i]); new.append(kv)
        return F.linear(self.norm(x[:,-1:]),self.emb.weight),new
    def image(self,path,device):
        if not path or not Path(path).exists(): return None
        a=np.asarray(Image.open(path).convert('RGB').resize((self.c.image_size,self.c.image_size)),dtype=np.float32)/255
        return torch.tensor(a,device=device).permute(2,0,1)[None]
    def prompt_ids(self,prompt,max_new):
        # Retain instruction/schema prefix and latest observation on long contexts.
        ids=self.tok.encode(prompt); capacity=self.c.context-max_new-1-(self.c.image_size//self.c.patch)**2
        capacity=max(32,capacity); front=capacity//2
        if len(ids)>capacity: ids=ids[:front]+ids[-(capacity-front):]
        return [self.tok.bos]+ids
    @torch.no_grad()
    def generate(self,prompt,device,image=None,max_new=256,temperature=.7,on_token=None):
        self.eval(); max_new=min(max_new,self.c.context//2); prefix=self.prompt_ids(prompt,max_new); out=[]; img=self.image(image,device)
        ids=torch.tensor([prefix],device=device); caches=None
        for _ in range(max_new):
            with torch.autocast(device_type=device.type,dtype=torch.bfloat16,enabled=device.type=='cuda'):
                logits,caches=self.decode_step(ids,img,caches)
            logits=logits[0,-1].float(); logits[self.tok.pad]=float('-inf'); logits[self.tok.bos]=float('-inf')
            token=int(torch.multinomial(torch.softmax(logits/max(.05,temperature),-1),1)) if temperature>0 else int(logits.argmax())
            out.append(token)
            if on_token and len(out)%8==0: on_token(self.tok.decode(out))
            if token==self.tok.eos: break
            ids=torch.tensor([[token]],device=device)
        if on_token: on_token(self.tok.decode(out))
        return self.tok.decode(out).strip(),prefix,out

def device_for(name='auto'):
    return torch.device('cuda' if name=='auto' and torch.cuda.is_available() else 'cpu' if name=='auto' else name)
def load(path,device):
    ck=torch.load(path,map_location='cpu',weights_only=True); m=Model(Config(**ck['config']),BPETokenizer(ck['tokenizer_merges']) if ck.get('tokenizer_merges') else TOK); m.load_state_dict(ck['model']); return m.to(device),ck

def save(m,path,step=0,optimizer=None,extra=None):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True); tmp=path.with_suffix('.tmp')
    torch.save({'config':asdict(m.c),'tokenizer_merges':[list(p) for p in m.tok.merges],'model':m.state_dict(),'step':step,'optimizer':optimizer.state_dict() if optimizer else None,'extra':extra or {}},tmp); os.replace(tmp,path)

def train_rows(model,rows,device,epochs=1,lr=3e-4,optimizer=None,callback=None,stop=None,mode='sft',accum=8):
    """Actual gradient training, response-only SFT or group-centered policy gradient."""
    model.train(); opt=optimizer or torch.optim.AdamW(model.parameters(),lr=lr); step=0; total=0; skipped=0; token_count=0; began=time.monotonic(); opt.zero_grad(set_to_none=True)
    for ep in range(epochs):
        for row in rows:
            if stop and stop(): break
            if mode=='rl':
                prefix=row['prefix']; target=row['tokens']; weight=float(row['advantage'])
                if not target or weight==0: continue
            else:
                response=row.get('response',row.get('text','')); target=model.tok.encode(response)+[model.tok.eos]
                if len(target)>model.c.context//2:
                    skipped+=1;continue # Never silently train partial JSON or partial actions.
                prefix=model.prompt_ids(row.get('prompt',''),len(target)); weight=1.
            ids=prefix+target; x=torch.tensor([ids[:-1]],device=device); y=torch.tensor(ids[1:],device=device)
            im=model.image(row.get('image'),device)
            with torch.autocast(device_type=device.type,dtype=torch.bfloat16,enabled=device.type=='cuda'):
                logits=model(x,im)[0][len(prefix)-1:].float()
                if mode=='rl':
                    logits=logits/max(.05,float(row.get('temperature',.8))); logits[:,model.tok.pad]=float('-inf'); logits[:,model.tok.bos]=float('-inf')
                loss=F.cross_entropy(logits,y[len(prefix)-1:])*weight
            (loss/accum).backward(); total+=float(loss.detach()); step+=1; token_count+=len(ids)
            if step%accum==0:
                nn.utils.clip_grad_norm_(model.parameters(),1.0); opt.step(); opt.zero_grad(set_to_none=True)
            if callback: callback({'step':step,'loss':float(loss.detach()),'mode':mode,'tokens':token_count,'tokens_per_second':token_count/max(.01,time.monotonic()-began),'skipped':skipped})
        if stop and stop(): break
    if step%accum:
        nn.utils.clip_grad_norm_(model.parameters(),1.0); opt.step(); opt.zero_grad(set_to_none=True)
    if not step and skipped:raise ValueError('All examples exceed the model response budget; use a larger context or shorter records')
    return opt,{'examples':step,'loss':total/max(1,step),'skipped_overlength':skipped,'tokens':token_count,'tokens_per_second':token_count/max(.01,time.monotonic()-began)}
