#!/bin/sh
# Exercise the current UI preset with the same controlled shortage in both versions.
set -eu
export PYTHONPATH=source:game:tests
TK_LAB_DEFAULTS=$(node -e "const code=require('fs').readFileSync('game/app.js','utf8').match(/function newCampaignRules\(\)\{[\s\S]*?\n\}/)[0];console.log(JSON.stringify(Function(code+';return newCampaignRules()')()))")
export TK_LAB_DEFAULTS
nice -n 14 python3 -B - <<'PY'
import os,json
from test_remake_historical_disasters import campaign
from remake import transport_coordination as coord, logistics, grain_units, command_books
rules=json.loads(os.environ['TK_LAB_DEFAULTS'])
rules.pop('disaster_rules_version')
for version in (17,18):
 c=campaign('208-10','observer',version=version,**rules)
 c.open(2026,version,'observer',lifespan='none',**rules)
 g=c.session.game
 s=g.state
 s.phase="ai"
 for k,city in s.cities.items():
  if city.owner=='wu':
   city.grain=5000
   city.gold=3000
 city=s.cities['danyang'];city.grain=city.gold=0
 s.cities['wujun'].grain=5100
 s.extension['city_development']['cities']['danyang'].update(land=0,governance=0)
 s.soldiers['recruited']+=30000-city.reserves
 city.reserves=30000
 with grain_units.using(s):
  logistics.prepare_ai(g,s,'wu')
  events=[]
  with coord.observing(lambda e,row:events.append(row) if e=='dispatch' else None):
   coord.run(g,s,'wu','urgent')
  print(version,len(events),[(x['channel'],x['source'],x['target'],x['load']) for x in events])
  assert [(x['channel'],x['source'],x['target'],x['load']) for x in events] == (
      [('regional','yuzhang','danyang',2231)] if version==18 else [])
  coord.validate(s)
PY
