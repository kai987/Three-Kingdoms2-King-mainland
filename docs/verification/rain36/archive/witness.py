from test_remake_historical_disasters import campaign
from remake import regional_hazards as r, city_economy as ce
c=campaign('208-10','wei',13)
c.open(10,13,'wei')
for t in (3,4,5,6,7):
 s=c.at(t)
 print(t, r.view(s)['cities'].get('hepu'),ce._normal_income(c.session.game,'hepu',s,(s.year,s.month),None)['grain'],ce.monthly_income(c.session.game,'hepu',s)['grain'])
