"""Matched, fixed three-turn windows. Do not infer long-term balance."""
from pathlib import Path
from unittest.mock import patch
import json
from remake import city_economy
from remake.session import CampaignSession
rules=json.loads(Path('docs/verification/map-567/rules.json').read_text())
print('opening treatment turn date meal_calls residents stocks marches'.replace(' ','\t'), flush=True)
for date in ('184-02','208-10'):
    for label in ('control','march','fields','both'):
        ss=CampaignSession([Path(f'game/data/campaigns/{date}.json')],record_journal=False)
        options=dict(rules,seed=18402,faction='observer',agriculture=5,cattle_freight=True,industry=8,full_world=True)
        if label in ('march','both'): options['terrain_march']=True
        if label in ('fields','both'): options['farmland']=True
        ss.command('new',options,0)
        for tick in range(3):
            with patch.object(city_economy,'settle_turn_grain',wraps=city_economy.settle_turn_grain) as debit:
                ss.command('observe_turn',{},ss.revision)
                assert debit.call_count==1,(date,label,tick,debit.call_count)
            s=ss.game.state
            people=sum(r['population'] for r in s.extension['city_development']['cities'].values())
            print(date,label,s.turn,f'{s.year}-{s.month:02}-{s.day:02}',debit.call_count,people,
                  sum(c.grain for c in s.cities.values()),len(s.extension['travel']['marches']),sep='\t',flush=True)
        snap=ss.export_save(compact=True)
        ss.load_save(snap,ss.revision)
        assert snap==ss.export_save(compact=True)
