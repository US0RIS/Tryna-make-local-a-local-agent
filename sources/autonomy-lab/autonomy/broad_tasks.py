"""Original, deterministic computer-use task families. No downloaded training weights.
Reference shell commands are intended for disposable Linux guests, never arbitrary host execution.
"""
import csv, hashlib, io, json, random, shlex
from collections import Counter

def sha(p,v): return {'kind':'sha','path':p,'value':hashlib.sha256(v.encode()).hexdigest()}
def absent(p): return {'kind':'absent','path':p}
def shell(s): return {'action':'shell','command':s}
def read(p): return {'action':'read','path':p}
def write(p,s): return {'action':'write','path':p,'text':s}
def py(s): return shell('python3 -c '+shlex.quote(s))
def table(rows):
    f=io.StringIO(); csv.writer(f,lineterminator='\n').writerows(rows); return f.getvalue()

def task(family,seed):
    r=random.Random(seed); n=r.randint(12,89); m=r.randint(2,9); tag=r.choice(['cedar','indigo','maple','amber','juniper'])+str(r.randint(100,999)); vals=[r.randint(1,99) for _ in range(6)]
    init={}; output={}; actions=[]; extra=[]; category=''; objective=''
    def set_(cat,obj,files,out,steps,checks=()):
        nonlocal category,objective,init,output,actions,extra
        category,objective,init,output,actions,extra=cat,obj,files,out,steps,list(checks)
    if family=='search_logs':
        lines=[f'{i} {"ERROR" if i%2 else "INFO"} {tag}-{v}' for i,v in enumerate(vals)]
        set_('diagnostics','Extract all ERROR lines from service.log, preserving order, into errors.txt.',{'service.log':'\n'.join(lines)+'\n'},{'errors.txt':'\n'.join(lines[1::2])+'\n'},[read('service.log'),shell('grep ERROR service.log > errors.txt')])
    elif family=='sort_unique':
        lines=[tag,'apple','zebra',tag,'apple']; set_('files','Create unique.txt containing the distinct lines of input.txt in ascending lexical order, one per line.',{'input.txt':'\n'.join(lines)+'\n'},{'unique.txt':'\n'.join(sorted(set(lines)))+'\n'},[read('input.txt'),shell('LC_ALL=C sort -u input.txt > unique.txt')])
    elif family=='replace_text':
        text=f'{tag} uses OLD. OLD is deprecated.\n'; set_('documents','Make revised.txt from draft.txt by replacing every OLD with NEW; preserve the source.',{'draft.txt':text},{'revised.txt':text.replace('OLD','NEW')},[read('draft.txt'),shell("sed 's/OLD/NEW/g' draft.txt > revised.txt")])
    elif family=='line_count':
        text='\n'.join(str(x) for x in vals[:m%5+1])+'\n'; set_('files','Write the number of lines in notes.txt to count.txt, with a newline.',{'notes.txt':text},{'count.txt':str(len(text.splitlines()))+'\n'},[read('notes.txt'),shell('wc -l < notes.txt > count.txt')])
    elif family=='file_backup':
        text=f'Configuration {tag}\n'; set_('files','Back up settings.ini to backups/settings.ini without changing the original.',{'settings.ini':text},{'backups/settings.ini':text},[shell('mkdir -p backups'),shell('cp settings.ini backups/settings.ini')])
    elif family=='recursive_find':
        files={f'a/{tag}.txt':'a','b/report.txt':'b','b/other.csv':'c'}; expected='\n'.join(sorted(k for k in files if k.endswith('.txt')))+'\n'; set_('files','List relative paths of all .txt files under a and b, sorted, in inventory.txt.',files,{'inventory.txt':expected},[shell('find a b -type f'),shell("find a b -type f -name '*.txt' | LC_ALL=C sort > inventory.txt")])
    elif family=='merge_notes':
        a=f'{tag} first\n'; b=f'{tag} second\n'; set_('documents','Concatenate part1.txt and part2.txt in that order into combined.txt.',{'part1.txt':a,'part2.txt':b},{'combined.txt':a+b},[shell('cat part1.txt part2.txt > combined.txt')])
    elif family=='csv_total':
        rows=[['item','amount']]+[[f'item{i}',v] for i,v in enumerate(vals)]; set_('data','Sum the amount column of sales.csv and save the integer to total.txt without a newline.',{'sales.csv':table(rows)},{'total.txt':str(sum(vals))},[read('sales.csv'),py("import csv;open('total.txt','w').write(str(sum(int(r['amount']) for r in csv.DictReader(open('sales.csv')))))")])
    elif family=='csv_filter':
        rows=[['name','score']]+[[f'p{i}',v] for i,v in enumerate(vals)]; threshold=50; out=[rows[0]]+[row for row in rows[1:] if row[1]>=threshold]; set_('data','Save passing.csv with the original header and rows whose score is at least 50, in original order. Use LF line endings.',{'scores.csv':table(rows)},{'passing.csv':table(out)},[read('scores.csv'),py("import csv;r=list(csv.reader(open('scores.csv')));csv.writer(open('passing.csv','w'),lineterminator='\\n').writerows(r[:1]+[x for x in r[1:] if int(x[1])>=50])")])
    elif family=='csv_sort':
        rows=[['name','score']]+[[f'p{i}',v] for i,v in enumerate(vals)]; out=[rows[0]]+sorted(rows[1:],key=lambda x:(-x[1],x[0])); set_('data','Sort scores.csv by numeric score descending, then name ascending, retaining header; save ranked.csv with LF endings.',{'scores.csv':table(rows)},{'ranked.csv':table(out)},[read('scores.csv'),py("import csv;r=list(csv.reader(open('scores.csv')));csv.writer(open('ranked.csv','w'),lineterminator='\\n').writerows(r[:1]+sorted(r[1:],key=lambda x:(-int(x[1]),x[0])))")])
    elif family=='json_extract':
        data={'project':tag,'budget':n,'owner':'team'}; set_('data','Read project from config.json and save its exact value to project.txt.',{'config.json':json.dumps(data)},{'project.txt':tag},[read('config.json'),py("import json;open('project.txt','w').write(json.load(open('config.json'))['project'])")])
    elif family=='json_to_csv':
        data=[{'name':f'p{i}','score':v} for i,v in enumerate(vals)]; set_('data','Convert records.json to records.csv with name,score header and original order; LF endings.',{'records.json':json.dumps(data)},{'records.csv':table([['name','score']]+[[x['name'],x['score']] for x in data])},[read('records.json'),py("import csv,json;w=csv.DictWriter(open('records.csv','w'),fieldnames=['name','score'],lineterminator='\\n');w.writeheader();w.writerows(json.load(open('records.json')))")])
    elif family=='word_frequency':
        words=[r.choice(['red','blue','green']) for _ in range(14)]; out=''.join(f'{k}:{v}\n' for k,v in sorted(Counter(words).items())); set_('data','Count words in words.txt and save counts.txt as word:count lines in alphabetic order.',{'words.txt':' '.join(words)},{'counts.txt':out},[read('words.txt'),py("from collections import Counter;open('counts.txt','w').writelines(f'{k}:{v}\\n' for k,v in sorted(Counter(open('words.txt').read().split()).items()))")])
    elif family=='statistics':
        out=f'{min(vals)},{max(vals)},{sum(vals)}\n'; set_('data','Compute minimum, maximum and sum of integers in values.txt. Save summary.txt as min,max,sum followed by LF.',{'values.txt':'\n'.join(map(str,vals))},{'summary.txt':out},[read('values.txt'),py("a=list(map(int,open('values.txt').read().split()));open('summary.txt','w').write(f'{min(a)},{max(a)},{sum(a)}\\n')")])
    elif family=='sqlite_query':
        out='\n'.join(f'p{i}' for i,v in enumerate(vals) if v>=50)+'\n'; sql='CREATE TABLE scores(name TEXT, score INTEGER);\n'+''.join(f"INSERT INTO scores VALUES ('p{i}',{v});\n" for i,v in enumerate(vals)); out=''.join(f'p{i}\n' for i,v in enumerate(vals) if v>=50); set_('database','Load seed.sql into SQLite and query names with score >= 50, sorted by name, one per line in selected.txt.',{'seed.sql':sql},{'selected.txt':out},[read('seed.sql'),py("import sqlite3;c=sqlite3.connect(':memory:');c.executescript(open('seed.sql').read());open('selected.txt','w').writelines(x[0]+'\\n' for x in c.execute('SELECT name FROM scores WHERE score>=50 ORDER BY name'))")])
    elif family=='config_repair':
        text=f'[server]\nport={n}\nmode=dev\n'; fixed=text.replace('mode=dev','mode=prod'); set_('diagnostics','Change only mode=dev to mode=prod in service.ini.',{'service.ini':text},{'service.ini':fixed},[read('service.ini'),shell("sed -i 's/^mode=dev$/mode=prod/' service.ini")])
    elif family=='python_bug':
        code='def area(w,h):\n    return w+h\n'; fix=code.replace('w+h','w*h'); test=f'from app import area\nassert area({n},{m}) == {n*m}\nprint("ok")\n'; set_('programming','Fix area in app.py so it calculates rectangle area. Run test_app.py and save its stdout in test-result.txt.',{'app.py':code,'test_app.py':test},{'app.py':fix,'test-result.txt':'ok\n'},[read('app.py'),read('test_app.py'),shell("sed -i 's/w+h/w*h/' app.py"),shell('python3 test_app.py > test-result.txt')])
    elif family=='python_syntax':
        code=f'for i in range({m})\n    print(i)\n'; fix=code.replace(f'range({m})',f'range({m}):'); set_('programming','Repair the syntax error in script.py without changing its behavior, then capture stdout in output.txt.',{'script.py':code},{'script.py':fix,'output.txt':''.join(f'{i}\n' for i in range(m))},[read('script.py'),shell("sed -i '1s/$/:/' script.py"),shell('python3 script.py > output.txt')])
    elif family=='python_cli':
        code='import sys\nprint(sum(map(int,sys.argv[1:])))\n'; set_('programming',f'Execute calc.py with arguments {n} and {m}; write its stdout to answer.txt.',{'calc.py':code},{'answer.txt':f'{n+m}\n'},[read('calc.py'),shell(f'python3 calc.py {n} {m} > answer.txt')])
    elif family=='python_import':
        code='from helper import greet\nprint(greet())\n'; helper=f'def greet():\n    return {tag!r}\n'; set_('programming','Repair the missing module by renaming helpers.py to helper.py; run main.py and capture output.txt.',{'main.py':code,'helpers.py':helper},{'helper.py':helper,'output.txt':tag+'\n'},[read('main.py'),shell('mv helpers.py helper.py'),shell('python3 main.py > output.txt')],[absent('helpers.py')])
    elif family=='shell_pipeline':
        text='\n'.join(f'{v} {tag}-{i}' for i,v in enumerate(vals))+'\n'; expected=''.join(f'{v} {tag}-{i}\n' for i,v in sorted(enumerate(vals),key=lambda z:(-z[1],z[0]))[:3]); # tie behavior controlled via stable sort
        set_('terminal','Sort metrics.txt by numeric first field descending, stable for ties, and save the top three lines to top.txt.',{'metrics.txt':text},{'top.txt':expected},[read('metrics.txt'),shell('sort -s -nr -k1,1 metrics.txt | head -3 > top.txt')])
    elif family=='archive_extract':
        a=f'asset {tag}'; b=str(n); set_('archives','Create an archive of source/, extract it into restored/, and retain the original files.',{'source/a.txt':a,'source/b.txt':b},{'restored/source/a.txt':a,'restored/source/b.txt':b},[shell('tar -czf backup.tar.gz source'),shell('mkdir -p restored && tar -xzf backup.tar.gz -C restored')],[{'kind':'exists','path':'backup.tar.gz'}])
    elif family=='checksum':
        content=f'{tag}:{n}'; set_('files','Calculate SHA-256 of payload.txt and save only the hexadecimal digest followed by LF to sha.txt.',{'payload.txt':content},{'sha.txt':hashlib.sha256(content.encode()).hexdigest()+'\n'},[shell("sha256sum payload.txt | cut -d' ' -f1 > sha.txt")])
    elif family=='base64_decode':
        import base64; text=f'{tag}-{n}'; set_('data','Decode message.b64 as base64 into message.txt.',{'message.b64':base64.b64encode(text.encode()).decode()},{'message.txt':text},[read('message.b64'),shell('base64 -d message.b64 > message.txt')])
    elif family=='html_extract':
        html=f'<html><title>{tag}</title><body>Value {n}</body></html>'; set_('web','Read the HTML document and save the exact contents of its title element to title.txt.',{'page.html':html},{'title.txt':tag},[read('page.html'),py("import re;open('title.txt','w').write(re.search(r'<title>(.*?)</title>',open('page.html').read()).group(1))")])
    elif family=='html_repair':
        page=f'<html><body><h1>{tag}</h1><a href="old.html">Go</a></body></html>'; set_('web','Repair the link in index.html to point to new.html, preserving the rest of the page.',{'index.html':page,'new.html':f'<p>{n}</p>'},{'index.html':page.replace('old.html','new.html')},[read('index.html'),shell("sed -i 's/old.html/new.html/' index.html")])
    elif family=='markdown_report':
        text=f'{tag}\n{n}\n'; out=f'# {tag}\n\nTotal: {n}\n'; set_('documents','Create report.md from details.txt: heading on line 1 using #, blank line, then Total: followed by the number and a newline.',{'details.txt':text},{'report.md':out},[read('details.txt'),py("a,b=open('details.txt').read().splitlines();open('report.md','w').write(f'# {a}\\n\\nTotal: {b}\\n')")])
    elif family=='ini_extract':
        text=f'[server]\nhost={tag}.local\nport={n}\n'; set_('configuration','Read server host and port from app.ini; save endpoint.txt as host:port with no newline.',{'app.ini':text},{'endpoint.txt':f'{tag}.local:{n}'},[read('app.ini'),py("import configparser;c=configparser.ConfigParser();c.read('app.ini');s=c['server'];open('endpoint.txt','w').write(s['host']+':'+s['port'])")])
    elif family=='deduplicate_csv':
        rows=[['id','name'],['1',tag],['2','x'],['1',tag],['3','y']]; set_('data','Deduplicate exact CSV rows, retaining first occurrence and header. Save clean.csv using LF.',{'raw.csv':table(rows)},{'clean.csv':table([rows[0],rows[1],rows[2],rows[4]])},[read('raw.csv'),py("import csv;r=list(map(tuple,csv.reader(open('raw.csv'))));csv.writer(open('clean.csv','w'),lineterminator='\\n').writerows(dict.fromkeys(r))")])
    elif family=='permission_repair':
        script=f'#!/bin/sh\nprintf "%s\\n" {tag}\n'; set_('diagnostics','Make run.sh executable, run it directly and save stdout to run.log.',{'run.sh':script},{'run.log':tag+'\n'},[shell('ls -l run.sh'),shell('chmod u+x run.sh'),shell('./run.sh > run.log')])
    elif family=='xml_extract':
        data=f'<items><item id="1">{tag}</item><item id="2">{n}</item></items>'; set_('data','Extract the text of the item with id 2 from items.xml into value.txt.',{'items.xml':data},{'value.txt':str(n)},[read('items.xml'),py("import xml.etree.ElementTree as E;open('value.txt','w').write(E.parse('items.xml').find(\"item[@id='2']\").text)")])
    elif family=='join_csv':
        rows=[['id','name'],['1',tag],['2','other']]; scores=[['id','score'],['2',m],['1',n]]; out=[['name','score'],[tag,n],['other',m]]; set_('data','Join names.csv and scores.csv on id; preserve names.csv order and output name,score in joined.csv with LF.',{'names.csv':table(rows),'scores.csv':table(scores)},{'joined.csv':table(out)},[read('names.csv'),read('scores.csv'),py("import csv;s={r['id']:r['score'] for r in csv.DictReader(open('scores.csv'))};w=csv.writer(open('joined.csv','w'),lineterminator='\\n');w.writerow(['name','score']);w.writerows((r['name'],s[r['id']]) for r in csv.DictReader(open('names.csv')))")])
    elif family=='heldout_log_summary':
        lines=[f'{tag} {v}' for v in vals]; out=str(sum(v for v in vals if v>50)); set_('heldout','Sum the numbers above 50 in log.txt; put the digits only in summary/result.txt. Preserve log.txt.',{'log.txt':'\n'.join(lines)},{'summary/result.txt':out},[read('log.txt'),shell('mkdir -p summary'),py("open('summary/result.txt','w').write(str(sum(int(x.split()[1]) for x in open('log.txt') if int(x.split()[1])>50)))")])
    elif family=='heldout_config_report':
        data={'project':tag,'ports':[n,m]}; out=f'{tag}: {n+m}\n'; set_('heldout','From metadata.json, create report.txt with project name, colon, space, sum of ports, newline.',{'metadata.json':json.dumps(data)},{'report.txt':out},[read('metadata.json'),py("import json;d=json.load(open('metadata.json'));open('report.txt','w').write(f\"{d['project']}: {sum(d['ports'])}\\n\")")])
    else: raise ValueError('Unknown broad task family: '+family)
    # Preserve all original files except explicitly changed or renamed ones.
    excluded={c['path'] for c in extra if c['kind']=='absent'}
    checks=[sha(p,v) for p,v in {**{p:v for p,v in init.items() if p not in excluded},**output}.items()]+extra
    return {'objective':objective,'initial':init,'checks':checks,'reference':actions+[{'action':'finish','message':'Completed.'}],'family':family,'category':category,'seed':seed,'heldout':family.startswith('heldout_'),'required_backend':'virtualbox','provenance':'original procedural reference'}

FAMILIES='search_logs sort_unique replace_text line_count file_backup recursive_find merge_notes csv_total csv_filter csv_sort json_extract json_to_csv word_frequency statistics sqlite_query config_repair python_bug python_syntax python_cli python_import shell_pipeline archive_extract checksum base64_decode html_extract html_repair markdown_report ini_extract deduplicate_csv permission_repair xml_extract join_csv'.split()
HELDOUT=['heldout_log_summary','heldout_config_report']
