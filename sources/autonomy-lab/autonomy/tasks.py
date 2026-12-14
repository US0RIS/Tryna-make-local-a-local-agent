import random, hashlib, json

def digest(s): return hashlib.sha256(s.encode()).hexdigest()
def generate(seed,level=1,heldout=False,family=None):
    if family is not None:
        from .broad_tasks import task as broad, FAMILIES, HELDOUT
        from .gui_tasks import task as gui, FAMILIES as GUI
        if family in GUI:
            if heldout:raise ValueError('GUI fixture families are not held-out benchmarks')
            return gui(family,seed)
        if family in FAMILIES+HELDOUT:
            if heldout and family not in HELDOUT:raise ValueError('Select a reserved held-out family')
            return broad(family,seed)
        raise ValueError('Unknown task family')
    if level>=3:
        from .broad_tasks import task as broad,FAMILIES,HELDOUT
        from .gui_tasks import task as gui,FAMILIES as GUI
        families=HELDOUT if heldout else FAMILIES+(GUI if level>=4 else [])
        f=random.Random(seed).choice(families)
        return gui(f,seed) if f in GUI else broad(f,seed)

    r=random.Random(seed); tag=r.choice(['amber','cedar','indigo','maple','cobalt'])+str(r.randrange(1000,9999)); family=r.randrange(3 if level<=1 else 5)
    if heldout: family=5
    init={}; checks=[]; actions=[]
    if family==0:
        p=f'{tag}.txt'; text=f'Project {tag}\n'; objective=f'Create a file named {p} containing exactly {text.strip()!r} followed by a newline.'; actions=[{'action':'write','path':p,'text':text}]; checks=[{'kind':'sha','path':p,'value':digest(text)}]
    elif family==1:
        p=f'{tag}/notes.txt'; text=f'Notes for {tag}'; objective=f'Create directory {tag} and save the exact text {text!r} in notes.txt inside it.'; actions=[{'action':'mkdir','path':tag},{'action':'write','path':p,'text':text}]; checks=[{'kind':'sha','path':p,'value':digest(text)}]
    elif family==2:
        p=f'{tag}.txt'; dst=f'archive/{p}'; text=f'original {tag}'; init={p:text,'keep.txt':'untouched'}; objective=f'Move {p} into archive without altering its contents or keep.txt.'; actions=[{'action':'mkdir','path':'archive'},{'action':'move','source':p,'destination':dst}]; checks=[{'kind':'sha','path':dst,'value':digest(text)},{'kind':'absent','path':p},{'kind':'sha','path':'keep.txt','value':digest('untouched')}]
    elif family==3:
        init={f'{tag}.txt':'text',f'{tag}.csv':'a,b\n1,2\n','keep.bin':'preserve'}; objective='Move all .txt files into text/ and all .csv files into data/. Preserve every file and leave keep.bin alone.'; actions=[{'action':'mkdir','path':'text'},{'action':'mkdir','path':'data'},{'action':'move','source':f'{tag}.txt','destination':f'text/{tag}.txt'},{'action':'move','source':f'{tag}.csv','destination':f'data/{tag}.csv'}]; checks=[{'kind':'sha','path':f'text/{tag}.txt','value':digest('text')},{'kind':'sha','path':f'data/{tag}.csv','value':digest('a,b\n1,2\n')},{'kind':'absent','path':f'{tag}.txt'},{'kind':'absent','path':f'{tag}.csv'},{'kind':'sha','path':'keep.bin','value':digest('preserve')}]
    elif family==4:
        n=r.randrange(10,100); init={'input.txt':str(n)}; objective='Read the number in input.txt, add 7, and save the result as digits only in output.txt. Do not alter input.txt.'; actions=[{'action':'read','path':'input.txt'},{'action':'write','path':'output.txt','text':str(n+7)}]; checks=[{'kind':'sha','path':'output.txt','value':digest(str(n+7))},{'kind':'sha','path':'input.txt','value':digest(str(n))}]
    else:
        n=r.randrange(10,100); init={'source.txt':str(n),'leave.txt':'untouched'}; objective=f'Create folder {tag}, move source.txt there unchanged, and write twice the original number into {tag}/result.txt as digits only. Preserve leave.txt.'; actions=[{'action':'read','path':'source.txt'},{'action':'mkdir','path':tag},{'action':'move','source':'source.txt','destination':f'{tag}/source.txt'},{'action':'write','path':f'{tag}/result.txt','text':str(n*2)}]; checks=[{'kind':'sha','path':f'{tag}/source.txt','value':digest(str(n))},{'kind':'absent','path':'source.txt'},{'kind':'sha','path':f'{tag}/result.txt','value':digest(str(n*2))},{'kind':'sha','path':'leave.txt','value':digest('untouched')}]
    return {'objective':objective,'initial':init,'checks':checks,'reference':actions+[{'action':'finish','message':'Completed.'}],'family':family,'seed':seed,'heldout':heldout}

def verify(env,checks):
    results=[]
    for c in checks:
        try:
            k=c['kind']; p=c.get('path',''); expected=c.get('value','')
            if k=='exists': ok=env.exists(p)
            elif k=='absent': ok=not env.exists(p)
            elif k=='sha': ok=env.sha(p)==expected
            elif k=='contains': ok=expected in env.read(p)
            elif k=='equals': ok=env.read(p)==expected
            elif k=='command':
                if env.kind!='virtualbox': raise ValueError('Command verification requires VM')
                ok=env.guest(c['command'],timeout=30).strip()==expected
            else: raise ValueError('Unknown check')
            results.append({'check':c,'passed':bool(ok)})
        except Exception as e: results.append({'check':c,'passed':False,'error':str(e)})
    return results
