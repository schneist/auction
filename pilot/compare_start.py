"""Compare a run with the greedy start (P8) against the P7 runs at 60 s, from their traces.

  python3 pilot/compare_start.py P8.json P7.json

Per variant, bids and size: spend relative to the best final spend of P7 (500 s, both
formulations), median / max, for the greedy-start run at its end (60 s including the heuristic) and
for P7's tight and basic runs at 60 s; the same at 20 s; and the gap at 60 s. Then how often each is
the best of the three (ties count for each).
"""
import json,statistics as st,sys
from collections import defaultdict
p8=json.load(open(sys.argv[1]))['runs']; p7=json.load(open(sys.argv[2]))['runs']
K=lambda r:(r['variant'],r['seed'],r['suppliers'],r['items'],r['policy'])
def at(r,t):
    x=next(x for x in r['trace'] if x['seconds']==t); return x['primal'],x['dual']
best500={}; tr=defaultdict(dict)
for r in p7:
    k=K(r); best500[k]=min(best500.get(k,1e99),r['spend'])
    tr[k][r['formulation']]=r
rows=defaultdict(lambda: defaultdict(list)); wins=defaultdict(int)
for r in p8:
    k=K(r); b=best500[k]
    g=tr[k]
    c={'greedy':r['spend']}
    for f in ('tight','basic'):
        p,_=at(g[f],60); c[f]=p if p else float('inf')
    m=min(c.values())
    for n,v in c.items(): wins[(k[0],n)]+= v<=m+0.5
    key=(k[0],k[4],k[2],k[3])
    for n,v in c.items(): rows[key][n].append(v/b)
    rows[key]['gap'].append(r['gap'] if r['gap'] is not None else 1)
    rows[key]['gapT'].append(max(0,(c['tight']-at(g['tight'],60)[1])/c['tight']) if c['tight']<1e99 else 1)
    p20,_=at(r,20) if r.get('trace') else (None,None)
    rows[key]['g20'].append((p20/b) if p20 else float('inf'))
    rows[key]['t20'].append((at(g['tight'],20)[0] or float('inf'))/b)
f=lambda xs:f"{100*st.median(xs):.0f}" if st.median(xs)<1e9 else "-"
print("| variant | bids | suppliers × items | heuristic + tight, 60 s | tight, 60 s (P7) | basic, 60 s (P7) | heuristic + tight at 20 s | tight at 20 s (P7) | gap at 60 s: heuristic + tight / tight |")
print("|---|---|---|---|---|---|---|---|---|")
for v in "AB":
  for pol in ("total","incremental"):
    for s,i in [(10,10),(10,30),(10,50),(30,10),(30,30),(30,50)]:
      d=rows[(v,pol,s,i)]
      print(f"| {v} | {pol} | {s}×{i} | {f(d['greedy'])} / {f([max(d['greedy'])])} % | {f(d['tight'])} / {f([max(d['tight'])])} % | {f(d['basic'])} / {f([max(d['basic'])])} % | {f(d['g20'])} % | {f(d['t20'])} % | {100*st.median(d['gap']):.1f} / {100*st.median(d['gapT']):.1f} % |")
print(dict(wins))
