"""Paired full-world games and single-factor scenarios. Run with PYTHONPATH=source."""
import csv
import json
from pathlib import Path
from types import SimpleNamespace
from statistics import median
import sys

from area import ROOT, SOURCE, OUTPUT, compile_area
from remake import disaster_costs as costs
from remake.session import CampaignSession


def prices(scope, ability=50, people=100):
    factor = costs.basis(scope, SimpleNamespace(intellect=ability, politics=ability))
    return tuple(costs.fee(base, factor['factor']) for base in (25, 28, 26, 34)) + (costs.relief(people, factor),)


def controls(target):
    normal = dict(population=10000, tier='normal', level=0, affected_cells=0)
    with (target / 'controls.tsv').open('w', encoding='utf-8', newline='') as stream:
        out = csv.writer(stream, delimiter='\t', lineterminator='\n')
        out.writerow(['population','tier','level','affected_cells','skill','prep_min','prep_max','farm_min','farm_max','relief_100'])
        def sample(ability=50, **change):
            scope = dict(normal, **change)
            q = prices(scope, ability)
            out.writerow([*scope.values(), ability, *q])
            return q
        small = sample()
        pop = sample(population=100000)
        large = sample(population=100000, tier='large')
        giant = sample(population=100000, tier='giant')
        assert all(s < p < l < g and 10*l >= 14*s for s,p,l,g in zip(small,pop,large,giant))
        by_level = [sample(level=n, affected_cells=50) for n in (1,2,3)]
        by_area = [sample(level=2, affected_cells=n) for n in (10,100,300)]
        by_skill = [sample(n, level=2, affected_cells=100) for n in (90,50,10)]
        storm = [sample(population=people, tier=tier, level=2, affected_cells=100)
                 for people, tier in ((10000,'normal'),(100000,'large'),(100000,'giant'))]
        assert all(10*l >= 14*s for s,l in zip(storm[0],storm[1]))
        for group in (by_level, by_area, by_skill, storm):
            assert all(a < b < c for a,b,c in zip(*group))


def audit(target):
    target.mkdir(exist_ok=True, parents=True)
    assert OUTPUT.read_text(encoding='utf-8') == compile_area()
    controls(target)
    with SOURCE.open(encoding='utf-8') as stream:
        gis = {(int(r['opening']), r['city']): int(r['dry_cells']) for r in csv.DictReader(stream, delimiter='\t')}
    mismatches = []
    seen, rows, stats = set(), [], []
    folder = ROOT/'game/data'
    paths = [folder/file for group in ('campaigns','supplements')
             for file in json.loads((folder/group/'index.json').read_bytes())['catalogs']]
    for path in paths:
        s = CampaignSession([path], record_journal=False)
        payload = dict(faction='observer',seed=20810,full_world=True,disaster_rules_version=20)
        s.command('new', payload, 0)
        old = s.game.to_dict()
        s.command('new', dict(payload, disaster_cost_version=1), s.revision)
        new = s.game.to_dict()
        assert new['extension']['facilities'].pop(costs.FIELD) == 1
        assert old == new, path
        g = s.game
        date = g.catalog.data['start_year']*100 + g.catalog.data['start_month']
        start = len(rows)
        for key,city in sorted(g.state.cities.items()):
            seen.add((date,key))
            scope = costs.district(g, g.state, key)
            if scope['district_cells'] != gis.get((date,key)):
                mismatches.append([date,key,scope['district_cells'],gis.get((date,key))])
            # Standardize 20% of each city's land and the same 100 evacuees.
            fixed = dict(scope, level=2, affected_cells=(scope['district_cells']+4)//5)
            prices20 = prices(fixed)
            assert min(prices20[0], prices20[2]) > 26 and prices20[-1] > 1
            rows.append((date, key, city.gold, scope['population'], scope['tier'], scope['district_cells'],
                         scope['coverage'], scope['level'], scope['affected_cells'], *prices(scope)[:2], *prices20))
        sample = rows[start:]
        stats.append((date, len(sample), sum(r[6]>0 for r in sample), *[median(r[i] for r in sample) for i in (10,12,14,15)]))
        print(date, len(sample), flush=True)
    for (date,key) in sorted(gis.keys()-seen):
        mismatches.append([date,key,None,gis[date,key]])
    for name, header, data in (
        ('pairs','opening city gold pop tier dry coverage level affected opening_min opening_max prep_min prep_max farm_min farm_max relief_100',rows),
        ('openings','opening cities affected median_opening_max median_prep_max median_farm_max median_relief_100',stats),
        ('unmatched','opening city game_cells gis_cells',mismatches)):
        with (target / (name+'.tsv')).open('w', encoding='utf-8', newline='') as stream:
            out = csv.writer(stream, delimiter='\t', lineterminator='\n')
            out.writerow(header.split())
            out.writerows(data)
    print('paired',len(rows),'unmatched',len(mismatches),'affected',sum(r[6]>0 for r in rows))
    assert not mismatches and len(stats)==30 and len(rows)==len(gis)


if __name__ == '__main__':
    audit(Path(sys.argv[1]))
