"""Disaster 1.4. Compare the 190 CE fields, then play three actual campaigns.

python3 -B tools/check_disaster_14.py > /tmp/disaster-14.jsonl
All event magnitudes in the trace are tenths. Year-end sequence tails are
recorded separately and excluded from the 36-turn city/road comparison.
"""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import cos, hypot, radians
import sys
from types import SimpleNamespace

from check_disaster_11 import PAIRS, SCENARIO, YEAR, sample
from remake import public_granary as pg, road_disasters as rd, seismic_belts as belts
from remake import seismic_recovery as recovery
from remake.session import CampaignSession

V = belts.AFTERSHOCK_VERSION
HOME = 'wuwei'


def fields(catalog):
    game = SimpleNamespace(catalog=catalog)
    cities = [catalog.active_city_ids(YEAR, month) for month in range(1, 13)]
    counts, bins = Counter(), Counter()
    for seed in range(1, PAIRS+1):
        baseline = list(sample(game, seed, recovery.VERSION, cities))
        parents = {row[1]: row for row in baseline}
        for row in baseline:
            if row[2] >= 60:
                counts['large' if row[2] >= 70 else 'moderate'] += 1
        main, children, tails = [], [], []
        seen = set()

        def check(slot, d):
            link = d['aftershock']
            parent = parents[link['event']]
            assert 1 <= slot-parent[0] == link['delay'] <= 9
            assert 55 <= d['magnitude'] < link['magnitude'] == parent[2] and parent[2] >= 60
            assert d['event'] == f"{parent[1]}-after-{link['delay']}" and d['event'] not in seen
            seen.add(d['event'])
            o, start = d['origin'], parent[5]
            assert o['strike'] == start['strike']
            dx = (o['lon']-start['lon'])*1.11195*cos(radians(start['lat']/100))
            dy = (o['lat']-start['lat'])*1.11195
            assert hypot(dx, dy) <= 1.04 * 10**(1+(parent[2]-60)/20) + 1
            counts['large_children' if parent[2] >= 70 else 'moderate_children'] += 1
            bins[link['delay']] += 1

        for slot in range(36):
            state = SimpleNamespace(seed=seed, turn=slot+1, year=YEAR, month=1+slot//3,
                                    day=1+10*(slot % 3), cities=cities[slot//3])
            closures, reports = rd._impacts(game, state, V)
            roads = defaultdict(list)
            for r in closures:
                roads[r['id']].append([r['piece'], r['intensity'], r['end']-r['start']])
            for d in reports:
                hits = roads.pop(d['event'], [])
                assert d['roads'] == len(hits) == len({h[0] for h in hits})
                row = [slot, d['event'], d['magnitude'], d['towns'], hits, d['origin']]
                if 'aftershock' in d:
                    check(slot, d)
                    children.append(row+[d['aftershock']])
                    counts.update(after=1, affected=len(d['towns']), blocked=len(hits))
                else:
                    main.append(row)
                    counts.update(mains=1, cities=len(d['towns']), roads=len(hits))
            assert not roads
        if baseline != main:
            raise ValueError(f'Unmatched seed {seed}: {baseline!r} vs {main!r}')
        if any(row[0] >= 27 and row[2] >= 60 for row in main):
            for offset in range(9):
                for q in belts.shocks_at(seed, YEAR+1, offset, 37+offset, V):
                    if q.parent and q.parent.event in parents:
                        d = q.receipt(YEAR+1)
                        check(36+offset, d)
                        tails.append([36+offset, d])
        counts.update(pairs=1, tails=len(tails), quiet=int(not main))
        yield [seed, baseline, main, children, tails]

    print(dict(counts), 'by delay', [bins[i] for i in range(1, 10)], file=sys.stderr)
    assert (counts['pairs'], counts['quiet'], counts['mains'], counts['cities'], counts['roads']) == (
        4096, 2038, 2830, 303, 336)
    assert sum(bins[i] for i in (1, 2, 3)) > sum(bins[i] for i in (7, 8, 9))
    assert counts['large_children']*counts['moderate'] > counts['moderate_children']*counts['large']
    assert sum(bins.values()) == counts['after']+counts['tails']


def campaign(session, seat, repair):
    def command(kind, **options):
        session.command(kind, options, session.revision)

    def snapshot():
        saved = session.export_save()
        session.load_save(session.export_save(compact=True), session.revision)
        assert saved == session.export_save()
        game = session.game
        state = game.state
        city = state.cities[HOME]
        site = recovery.sites(state)[HOME]
        assert site['displaced'] == site['waiting']+site['returned']+site['assisted']+sum(site['moved'].values())
        return dict(turn=state.turn, phase=state.phase, rng=state.rng.draws, site=site,
                    capacity=pg.capacity(game, state, city), grain=city.grain, gold=city.gold,
                    residents=state.extension['city_development']['cities'][HOME]['population'],
                    closures=rd.active(state),
                    reports=[row['details'] for row in state.extension['events']['items']
                             if row['turn'] == state.turn and row['kind'] == 'earthquake'])

    command('new', scenario=next(iter(session.catalogs)), seed=63996, faction=seat,
            public_granary_version=1, disaster_rules_version=V)
    opening = snapshot()
    assert opening['site']['damage'] == 3 and opening['capacity'] == 112800
    if repair:
        command('rebuild_city', city=HOME, actor=768)
    turns = [snapshot()]
    assert opening['gold'] - turns[0]['gold'] == (120 if repair else 0)
    assert opening['rng'] == turns[0]['rng']
    for turn in range(1, 4):
        if seat == 'observer':
            command('observe_turn')
        else:
            command('end_turn')
            command('ai', turn=turn)
            if session.game.state.phase == 'arrivals':
                command('arrivals')
        turns.append(snapshot())
        assert turns[-1]['turn'] == turn+1
    roads = [{r['piece'] for r in t['closures']} for t in turns]
    assert roads[0] == roads[3] and roads[1] == roads[2]
    assert len(roads[0]) == 3 and len(roads[1]) == 1 and len(roads[3]-roads[2]) == 2
    end = turns[-1]
    latest, = end['reports']
    loss, = latest['losses']
    assert (latest['magnitude'], latest['aftershock']['delay']) == (60, 3)
    assert loss['extra_damage'] == (0 if repair else 1)
    assert end['site']['damage'] == (3 if repair else 7)
    assert end['site']['turn'] == 4 and end['capacity'] == (112800 if repair else 103200)
    print(seat, repair, end['site'], end['capacity'], file=sys.stderr)
    return [63996, seat, repair, opening, turns]


def main():
    if not __debug__:
        raise RuntimeError('Enable assertions to run this audit')
    session = CampaignSession([SCENARIO], record_journal=False)
    checksum = sha256()

    def write(row):
        data = (json.dumps(row, sort_keys=True, separators=(',', ':'))+'\n').encode()
        checksum.update(data)
        sys.stdout.buffer.write(data)

    for row in fields(session.game.catalog):
        write(row)
    for seat, repair in [('ma_teng', False), ('ma_teng', True), ('observer', False)]:
        write(campaign(session, seat, repair))
    print(checksum.hexdigest(), file=sys.stderr)


if __name__ == '__main__':
    main()
