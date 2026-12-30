"""Isolated pressure experiment. No ownership, marches, income or AI simulated."""
import csv
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

from remake import regional_hazards as regional, world_climate as climate
from remake.session import CampaignSession

root = Path('build/m553')
session = CampaignSession([Path('game/data/campaigns/208-10.json')],record_journal=False)
session.command('new',dict(faction='observer',seed=2026,full_world=True,
                           disaster_rules_version=20,weather_rules_version=23),0)
game = session.game
active = set(climate.MONTHS)
months = Counter()
totals = Counter()
for seed in range(2026,2036):
    state = SimpleNamespace(cities=game.state.cities, extension=game.state.extension, seed=seed)
    data = regional.empty()
    for i in range(36*5):
        month = i//3%12+1
        date = (209+i//36, month, i%3*10+1)
        regional.step(game.catalog,state,data,date,i+1,active,{})
        cells = data['habitat'].get(str(i+1),{})
        wet = set(cells.get('wet',()))
        dry = set(cells.get('deficit',()))
        snow = set(cells.get('snowing',()))
        assert not wet&dry and snow<=wet
        for key in wet:
            months[key,month,'wet']+=1
        for key in snow:
            assert climate.MONTHS[key][month-1].snow>0
            months[key,month,'snowing']+=1
        for key,hits in data['history'][-1]['hits'].items():
            normal = climate.MONTHS[key][month-1]
            assert key not in wet or not ({'drought','dust'} & hits.keys())
            assert key not in snow or 'flood' not in hits
            assert 'drought' not in hits or normal.mean>0
            if normal.low>=10:
                assert not {'snow','cold','frost'} & hits.keys()
            for hit in hits:
                months[key,month,hit]+=1
                totals[hit]+=1
with (root/'exposure.tsv').open('w') as f:
    w = csv.writer(f,delimiter='\t',lineterminator='\n')
    labels = ['wet','snowing',*sorted(totals)]
    w.writerow(('id','basin','month','phase','samples',*labels))
    for key,year in sorted(climate.MONTHS.items()):
        for m,normal in enumerate(year,1):
            w.writerow((key,climate.BASIN[key],m,normal.phase,150,*[months[key,m,k] for k in labels]))
for key,wet,dry in [('kabul',3,7),('pataliputra',7,1),('yediao',1,8),('orkhon',7,1)]:
    print(key,wet,months[key,wet,'wet'],dry,months[key,dry,'wet'])
    assert months[key,wet,'wet']>months[key,dry,'wet']
print('71 sites, 23 basins, 1800 intervals, normal/risk checks passed',dict(totals))
