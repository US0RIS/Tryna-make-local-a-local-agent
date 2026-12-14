"""Graphical task fixtures. Actual Tk application, fixed 800x600 coordinates.
The GUI is deliberately procedural; it does not substitute for external desktop benchmarks.
"""
import json,random
from .broad_tasks import sha,shell
APP='''import tkinter as tk,json
from pathlib import Path
D=json.loads(Path('ui.json').read_text()); root=tk.Tk(); root.overrideredirect(True); root.geometry('800x600+0+0'); root.configure(bg='#f0f3f6')
def label(text,x,y,w=700):
    tk.Label(root,text=text,bg='#f0f3f6',fg='#142233',font=('DejaVu Sans',18),anchor='w').place(x=x,y=y,width=w,height=42)
def button(text,x,y,fn,w=240):
    tk.Button(root,text=text,command=fn,font=('DejaVu Sans',16)).place(x=x,y=y,width=w,height=50)
def entry(x,y):
    e=tk.Entry(root,font=('DejaVu Sans',18));e.place(x=x,y=y,width=420,height=46);return e
def save(value):
    Path('result.txt').write_text(str(value),encoding='utf8');status.config(text='Saved successfully')
label(D['title'],35,25);status=tk.Label(root,text='Not saved',bg='#f0f3f6',font=('DejaVu Sans',15));status.place(x=40,y=525,width=720,height=45)
if D['kind']=='form':
    label('Project name',40,105); a=entry(40,155);label('Quantity',40,220); b=entry(40,270);button('Save',40,390,lambda:save(a.get()+':'+b.get()))
elif D['kind']=='choice':
    label('Choose a priority',40,105); var=tk.StringVar(value='');
    for i,v in enumerate(D['options']):tk.Radiobutton(root,text=v,variable=var,value=v,bg='#f0f3f6',font=('DejaVu Sans',20),anchor='w').place(x=40,y=160+i*75,width=420,height=50)
    button('Apply',40,415,lambda:save(var.get()))
elif D['kind']=='editor':
    label('Edit the document',40,105);e=tk.Text(root,font=('DejaVu Sans',17));e.place(x=40,y=160,width=690,height=215);e.insert('1.0',D['initial']);e.bind('<Control-a>',lambda event:(e.tag_add('sel','1.0','end-1c'),'break')[1]);button('Save document',40,415,lambda:save(e.get('1.0','end-1c')))
elif D['kind']=='calculator':
    label('Number A',40,105);a=entry(40,155);label('Number B',40,220);b=entry(40,270)
    button('Add',40,390,lambda:save(int(a.get())+int(b.get())),190);button('Multiply',260,390,lambda:save(int(a.get())*int(b.get())),190)
elif D['kind']=='checklist':
    label('Select required components',40,105);vs=[]
    for i,v in enumerate(D['options']):
        var=tk.BooleanVar();vs.append(var);tk.Checkbutton(root,text=v,variable=var,bg='#f0f3f6',font=('DejaVu Sans',20),anchor='w').place(x=40,y=160+i*75,width=420,height=50)
    button('Save selection',40,415,lambda:save(','.join(v for v,b in zip(D['options'],vs) if b.get())))
root.update();root.lift();root.focus_force();root.update();Path(".gui-ready").write_text("ready");root.mainloop()
'''
FAMILIES=['gui_form','gui_choice','gui_editor','gui_calculator','gui_checklist']
def task(family,seed):
    r=random.Random(seed); n=r.randint(10,99);m=r.randint(2,9);tag=r.choice(['Maple','Indigo','Cedar','Amber'])+str(n)
    click=lambda x,y:{'action':'click','x':x,'y':y};typ=lambda text:{'action':'type','text':str(text)};key=lambda k:{'action':'key','key':k}
    if family=='gui_form':
        d={'kind':'form','title':'Project intake'};obj=f'Using the displayed graphical form, enter project name {tag} and quantity {m}, then save.';result=f'{tag}:{m}';actions=[click(170,178),typ(tag),click(170,293),typ(m),click(150,415)]
    elif family=='gui_choice':
        opts=['Low','Normal','High'];r.shuffle(opts);choice=r.choice(opts);d={'kind':'choice','title':'Priority settings','options':opts};obj=f'Using the graphical settings panel, select {choice} priority and apply.';result=choice;actions=[click(58,185+75*opts.index(choice)),click(150,440)]
    elif family=='gui_editor':
        d={'kind':'editor','title':'Document editor','initial':f'Draft {tag}'};result=f'Final {tag}';obj=f'In the graphical editor, replace the document contents with {result!r}, then save.';actions=[click(210,200),key('ctrl+a'),typ(result),click(150,440)]
    elif family=='gui_calculator':
        d={'kind':'calculator','title':'Calculator'};multiply=r.choice([True,False]);result=str(n*m if multiply else n+m);obj=f'Using the graphical calculator, enter {n} and {m}, then {"multiply" if multiply else "add"} them.';actions=[click(170,178),typ(n),click(170,293),typ(m),click(355 if multiply else 130,415)]
    elif family=='gui_checklist':
        opts=['Reports','Images','Archives'];r.shuffle(opts);chosen=r.sample(opts,2);d={'kind':'checklist','title':'Export components','options':opts};obj='In the graphical export panel, select only '+ ' and '.join(chosen)+', then save the selection.';result=','.join(v for v in opts if v in chosen);actions=[click(58,185+75*opts.index(x)) for x in chosen]+[click(150,440)]
    else:raise ValueError(family)
    initial={'ui.json':json.dumps(d),'ui.py':APP}
    # Start the real GUI before the first agent observation, not as an agent action.
    return {'objective':obj,'initial':initial,'checks':[sha('result.txt',result),sha('ui.json',initial['ui.json']),sha('ui.py',APP)],'reference':actions+[{'action':'finish','message':'Completed.'}],'family':family,'category':'graphical','seed':seed,'heldout':False,'required_backend':'virtualbox','fixture':'tk-ui','provenance':'original procedural GUI reference'}
