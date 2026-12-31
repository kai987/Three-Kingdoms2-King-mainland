from remake.session import CampaignSession
from pathlib import Path
import json
for i,r in enumerate(json.load(open('build/realm47/options.json'))):
 s=CampaignSession([Path('game/data/campaigns/200-01.json')],record_journal=False)
 s.command('new',dict(r,faction='observer',seed=2026),0)
 for t in range(31):
  g=s.game
  state=g.state
  if t%3==0:
   print(i,t,state.month,state.cities['hefei'].owner,[k for k,c in state.cities.items() if 955 in c.roster.officer_ids],955 in g._march_ids(state),state.extension['treasury']['cities']['runan']['governor'],state.officers[955].troops,state.extension['leaders'].get('wu'),flush=True)
  s.command('observe_turn',{},s.revision)
