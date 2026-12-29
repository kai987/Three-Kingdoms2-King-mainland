"""Recompute the waterworks ledger from the pinned policy and game data."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'source'))
from remake import (farmland, irrigation, linked_weather, public_works as works,
                    regional_hazards, strategy, world_campaign)
from remake.campaign import Campaign, Catalog
from remake.march_core import using_backend

DATA = ROOT/'game/data'
OUT = ROOT/'docs/verification/irrigation'
PLAN = json.loads((OUT/'plan.json').read_bytes())


class Headless(Campaign):
    def view(self):
        return self.revision


def openings():
    pack, results = None, {}
    for group in ('campaigns', 'supplements'):
        for path in json.loads((DATA/group/'index.json').read_bytes())['catalogs']:
            base = Catalog(DATA/path, playable=True)
            if pack is None:
                pack = world_campaign.additions(base.data)
            historical = base.data['main_scenario']['group'] != 'if'
            item = dict(sha256=hashlib.sha256((DATA/path).read_bytes()).hexdigest(), historical=historical)
            for label, catalog in zip(PLAN['maps'], (base, world_campaign.expand(base, pack)), strict=True):
                g = Headless(catalog)
                g.command('new', dict(seed=PLAN['seed'], faction='observer'), 0)
                s = g.state
                before = g.export_save()['checksum']
                rows = works.view(g, s)
                assert rows == works.view(g, s) and before == g.export_save()['checksum']
                water = {r['key']:r['irrigation']['reaches'] for r in rows if 'irrigation' in r}
                assert set(water) == (set(PLAN['works']) if historical else set())
                for key, reaches in water.items():
                    assert reaches == expected(key) and set(reaches) <= s.cities.keys()
                item[label] = [len(s.cities), len(water), sum(map(len, water.values()))]
            results[path] = item
    assert len(results) == PLAN['scenarios'] and sum(r['historical'] for r in results.values()) == 24
    return results


def expected(key):
    weights = {works.PLANS[key].city:100, **PLAN['secondary_percent'].get(key, {})}
    return {city: dict(zip(PLAN['columns'], ((v*w+50)//100 for v in PLAN['works'][key]), strict=True))
            for city, w in weights.items()}


def sweep(g, protection, rain, kind):
    counts = dict.fromkeys(protection, 0)
    for sample in range(PLAN['risk_draws']):
        data = regional_hazards.empty()
        def draw(label, *args, limit=100):
            return {'rain-band':2, 'irrigation':sample}.get(label, rain)
        for turn in range(1, 4):
            hits = {}
            linked_weather.water(g.catalog, data, (234,7,1), turn, set(counts), hits,
                                 draw, protection=protection)
        for city in counts:
            counts[city] += kind in hits.get(city, {})
    assert all(n == PLAN['risk_draws']-protection[c][kind] for c,n in counts.items()), (kind, counts, protection)
    return counts


def exercise(g, key):
    plan = works.PLANS[key]
    s = deepcopy(g.state)
    s.year, s.month = plan.date
    home = s.cities[plan.city]
    home.owner, home.gold, home.grain = 'wei', 10000, 80000
    rows = s.extension['city_development']['cities']
    rates = expected(key)
    rows[home.id]['population'] = 200000
    for c in rates:
        rows[c]['land'] = farmland.limit(g, c)
    def fields(c):
        return farmland.details(g, s, c, rows[c], 1, 9999999)
    before = {c:fields(c) for c in rates}
    start = s.rng.draws
    works.order(g, s, home, dict(action='public_work', city=home.id, project=key))
    for s.turn in range(1, plan.months*3+1):
        strategy.settle(g, s)
        strategy.settle(g, s)
    job = works.records(s)[key]
    assert job['finish'] == s.turn and not works.protections(s, s.turn)
    protection = works.protections(s, s.turn+1)
    assert protection == {c:{k:r[k] for k in ('flood','drought')} for c,r in rates.items()}
    record = {}
    for c, r in rates.items():
        a, b = before[c], fields(c)
        assert a['area'] == b['area'] and a['pasture_cap'] == b['pasture_cap']
        assert b['farm_cap'] == a['farm_cap']+(a['farm_cap']*r['area']+50)//100, (key,c,a,b)
        assert abs(b['yield_per_km2'] - a['yield_per_km2']*(100+r['crop'])/100) <= .002
        for hazard in ('flood', 'drought'):
            assert irrigation.residual(s,c,hazard,s.turn+1,100) == 100-r[hazard]
        record[c] = {k:[a[k],b[k]] for k in ('area','farm_cap','yield_per_km2','peak')}
    hits = {k:sweep(g, protection, rain, k) for k,rain in [('flood',0),('drought',999)]}
    s.turn += PLAN['service_period_turns']
    cash = home.gold
    strategy.settle(g, s)
    strategy.settle(g, s)
    paid = cash-home.gold
    assert len(job['care']) == 1 and paid == max(5,(plan.fee+19)//20)+17*((plan.timber+4)//5)+12
    assert s.rng.draws == start
    return dict(finish=job['finish'], fields=record, hits=hits, upkeep=job['care'][0])


if __name__ == '__main__':
    with using_backend('python'):
        game = Headless(Catalog(DATA/'campaigns/234-02.json'))
        game.command('new', dict(seed=PLAN['seed'], faction='wei', farmland=True, disaster_rules_version=13), 0)
        results = {k:exercise(game,k) for k in PLAN['works']}
        report = dict(works=results, openings=openings())
    target = OUT/'results.json'
    text = json.dumps(report, indent=2, ensure_ascii=False)+'\n'
    if '--write' in sys.argv:
        target.write_text(text)
    elif text != target.read_text():
        raise SystemExit('Irrigation results differ')
    print('60 openings, 10 full commissions and annual payments, 13 benefit checks, 2600 water rolls passed')
