from test_remake_historical_disasters import campaign
from remake import regional_hazards as h,road_disasters as r
c=campaign('208-10','wei',13)
s=c.session.game.state
cat=c.session.game.catalog
for seed in range(1,801):
 s.seed=seed
 d=h.empty()
 for t in range(1,7):
  dt=r.date_at(s,t)
  h.step(cat,s,d,dt,t,set(s.cities),{})
  for city,hits in d['history'][-1]['hits'].items():
   if 'typhoon' in hits and any(row['hits'].get(city,{}).get('drought') for row in d['history'][:-1]):
    print(seed,dt,t,city,s.cities[city].owner,[row['hits'].get(city) for row in d['history']])
    if s.cities[city].owner!='neutral':quit()
