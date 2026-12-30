import runpy, sys, pathlib
from remake import ai_garrison as a, payroll as p, winter_supply as w, city_revenue
from collections import Counter
runner=runpy.run_path('tools/trade34/run.py')
old=a.relieve
def dump(g,s):
 if s.day==1 and s.turn<55:
  print(s.turn,'SHU')
  for c in s.cities.values():
   if c.owner!='shu':continue
   officers=[s.officers[k] for k in c.roster.officer_ids]
   print(c.id,c.gold, c.grain,'tax',s.extension['city_revenue']['cities'][c.id]['previous'].get('gold',0), 'due',p.monthly_due(s,c)['gold'],'n',len(officers),'armed',sum(o.troops>0 for o in officers),'soldiers',sum(o.troops for o in officers),c.reserves,'danger',c.id in w.threatened(s),'near',[k for k in g._neighbors(c.id,s) if k in s.cities and s.cities[k].owner=='shu'])
 old(g,s)
a.relieve=dump
runner['one']('build/trade34/trace','budget','209-06',18402)
