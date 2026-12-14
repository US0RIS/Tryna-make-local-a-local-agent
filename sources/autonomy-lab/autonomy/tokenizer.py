"""Reversible byte BPE tokenizer trained locally, not borrowed from a pretrained model.
Whitespace and word groups are pretokenized; arbitrary Unicode remains representable.
"""
import collections,functools,json,re
PAT=re.compile(r'\s+|[\w]+|[^\w\s]+',re.UNICODE)
class ByteTokenizer:
    vocab_size=259;pad=256;bos=257;eos=258;merges=[]
    def encode(self,s):return list(s.encode('utf8',errors='replace'))
    def decode(self,t):return bytes(x for x in t if 0<=x<256).decode('utf8',errors='replace')
class BPETokenizer(ByteTokenizer):
    def __init__(self,merges):
        self.merges=[tuple(x) for x in merges];self.vocab_size=259+len(self.merges);self.ranks={p:i for i,p in enumerate(self.merges)};self.parts={i:bytes([i]) for i in range(256)}
        for i,(a,b) in enumerate(self.merges):
            if a not in self.parts or b not in self.parts:raise ValueError('Invalid tokenizer merge')
            self.parts[259+i]=self.parts[a]+self.parts[b]
    @functools.lru_cache(maxsize=16384)
    def chunk(self,b):
        x=list(b)
        while len(x)>1:
            pair=min(zip(x,x[1:]),key=lambda p:self.ranks.get(p,10**12))
            if pair not in self.ranks:break
            x=merge(x,pair,259+self.ranks[pair])
        return tuple(x)
    def encode(self,s):return [i for word in PAT.findall(s) for i in self.chunk(word.encode('utf8',errors='replace'))]
    def decode(self,t):return b''.join(self.parts.get(int(i),b'') for i in t).decode('utf8',errors='replace')
def merge(seq,pair,new):
    out=[];i=0
    while i<len(seq):
        if i+1<len(seq) and (seq[i],seq[i+1])==pair:out.append(new);i+=2
        else:out.append(seq[i]);i+=1
    return out
def train(texts,vocab=2048,max_chars=4000000):
    words=collections.Counter();seen=0
    for s in texts:
        if seen>=max_chars:break
        s=s[:max_chars-seen];seen+=len(s)
        words.update(tuple(w.encode('utf8',errors='replace')) for w in PAT.findall(s))
    merges=[]
    for step in range(max(0,vocab-259)):
        pairs=collections.Counter()
        for seq,n in words.items():
            for pair in zip(seq,seq[1:]):pairs[pair]+=n
        if not pairs:break
        pair,n=pairs.most_common(1)[0]
        if n<2:break
        merges.append(pair);new=collections.Counter()
        for seq,count in words.items():new[tuple(merge(seq,pair,259+step))]+=count
        words=new
    return BPETokenizer(merges)
