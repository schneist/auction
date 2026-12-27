#!/usr/bin/env python3
"""Trial 76, before its calls: half the width of the 95 % intervals with 1, 2 and 3 runs, from the answers of the main trial (no model).

    python3 agents/round76/laeufe76.py"""
import json
import sys

sys.path[:0] = [".", "agents", "agents/round73", "agents/round75"]
import numpy as np, intervalle as iv, tabellen_artikel as ta
from fractions import Fraction
from pathlib import Path
v={f"{r['config']}-{r['round']}":r for r in json.loads(Path('agents/round40/vergleich.json').read_text())['rounds']}
keys=sorted(v); opt={k:x['exchange'] for k,x in v.items()}; q={k:float(Fraction(x['queue']['mean'])) for k,x in v.items()}; w=iv.draws(80)
print('model | half width, points of true statements, 1/2/3 runs | half width, surplus less queue, 1/2/3 | verdict 1/2/3')
for m in ta.ACHT:
    d=iv.gross(m)['pivot']; A=[];B=[];C=[]
    for n in (1,2,3):
        ok=[r for r in d['rows'] if r['bidder']==m and r['rule']=='pivot' and 'invalid' not in r and int(r['run'][4:])<=n]
        x={k:[0,0] for k in keys}
        for r in ok: x[r['round']][0]+=r['honest']; x[r['round']][1]+=1
        x=np.array([x[k] for k in keys],float); s=100*(w@x[:,0])/(w@x[:,1]); lo,hi=np.percentile(s,[2.5,97.5]); A.append((hi-lo)/2)
        per={}
        for j in d['joint']:
            if j['bidder']==m and j['rule']=='pivot' and int(j['run'][4:])<=n: per.setdefault(j['round'],[]).append(j['surplus'])
        z,c=iv.paar({k:sum(y)/len(y) for k,y in per.items()},q,opt,keys,w); B.append((z[2]-z[1])/2); C.append(iv.verdict(z)+f' {z[0]:+.1f}[{c}]')
    print(m,'|',' '.join(f'{a:.1f}' for a in A),'|',' '.join(f'{b:.1f}' for b in B),'|',' ; '.join(C))
