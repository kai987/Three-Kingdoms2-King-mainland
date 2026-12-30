"""Pair complete 190 calendars and audit real Disaster 1.5 city transactions.

python3 -B tools/check_disaster_15.py > /tmp/disaster-15.jsonl
Only progress and checksums go to stderr. The first unmatched pair is retained.
"""
from collections import Counter
from hashlib import sha256
import json
import sys
from types import SimpleNamespace

from check_disaster_11 import PAIRS, SCENARIO, YEAR
from remake import civil_staff, march_preview, road_disasters as roads, seismic_belts, seismic_cascades as cascades
from remake.session import CampaignSession


def map_coverage():
    geometry = march_preview._route_geometry()
    checked = Counter()
    for path in sorted(SCENARIO.parent.glob('*.json')):
        data = json.loads(path.read_bytes())
        if not isinstance(data,dict) or data.get('schema') != 'tk2-campaign-v1':
            continue
        ports, dams = cascades.geography(data)
        assert ports.keys() | dams.keys() <= data['city_coordinates'].keys(), path
        water = dict(sea={r for routes in ports.values() for r in routes},
                     river={r for _,routes in dams.values() for r in routes})
        for mode, routes in water.items():
            for route in routes:
                assert any(p['mode']==mode and p['d'] for p in geometry[route]['parts']), (path,route)
        checked[len(ports),len(dams)] += 1
    assert checked, 'no campaign maps'
    print('scenarios by ports and outlets',dict(checked),file=sys.stderr)


def field(game, cities, seed, version):
    result = []
    for slot in range(36):
        state = SimpleNamespace(seed=seed, turn=slot+1, year=YEAR, month=slot//3+1,
                                day=slot%3*10+1, cities=cities[slot//3])
        closures, reports = roads._impacts(game, state, version)
        if reports or closures:
            result.append([slot, reports, [[r['id'], r['piece'], r['route'], r['intensity'],
                                            r['end']-r['start']] for r in closures]])
    return result


def calendar_pairs(game, write):
    cities = [game.catalog.active_city_ids(YEAR, month) for month in range(1, 13)]
    counts = Counter()
    for seed in range(1, PAIRS+1):
        control = field(game,cities,seed,seismic_belts.AFTERSHOCK_VERSION)
        candidate = field(game,cities,seed,cascades.VERSION)
        write([seed,control,candidate])
        assert control == candidate, f'unpaired field at seed {seed}'
        counts['pairs'] += 1
        for _, reports, closures in candidate:
            counts['roads'] += len(closures)
            for d in reports:
                counts['after' if 'aftershock' in d else 'main'] += 1
                counts['towns'] += len(d['towns'])
    assert counts == dict(pairs=4096, main=2830, after=988, towns=357, roads=415), counts
    print('paired', dict(counts), file=sys.stderr)


def trace(session, seed, seat, stop, *, play=False, repair=False):
    def command(kind, **options):
        session.command(kind,options,session.revision)

    def snapshot():
        game, t = session.game, session.game.state
        saved = session.export_save()
        roads.settle(game,t)
        assert saved == session.export_save(), 'second settlement changed save'
        session.load_save(session.export_save(compact=True),session.revision)
        assert saved == session.export_save(), 'save did not round trip'
        pool = t.extension[roads.POOL]
        rows = [e for e in t.extension['events']['items'] if e['turn']==t.turn and
                e['kind'] in ('earthquake','quake_damage')]
        cities = [e['city_ids'][0] for e in rows if e['kind']=='quake_damage']
        assert len(cities) == len(set(cities))
        for site in pool['recovery'].values():
            assert site['displaced'] == site['waiting']+site['assisted']+site['returned']+sum(site['moved'].values())
        for e in rows:
            if e['kind'] != 'quake_damage':
                continue
            d = e['details']
            b, l = d['before'], d['loss']
            assert b['population'] >= l['dead']+l['displaced'] and l['dead']%100 == l['displaced']%100 == 0
            assert b['wall']+l['wall']<=100 and b['damage']+l['damage']<=50
            assert all(0<=l[k]<=b[k] for k in ('land','industry','governance','grain','gold','reserves'))
            assert d['staff']['troops'] <= sum(pair[0] for pair in d['roster'])
        return dict(turn=t.turn, reports=rows, after=pool['aftermath'], housing=pool['recovery'],
                    blocked=sorted(roads.blocked(t)), soldiers=dict(t.soldiers), rng=t.rng.draws)

    command('new',scenario=next(iter(session.catalogs)),faction=seat,seed=seed,
            public_granary_version=1,disaster_rules_version=cascades.VERSION)
    opening = snapshot()
    if repair:
        command('rebuild_city',city='wuwei',actor=768)
    turns = [snapshot() if repair else opening]
    for turn in range(1,stop):
        if not play:
            # Isolate weather, the ten-day clock, urban accounts and route
            # recovery. Do not ascribe these observations to AI decisions.
            game = session.game
            t = game.state
            game._complete_turn(t)
            game._spawn_eligible(t)
            game._reconcile_factions(t)
            civil_staff.synchronize(game,t,monthly=t.day==1)
            game.validate(t)
        elif seat == 'observer':
            command('observe_turn')
        else:
            command('end_turn')
            command('ai',turn=turn)
            if session.game.state.phase=='arrivals':
                command('arrivals')
        assert session.game.state.turn == turn+1
        turns.append(snapshot())
    return dict(seed=seed,seat=seat,play=play,repair=repair,opening=opening,turns=turns)


def main():
    if not __debug__:
        raise RuntimeError('Assertions must be enabled')
    checksum = sha256()

    def write(data):
        raw = (json.dumps(data,sort_keys=True,separators=(',',':'))+'\n').encode()
        sys.stdout.buffer.write(raw)
        checksum.update(raw)

    map_coverage()
    session = CampaignSession([SCENARIO],record_journal=False)
    calendar_pairs(session.game,write)
    seen = Counter()
    for seed, end in [(94730,4),(1086,8),(24670,3),(25430,2),(116863,19),(29965,19),
                      (11478,27),(724,15)]:
        row = trace(session,seed,'liu_yan',end)
        write(row)
        for turn in row['turns']:
            for e in turn['reports']:
                if e['kind']=='quake_damage':
                    seen.update(e['details']['causes'])
    print('city receipts',dict(seen),file=sys.stderr)
    assert set(seen) == cascades.CAUSES, cascades.CAUSES-set(seen)
    runs = []
    for seat,repair in [('ma_teng',False),('ma_teng',True),('observer',False)]:
        row = trace(session,63996,seat,4,play=True,repair=repair)
        write(row)
        runs.append(row)
        walls = [t['after']['wuwei']['wall'] for t in row['turns']]
        print(seat,repair,'wall damage',walls,file=sys.stderr)
        assert walls == ([0,0,0,5] if repair else [5,5,5,10])
    for a,b in zip(runs[0]['turns'],runs[2]['turns']):
        assert a['after']==b['after'] and a['blocked']==b['blocked']
    print(checksum.hexdigest(),file=sys.stderr)


if __name__=='__main__':
    main()
