"""Validate the outcome and reconstruct the table from the per-turn ledgers."""
import json
import os
from pathlib import Path

ROOT = Path(os.getenv('GRANARY_OUTPUT', 'docs/verification/granary-resilience'))


def report(name, length, cases):
    actual = json.loads((ROOT/name).read_text())
    by_key = {(row['case'],row['seed'],row['version']): row for row in actual}
    assert len(by_key) == len(actual)
    assert by_key.keys() == {(case,seed,v) for case,seed in cases for v in (1,2)}
    for (case,seed,v), row in sorted(by_key.items()):
        slots = row['turns']
        assert row['stop'] == 'complete' and len(row['save']) == 64
        assert [t['turn'] for t in slots] == list(range(2,2+length))
        if v == 1:
            assert all(t['works']==t['damaged']==t['loss']==0 for t in slots)
        print(case,seed,v,length,*(sum(t[k] for t in slots) for k in ('meals','shortage','missing','works','loss')),
              slots[-1]['damaged'],slots[-1]['stock'],sep=',')
    return by_key


print('case,seed,version,turns,meals,short_cities,missing,service_actions,warehouse_debit,damaged_end,stock_end')
short = report('observed.json',12,[(c,k) for c in ('184-02','234-02') for k in (18402,20810)])
year = report('cycle.json',36,[('234-02',18402)])
for key, row in year.items():
    assert row['turns'][:12] == short[key]['turns']
    assert not any(t['missing'] for t in row['turns'])
for row in short.values():
    assert not any(t['missing'] for t in row['turns'])
trial = year['234-02', 18402, 2]
condition = json.loads((ROOT/'condition.json').read_text())
assert condition['save'] == trial['save']
assert len(condition['damage']) == trial['turns'][-1]['damaged'] < 132
