"""Trace unresolved rations after district debit, without issuing another command."""
import json
from pathlib import Path
import runpy
import sys
from remake import local_finance as f, grain_market

engine = runpy.run_path('tools/trade34/run.py')
load = runpy.run_path
settle = f.family_rations
def sample(g,s,a,p,groups,t):
    settle(g,s,a,p,groups,t)
    for k in ('shangyong','yinping'):
        if k not in p:
            continue
        c=s.cities[k]
        debt=p[k]['grain'] + a[k]['stipend'].get('grain',0) - f.grain_rotation.payable(s,c) - a[k]['settlement'].get('grain_covered',0)
        if debt<=0:
            continue
        threats=f.winter_supply.threatened(s)
        district=next(group for group in groups if k in group)
        print(json.dumps(dict(city=k,owner=c.owner,turn=s.turn,due=debt,district=district,
          market=grain_market.row(s,k),threats=sorted(threats.intersection(district)),
          neighbors={j:s.cities[j].owner for j in g._neighbors(k,s) if j in s.cities},
          unpaid=a[k]['unpaid'], hungry=a[k]['hungry'], flow=a[k]['flow'],
          military=[r['status'] for r in s.extension['travel']['marches'] if r['target']==k and r['kind']=='attack'])),flush=True)
def window(*args,**kwargs):
    cfg=load(*args,**kwargs)
    if args[0]=='tools/perf31/run.py':
        cfg['engine'].PLAN['turns']=cfg['PLAN']['turns']=87
    return cfg
f.family_rations=sample
runpy.run_path=window
engine['one'](Path(sys.argv[1]),'budget','212-06',int(sys.argv[2]))
