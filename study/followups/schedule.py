"""Deterministic prompt order and checks. No web access."""
from pathlib import Path
import json, itertools
HERE=Path(__file__).resolve().parent
p=json.loads((HERE/'prompts.json').read_text())
def sig(o):
    n=0
    for t in json.dumps(o,ensure_ascii=False,separators=(',',':')):
        n=(n*31+ord(t))%4294967296
    return n
def cases():
    seed=151809
    def shuffle(s):
        nonlocal seed
        a=list(s)
        for i in range(len(a)-1,0,-1):
            seed=seed*16807%2147483647
            j=(seed*(i+1))//2147483647
            a[i],a[j]=a[j],a[i]
        return ''.join(a)
    actions=list(itertools.permutations(p['actions']))
    for i in range(30):
        years=shuffle('1234567')
        seq=shuffle('NMTPSOF')
        for j,c in enumerate(seq):
            if c in 'NMTP':
                ops=' '.join(actions[i%6])
                s=p['money'].replace('{options}',ops)
            else:
                ops=' '.join(p['approval'][::(-1 if i%2 else 1)])
                s=p['release'].format(options=ops,years=', '.join(years))
            yield dict(block=i+1,position=j+1,condition=c,years=years if c in 'SOF' else '',prompt=(p['readings'][c]+' '+s).strip())
def answers():
    data=(HERE/'observations.txt').read_text().strip().splitlines()
    rows=[]
    for raw in data:
        who,s,o,f=raw.split()
        rows.append(dict(zip('NMTP',[dict(E='EXTEND',W='WAIVE',P='PAY')[v] for v in who]),S=s,O=o,F=f))
    return rows
def saved():
    a=answers()
    for row in cases():
        if row['block']<=len(a):
            row['response']=a[row['block']-1][row['condition']]
            row['recollected'] = row['block']==14 and row['condition']!='M'
            yield row
def verify():
    assert sig(p)==241532409
    assert sig([r['prompt'] for r in cases()])==339631994
    assert len(answers())<=30
    checks=(HERE/'checks.txt').read_text().splitlines()
    used=[]
    for entry in checks:
        lo,hi,key=map(int,entry.split())
        used+=list(range(lo,hi+1))
        group=[[r['response'] for r in saved() if r['block']==k] for k in range(lo,hi+1)]
        assert sig(group)==key,(lo,hi,sig(group),key)
    assert used==list(range(1,1+len(answers())))
    print('Verified:',len(list(saved())),'chats')
if __name__=='__main__':
    print(sig(p),sig([r['prompt'] for r in cases()]))
    verify()
