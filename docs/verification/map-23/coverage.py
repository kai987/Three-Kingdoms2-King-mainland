"""Feed committed city views to the shipped JS. Check against independent campaign bills."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'source'))
from remake import city_economy, domestic, payroll, public_granary, regional_hazards
from remake.session import CampaignSession

project = """
const grain=require('./game/map-grain.js');
const input=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const report=grain.prepare(input);
const data=report.rows.map(({site,...r})=>r);
console.log(JSON.stringify(data));
"""
seed = 2026
for file in json.loads((ROOT/'game/data/campaigns/index.json').read_bytes())['catalogs']:
    path = ROOT/'game/data'/file
    session = CampaignSession([path], record_journal=False)
    session.command('new', dict(faction='observer', seed=seed, disaster_rules_version=13,
                                public_granary_version=1), 0)
    game = session.game
    state = game.state
    saved = session.export_save(compact=True)
    view = session.view()
    catalog = view['catalog']
    packet = dict(active=[dict(id=k) for k in state.cities],
                  game=dict(cities=view['game']['cities'], player='observer'),
                  catalog={k: catalog[k] for k in ('city_grain_balance', 'city_agriculture',
                           'map_regional', 'map_chronicle', 'logistics', 'facilities') if k in catalog})
    result = subprocess.run(['node','-e',project], input=json.dumps(packet), cwd=ROOT,
                            text=True, capture_output=True, check=True)
    rows = json.loads(result.stdout)
    assert len(rows) == len(state.cities) and {r['id'] for r in rows} == state.cities.keys()
    stationed = city_economy.stationed_troops(game, state)
    upkeep = city_economy.garrison_grain(game, state, stationed=stationed)
    seats = public_granary.headquarters(game, state)
    for row in rows:
        key = row['id']
        city = state.cities[key]
        produced = expense = 0
        if city.owner != 'neutral':
            income = city_economy.monthly_income(game, key, state)
            produced = income['grain'] + domestic.earned_grain(state, key, income)
            population = state.extension['city_development']['cities'][key]['population']
            town = city_economy.town_level(game, state, key)
            expense = (city_economy.civilian_grain(population, town, state=state)
                       + upkeep[key] + payroll.monthly_due(state, city)['grain'])
        expected = dict(id=key, owner=city.owner, stock=city.grain, production=produced,
                        net=produced-expense, fixed=expense,
                        days=city.grain*30//expense if expense else None,
                        risk='none' if not expense else 'urgent' if city.grain < expense else
                        'low' if city.grain < expense*3 else 'safe',
                        capacity=public_granary.capacity(game, state, city, seats),
                        crop=regional_hazards.crop_percent(state, key, (state.year, state.month)),
                        carry=0, inbound=0)
        assert expected == row, (path.stem, expected, row)
    assert saved == session.export_save(compact=True)
    print(json.dumps(dict(scenario=path.stem, seed=seed, sha256=sha256(path.read_bytes()).hexdigest(),
        checksum=saved['checksum'], cities=len(rows), low=sum(r['risk'] in ('urgent','low') for r in rows),
        loss=sum(r['net']<0 for r in rows), crop=sum(r['crop']>0 for r in rows),
        report=sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest())), flush=True)
