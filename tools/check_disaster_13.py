"""Reproduce the paired quake fields and the four 190 CE campaign decisions.

Run with python3 -B tools/check_disaster_13.py > /tmp/disaster-13.jsonl
Each seed-year includes its two unmodified hazard traces. Each decision row
has fresh opening, order and next-turn snapshots, excluding random save IDs.
"""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
import sys
from types import SimpleNamespace

from check_disaster_11 import PAIRS, SCENARIO, YEAR, sample
from check_disaster_12 import CONTROL
from remake import public_granary as pg, quake_losses as q, road_disasters as rd
from remake import seismic_recovery as recovery
from remake.session import CampaignSession

HOME, HOST = 'jiuzhen', 'jiaozhi'
SEED = 28106


def paired_fields(catalog):
    """Use fixed exposures to separate displacement accounting from the economy."""
    game = SimpleNamespace(catalog=catalog)
    cities = [catalog.active_city_ids(YEAR, m) for m in range(1, 13)]
    totals = Counter()
    for seed in range(1, PAIRS+1):
        baseline = list(sample(game, seed, q.VERSION, cities))
        candidate = list(sample(game, seed, recovery.VERSION, cities))
        if baseline != candidate:
            raise ValueError(f'Unmatched hazard trace at seed {seed}')
        totals.update(pairs=1, quiet=int(not baseline), quakes=len(baseline))
        receipts = []
        for slot, event, _, towns, roads, _ in candidate:
            totals.update(roads=len(roads), cities=len(towns))
            month, day = slot//3+1, (slot % 3)*10+1
            losses = [q.estimate(catalog, seed, event, month, day, key, degree, **CONTROL)
                      for key, degree in towns]
            state = SimpleNamespace(turn=slot+1, extension={rd.POOL: {recovery.FIELD: {}}})
            report = dict(towns=towns, losses=losses)
            recovery.record(state, report)
            recovery.validate_event(report)
            for (key, degree), loss in zip(towns, losses):
                site = recovery.sites(state).get(key, {})
                waiting = site.get('waiting', 0)
                points = site.get('damage', 0)
                assert waiting == loss['population_loss'] == site.get('displaced', 0)
                assert points == (loss['damage_added'] if degree >= 7 else 0)
                assert CONTROL['residents'] - loss['population_loss'] + waiting == CONTROL['residents']
                totals.update(people=waiting, affected=int(waiting > 0), buildings=int(points > 0))
            receipts.append([losses, report[recovery.FIELD]])
        yield [seed, baseline, candidate, receipts]
    print(dict(totals), file=sys.stderr)
    assert (totals['pairs'], totals['quiet'], totals['quakes'], totals['cities'], totals['roads']) == (
        4096, 2038, 2830, 303, 336)
    assert totals['people'] > 0 and totals['buildings'] > 0


def snapshot(session):
    game = session.game
    state = game.state
    city = state.cities[HOME]
    residents = state.extension['city_development']['cities']
    sites = recovery.sites(state)
    return dict(turn=state.turn, rng_draws=state.rng.draws, roads=len(rd.active(state)),
                gold=city.gold, grain=city.grain, capacity=pg.capacity(game, state, city),
                damage=state.extension['facilities']['cities'][HOME]['damage'],
                home=residents[HOME]['population'], host=residents[HOST]['population'],
                accounted=sum(v['population'] for v in residents.values())
                          + sum(site['waiting'] for site in sites.values()),
                site=deepcopy(sites.get(HOME)))


def campaign(session, scenario, decision):
    observer = decision == 'observe'
    opening = dict(scenario=scenario, seed=SEED, faction='observer' if observer else 'shi_xie',
                   public_granary_version=1)

    def command(action, **options):
        session.command(action, options, session.revision)

    def checkpoint():
        before = session.export_save()
        session.load_save(session.export_save(compact=True), session.revision)
        assert before == session.export_save()
        return snapshot(session)

    command('new', **opening, disaster_rules_version=q.VERSION)
    baseline = checkpoint()
    command('new', **opening, disaster_rules_version=recovery.VERSION)
    start = checkpoint()
    assert baseline['site'] is None and start['site']['waiting'] == 100
    assert (baseline['capacity'], start['capacity']) == (80000, 75200)
    assert (start['roads'], start['grain'], start['home'], start['host'], start['damage']) == (
        2, 38868, 25600, 42500, 3)
    assert baseline['accounted'] + 100 == start['accounted']
    assert all(baseline[k] == start[k] for k in start if k not in ('site', 'accounted', 'capacity'))

    orders = []
    if decision == 'aid_and_rebuild':
        command('relieve_city', city=HOME, actor=331)
        orders.append(checkpoint())
        assert orders[-1]['grain'] == 38768 and orders[-1]['site']['assisted'] == 100
        assert orders[-1]['home'] == 25700 and orders[-1]['gold'] == start['gold']
    if decision in ('rebuild', 'aid_and_rebuild'):
        command('rebuild_city', city=HOME, actor=339)
        orders.append(checkpoint())
        assert orders[-1]['gold'] == start['gold'] - 120
        assert orders[-1]['grain'] == (38768 if decision == 'aid_and_rebuild' else 38868)
        assert (orders[-1]['damage'], orders[-1]['capacity']) == (0, 80000)
    assert all(d['rng_draws'] == start['rng_draws'] and d['accounted'] == start['accounted']
               for d in orders)
    if observer:
        command('observe_turn')
    else:
        command('end_turn')
        command('ai', turn=1)
        if session.game.state.phase == 'arrivals':
            command('arrivals')
    end = checkpoint()
    assert end['turn'] == 2 and end['roads'] == end['site']['waiting'] == 0
    assert end['home'] + end['host'] == start['home'] + start['host'] + 100
    assert end['site']['moved'] == ({HOST: 100} if not orders else {})
    assert end['site']['returned'] == (100 if decision == 'rebuild' else 0)
    assert end['site']['assisted'] == (100 if decision == 'aid_and_rebuild' else 0)
    return [SEED, decision, baseline, start, orders, end]


def main():
    if not __debug__:
        raise RuntimeError('Enable Python assertions to run this audit')
    checksum = sha256()

    def write(row):
        data = (json.dumps(row, sort_keys=True, separators=(',', ':'))+'\n').encode()
        checksum.update(data)
        sys.stdout.buffer.write(data)

    session = CampaignSession([SCENARIO], record_journal=False)
    scenario = next(iter(session.catalogs))
    for row in paired_fields(session.catalogs[scenario]):
        write(row)
    for decision in ('wait', 'observe', 'rebuild', 'aid_and_rebuild'):
        write(campaign(session, scenario, decision))
    print('4 campaign paths passed', checksum.hexdigest(), file=sys.stderr)


if __name__ == '__main__':
    main()
