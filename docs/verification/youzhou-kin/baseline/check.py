"""Run in the root of the game checkout, with PYTHONPATH=source."""
from hashlib import sha256
from pathlib import Path
from json import dumps
from remake.session import CampaignSession

out=Path(__file__).resolve().parent
catalog=Path('game/data/campaigns/184-02.json')
files=[catalog,Path('game/assets/map-presentation.json'),Path('source/remake/session.py'),
       Path('source/remake/map_presentation.py'),Path('source/remake/world_campaign.py'),Path('game/app.js')]
(out/'inputs.sha256').write_text(''.join(f'{sha256(p.read_bytes()).hexdigest()}  {p}\n' for p in files))
report=[]
for full in [False,True]:
    s=CampaignSession([catalog],record_journal=False)
    preview=s._scenario_previews()[0]
    assert (preview['year'],preview['month'])==(184,2)
    playable={f['id']:f['city'] for f in preview['factions']}
    assert playable['liu_yan']=='yan' and 'shu' not in playable
    s.command('new',dict(faction='han',full_world=full,seed=18402),0)
    v=s.view()
    d=s.game.catalog.data
    assert (v['game']['year'],v['game']['month'])==(184,2)
    assert bool(d.get('full_world'))==full
    seats={c['id']:c['name'] for c in v['catalog']['cities']}
    for key in ['yan','fanyang']:
        city=s.game.state.cities[key]
        names=[s.game.catalog.by_id[i]['name'] for i in city.roster.officer_ids]
        ruler=s.game.catalog.by_id[d['faction_rulers'][city.owner]]['name'] if city.owner!='neutral' else None
        a=(preview['initial_owners'][key],preview['city_names'][key],preview['map_names'][key])
        b=(city.owner,seats[key],v['catalog']['map_names'][key])
        assert a==b,(a,b)
        report.append(dict(map='world' if full else 'core',city=key,owner=a[0],seat=a[1],map_alias=a[2],
                           ruler=ruler,roster=names,basis=d['city_history'][key]['opening']['basis']))
assert len(report)==4
(out/'result.json').write_text(dumps(report,ensure_ascii=False,indent=2)+'\n')
for row in report:
    print(*row.values())
