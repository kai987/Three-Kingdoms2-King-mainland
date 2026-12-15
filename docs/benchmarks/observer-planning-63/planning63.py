"""Count work outside timing. Recheck mutable budget isolation on every AI decision."""
from collections import Counter
from contextlib import ExitStack
import cProfile
import json
from pathlib import Path
import pstats
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'observer-enumeration'))
from enumeration import Campaign, observe
from remake import faction_economy, military_budget

TARGETS = {
    ('domestic', '_owned_ids'): 'roster_scans',
    ('domestic', '_present'): 'official_checks',
    ('domestic', '_working'): 'eligibility_checks',
    ('domestic', '_new_city'): 'city_defaults',
    ('treasures', '_present'): 'governor_checks',
    ('travel', '_march_ids'): 'march_reads',
    ('route_hazards', 'evaluate_leg'): 'base_leg_quotes',
    ('route_hazards', '_json_numbers'): 'normalization_calls',
    ('faction_economy', 'plan'): 'plans',
    ('faction_economy', 'capacity'): 'capacities',
    ('officers', '_generated_sort_key'): 'generated_ref_checks',
    ('military_budget', 'budgets'): 'budgets',
}


def work(path):
    original = Campaign.command
    prices = military_budget.budgets
    planning = faction_economy.plan
    samples = []
    counts = Counter()
    active = []

    def quote(*args, **kw):
        rows = prices(*args, **kw)
        inputs = kw.get('dependencies')
        if inputs is not None:
            memo = kw['memo'] if kw['memo'] is not None else inputs.prices
            assert active
            for key, row in rows.items():
                base = memo[key][1]
                active[-1][key] = base
                counts['priced_rows'] += 1
                counts['borrowed_rows'] += int(row is base)
        return rows

    def plan(*args, **kw):
        bases = {}
        active.append(bases)
        try:
            result = planning(*args, **kw)
        finally:
            active.pop()
        for key, base in bases.items():
            assert result.budgets[key] is not base and 'minimum_reserve' not in base
            counts['private_rows'] += 1
        return result

    def command(game, op, *args, **kw):
        if op != 'observe_turn':
            return original(game, op, *args, **kw)
        counts.clear()
        with cProfile.Profile() as profile:
            result = original(game, op, *args, **kw)
        for (filename, _, name), (_, calls, _, _, callers) in pstats.Stats(profile).stats.items():
            key = TARGETS.get((Path(filename).stem, name))
            if key:
                counts[key] += calls
            if name in ("<method 'copy' of 'dict' objects>", "<method 'get' of 'dict' objects>"):
                method = 'copies' if "'copy'" in name else 'lookups'
                for (file, _, function), record in callers.items():
                    if '/remake/' not in file:
                        continue
                    counts['dict_' + method] += record[1]
                    if (Path(file).stem, function) in (('military_budget', 'budgets'), ('faction_economy', 'plan')):
                        counts['plan_' + method] += record[1]
        assert not active
        samples.append(dict(counts))
        return result

    with ExitStack() as scope:
        scope.enter_context(patch.object(Campaign, 'command', command))
        scope.enter_context(patch.object(military_budget, 'budgets', quote))
        scope.enter_context(patch.object(faction_economy, 'plan', plan))
        records = observe(path)
    return [dict(turn=row['turn'], save=row['save'], rng=row['rng'], counts=sample)
            for row, sample in zip(records, samples, strict=True)]


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    print(json.dumps(work(Path(sys.argv[1])), indent=2))
