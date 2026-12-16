"""Reproduce the regional weather sample. Writes JSONL to stdout only by default."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from test_remake_regional_hazards import Regional
from remake import regional_hazards as hazards, seismic_field, treasures
from remake.session import CampaignSession


def record(**values):
    print(json.dumps(values, ensure_ascii=False, sort_keys=True, separators=(',', ':')), flush=True)


def openings():
    data = ROOT / 'game/data'
    entries = json.loads((data / 'campaigns/index.json').read_text(encoding='utf-8'))['catalogs']
    paths = sorted(data / entry for entry in entries)
    if len(paths) != 29 or len(set(paths)) != 29:
        raise ValueError('Expected 29 scenario files for this sample')
    for path in paths:
        case = Regional()
        case.session = CampaignSession([path], record_journal=False)
        case.open(1, 8, 'observer')
        state = case.session.game.state
        case.reload(True)
        record(scenario=path.stem, seed=1, sha256=sha256(path.read_bytes()).hexdigest(),
               cities=len(state.cities), reports=hazards.current(state))


def seasons(case, examples):
    sample = {(1, 5): 'dust', (1, 12): 'watch', (1, 14): 'locust', (2, 20): 'typhoon'}
    totals = Counter()
    for seed, faction in ((1, 'dong_zhuo'), (2, 'shi_xie')):
        case.open(seed, 8, faction)
        watch = []
        for turn in range(1, 38):
            state = case.at(turn)
            data = hazards.pool(state)
            hits = hazards.current(state)
            for city, kinds in hits.items():
                if 'locust' in kinds:
                    case.assertIn(city, watch)
                totals.update(kinds.keys())
            watch = sorted(k for k, v in data['density'].items() if hazards.WATCH <= v < hazards.SWARM)
            record(seed=seed, turn=turn, date=[state.year,state.month,state.day], faction=faction,
                   hits=hits, crop=data['crop'], watch=watch, density=data['density'],
                   water=data['habitat'].get(str(turn),{}))
            name = sample.get((seed, turn))
            if examples and name:
                with (examples / (name + '.json')).open('x', encoding='utf-8') as f:
                    json.dump(case.session.export_save(compact=True), f, ensure_ascii=False, separators=(',',':'))
            if name or turn % 6 == 0 or turn == 37:
                case.reload(True)
    case.assertEqual(set(totals), set(hazards.RULES))
    record(city_turns=totals)


def pairs(case):
    for version in (7, 8):
        for order in ('transfer', 'dispatch_transport', 'sea'):
            sea = order == 'sea'
            if sea:
                case.open(2, version, 'shi_xie')
                case.at(20)
                case.order('transfer', source='jiaozhi',target='rinan',officers=[340],route_mode='sea')
            else:
                case.open(1, version)
                cargo = dict(cargo=dict(gold=100,grain=900,reserves=100)) if order=='dispatch_transport' else {}
                case.order(order, source='hanzhong',target='zitong',officers=[937],route_mode='land',**cargo)
            state = case.at(21 if sea else 2)
            log = next(seismic_field.columns(state))[-1]['supply']
            case.assertEqual(log['route_days'],10 if version==7 else 4 if sea else 7)
            record(version=version, order=order, seed=state.seed, turn=state.turn,
                   days=log['route_days'], elapsed=log['elapsed_days'], consumed=log['consumed'])
            case.reload(True)
        case.open(1, version, 'ma_teng')
        t = case.at(5)
        g = case.session.game
        g._start_expanded_battle(t,t.cities['anding'],t.cities['jingzhao'],[968])
        treasures.synchronize(g,t)
        g.validate(t)
        record(version=version,seed=1,turn=5,points=t.battle['extended']['tactical']['points'])
        case.reload(True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--examples',type=Path,help='Existing directory for four new compact saves')
    args = parser.parse_args()
    Regional.setUpClass()
    pairs(Regional())
    seasons(Regional(), args.examples)
    openings()
