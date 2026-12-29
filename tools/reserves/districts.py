"""Trace actual clearing groups without a second route search or a second payment."""
from pathlib import Path
import sys

sys.path[:0] = ['tools/tax-long','tools/fiscal']
import report
import run
from remake import fiscal

groups = []
records = []
settle, districts = fiscal.family_pay, fiscal.districts


def observe_groups(game, state, eligible):
    for cities in districts(game, state, eligible):
        if state.cities[cities[0]].owner == 'shu':
            groups.append(cities)
        yield cities


def observe_payment(game, state, accounts, eligible, offers, needs):
    groups.clear()
    settle(game, state, accounts, eligible, offers, needs)
    if state.turn <= 36:
        return
    cities = sorted(k for k in eligible if state.cities[k].owner == 'shu')
    if not cities:
        return
    if needs and offers:
        assert sorted(k for keys in groups for k in keys) == cities
    records.append(dict(turn=state.turn, districts=groups.copy(), cities={
        k:dict(need=needs.get(k,0), offer=offers.get(k,0), **accounts[k]['settlement']) for k in cities}))


if __name__=='__main__':
    seed,key = sys.argv[1].split('/')
    fiscal.districts = observe_groups
    fiscal.family_pay = observe_payment
    run.PLAN['options'].update(seed=int(seed), fiscal_balance=2)
    run.OUT = Path('build/reserves/districts')/seed
    assert not run.run(5, Path('game/data/campaigns')/(key+'.json'))
    actual = report.compare.read(run.OUT/'5'/(key+'.json.gz'),5,key,180)
    original = report.compare.read(Path('build/reserves/raw/final')/seed/'5'/(key+'.json.gz'),5,key,180)
    assert actual == original
    report.write(run.OUT/(key+'.json'),dict(months=records,save=actual['save']))
    print('verified',seed,key,len(records))
