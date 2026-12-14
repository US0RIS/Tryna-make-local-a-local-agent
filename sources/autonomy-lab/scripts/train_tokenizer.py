"""Train original BPE merges from bundled or explicitly selected local corpora."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from autonomy.tokenizer import train
from autonomy.corpus import rows,open_text,BUNDLED,GUI_BUNDLED

def main():
 p=argparse.ArgumentParser();p.add_argument('--vocab',type=int,default=2048);p.add_argument('--max-chars',type=int,default=4000000);p.add_argument('--input',action='append',default=[]);p.add_argument('--output',default=str(BUNDLED.parent/'tokenizer.json'));a=p.parse_args()
 def texts():
  for path in [BUNDLED,GUI_BUNDLED]+[Path(x) for x in a.input]:
   if path.name.endswith(('.jsonl','.jsonl.gz')):
    for r in rows(path):yield r['prompt']+'\n'+r['response']+'\n'
   else:
    with open_text(path) as f:yield from f
 t=train(texts(),a.vocab,a.max_chars);Path(a.output).write_text(json.dumps({'merges':t.merges,'vocab_size':t.vocab_size,'origin':'locally trained byte BPE'},separators=(',',':')),encoding='utf8');print('Vocabulary:',t.vocab_size)
if __name__=='__main__':main()
