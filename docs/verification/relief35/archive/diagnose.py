import runpy
from remake import local_finance as f, grain_market
import json
old=f.family_rations
def diagnose(g,s,a,p,groups,t):
 k='tianshui'
 if k in p and p[k]['grain']>f.grain_rotation.payable(s,s.cities[k]):
  siege=f.winter_supply.threatened(s)
  for group in groups:
   if k not in group: continue
   print(s.turn,k,p[k],grain_market.row(s,k),flush=True)
   for key in group:
    c=s.cities[key]; r=a[key]; q=f.city_economy.town_level(g,s,key);m=f.city_economy.civilian_grain(s.extension['city_development']['cities'][key]['population'],q,state=s)+(t if t is not None else f.city_economy.garrison_grain(g,s)).get(key,0)+p[key]['grain']
    print(key,'danger',key in siege,'gr',c.grain,'free',f.strategic_granary.available(s,c),'eligible',f.grain_rotation.payable(s,c),'need',m,'excl',bool(r['hungry']),bool(r['debt']),r['unpaid'],r['flow']['due'],flush=True)
 old(g,s,a,p,groups,t)
f.family_rations=diagnose
runner=runpy.run_path('tools/trade34/run.py')
origin=runpy.run_path
def setup(*a,**kw):
 data=origin(*a,**kw)
 if a[0]=='tools/perf31/run.py':
  data['engine'].PLAN['turns']=data['PLAN']['turns']=66
 return data
runpy.run_path=setup
runner['one']('build/relief35/trace','budget','207-09',18402)
