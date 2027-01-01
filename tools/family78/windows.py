"""Recompute game-only per-pregnancy rates using a fixed set of 250,000 seeds."""
import csv
import sys
from types import SimpleNamespace

from remake import households as h

weights = (3143, 2843, 2025, 1074, 337, 142, 117, 93, 92, 46, 45, 45)
assert sum(weights) == 10002
count = 250_000
start = 208 * 12 + 9
row = dict(parents=[1, 2], due=list(divmod(start * 3 + 28, 3)))
mother = {}
state = SimpleNamespace(extension={h.FIELD: {'children': {}, 'matches': {2: mother}}})
out = csv.writer(sys.stdout, lineterminator='\n')
out.writerow(('age', 'days', 'trials', 'weight', 'losses', 'expected_pct', 'actual_pct', 'abs_delta_pp'))


def report(days, weight, events):
    expected = rate / 100 * weight / sum(weights)
    observed = 100 * events / count
    delta = abs(expected - observed)
    out.writerow([age, days, count, weight, events, f'{expected:.6f}', f'{observed:.6f}', f'{delta:.6f}'])
    assert delta < 0.6


for age, rate in zip((13, 16, 20, 25, 30, 35, 40, 45), (1580, 1100, 1100, 985, 1300, 2085, 3320, 5525)):
    mother['birth'] = start - 12 * age
    buckets = [0] * 12
    for state.seed in range(1, count + 1):
        if h._miscarried(None, state, row):
            turn = h._loss_turn(state.seed, *row['parents'], start * 3)
            assert 3 <= turn <= 14
            buckets[turn - 3] += 1
    for end, (weight, events) in enumerate(zip(weights, buckets), 3):
        report(f'{10*end-10}-{10*end}', weight, events)
    report('all', sum(weights), sum(buckets))
