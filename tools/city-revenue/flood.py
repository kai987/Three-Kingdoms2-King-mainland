"""Recheck all unequal opening quotes on the archived control, holding other losses fixed."""
import json
from pathlib import Path

from remake import regional_hazards
from remake.city_economy import monthly_income
from remake.session import CampaignSession

root = Path('build/city-revenue')
plan = json.loads(Path('docs/verification/city-revenue/plan.json').read_text())
options = json.loads(Path(plan['rules']).read_text()) | plan['options']
control, trial = [json.loads((root/(k+'.json')).read_text())['starts'] for k in ('control', 'trial')]
print('scenario full city flood population damage industry reference control restored trial')
for key, rows in control.items():
    changed = [city for city, pair in rows.items() if trial[key][city] != pair]
    if not changed:
        continue
    scenario, scope = key.rsplit('-', 1)
    full = bool(int(scope))
    directory = 'supplements' if scenario=='279-11' else 'campaigns'
    ss = CampaignSession([Path('game/data')/directory/(scenario+'.json')], record_journal=False)
    ss.command('new',dict(options,full_world=full,disaster_rules_version=20 if full else 19),0)
    state = ss.game.state
    for city in changed:
        level = regional_hazards.current(state)[city]['flood']
        damage = state.extension['facilities']['cities'][city]['damage']
        row = state.extension['city_development']['cities'][city]
        before = row['industry']
        assert before < row['baseline']['industry']
        assert monthly_income(ss.game,city,state)['gold']==rows[city][1]
        row['industry'] = row['baseline']['industry']
        restored = monthly_income(ss.game,city,state)['gold']
        row['industry'] = before
        print(scenario,scope,city,level,row['population'],damage,before,row['baseline']['industry'],
              rows[city][1],restored,trial[key][city][1])
        assert restored==trial[key][city][1]
