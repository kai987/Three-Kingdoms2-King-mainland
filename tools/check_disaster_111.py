"""Disaster 1.11 vs 1.10. Replay the same openings with real command receipts."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from test_remake_disaster_response import books, opening, proposals, submit
from test_remake_historical_disasters import campaign
from remake import regional_hazards, seismic_recovery


def write(record):
    print(json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(',', ':')), flush=True)


def snapshot(case):
    s = case.session
    state = s.game.state
    city = state.cities['wuwei']
    ledger = seismic_recovery.sites(state)['wuwei']
    return dict(turn=state.turn, phase=state.phase, gold=city.gold, grain=city.grain,
                used=books(state)['used'], assisted=ledger['assisted'], waiting=ledger['waiting'],
                repaired=100-state.extension['road_disasters']['aftermath']['wuwei']['wall'],
                damage=ledger['damage'], draws=state.rng.draws, completed=list(state.completed_ai_turns))


def sample(example):
    # No replacement of RNG, handlers, service receipts or observer progression.
    for seat in ('ma_teng', 'liu_yan', 'observer'):
        pair = {}
        for version in (11, 12):
            case = opening(seat, version)
            s = case.session
            before = snapshot(case)
            saved = s.export_save()
            items = proposals(s)
            case.assertEqual(items, proposals(s))
            case.assertEqual(saved, s.export_save())
            case.assertEqual(bool(items), seat == 'ma_teng' and version == 12)
            if items:
                if example:
                    with example.open('x', encoding='utf-8') as stream:
                        json.dump(s.export_save(compact=True), stream, ensure_ascii=False, separators=(',', ':'))
                for kind in ('relieve_city', 'rebuild_city'):
                    option = next(p for p in proposals(s) if p['kind'] == kind)
                    submit(s, option)
                    case.reload(True)
                paid = snapshot(case)
                case.assertEqual((paid['used'], before['grain']-paid['grain'], before['gold']-paid['gold'],
                                  paid['waiting'], paid['repaired']), (2, 100, 120, 0, 100))
                write(dict(example='player', seed=63996, seat=seat, version=version,
                           before=before, offers=items, paid=paid, orders=books(s.game.state)['orders']))
                s.load_save(saved, s.revision)
            if seat == 'observer':
                case.order('observe_turn')
            else:
                case.order('end_turn')
                case.order('ai', turn=1)
            case.reload(True)
            after = snapshot(case)
            case.assertEqual(after['assisted'], 100 if version == 12 and seat != 'ma_teng' else 0)
            case.assertEqual(after['completed'], [1])
            pair[version] = dict(before=before, after=after)
        case.assertEqual(pair[11]['before'], pair[12]['before'])
        write(dict(example='no_player_orders', seed=63996, seat=seat, results=pair))

    for name, seat, key, seed, turn in (('194-06', 'wei', 'jiyin', 151514, 6),
                                        ('217-07', 'wei', 'wei', 1, 13)):
        pair = {}
        for version in (11, 12):
            case = campaign(name, seat, version)
            case.open(seed, version, seat, public_granary_version=1)
            state = case.at(turn)
            s = case.session
            crop = regional_hazards.crop_percent(state, key, (state.year, state.month))
            before = dict(grain=state.cities[key].grain, gold=state.cities[key].gold,
                          crop=crop, draws=state.rng.draws,
                          population=state.extension['city_development']['cities'][key]['population'])
            if key == 'jiyin':
                case.assertEqual(crop, 100)
                case.assertFalse(any(p['city'] == key and p['kind'] == 'trade_grain' for p in proposals(s)))
                # Explicit low-stock boundary, distinct from the natural paired observation.
                state.cities[key].grain = 0
                action = 'trade_grain'
            else:
                action = 'develop_population'
            items = [p for p in proposals(s) if p['city'] == key and p['kind'] == action]
            case.assertEqual(len(items), int(version == 12))
            if items:
                submit(s, items[0])
                case.reload(True)
                case.assertEqual(books(s.game.state, seat)['used'], 1)
            state = s.game.state
            pair[version] = dict(before=before, offers=items, orders=books(state, seat)['orders'],
                                 grain=state.cities[key].grain, gold=state.cities[key].gold,
                                 population=state.extension['city_development']['cities'][key]['population'])
        case.assertEqual(pair[11]['before'], pair[12]['before'])
        write(dict(example=action, scenario=name, seed=seed, seat=seat, city=key, turn=turn,
                   override_grain=0 if key == 'jiyin' else None, results=pair))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--example', type=Path, help='New compact Ma Teng save for interactive verification')
    sample(parser.parse_args().example)
