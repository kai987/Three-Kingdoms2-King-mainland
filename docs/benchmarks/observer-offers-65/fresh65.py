"""Check all ranked paths, charging inputs and native forest results without timing."""
from collections import Counter, defaultdict
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

from remake import logistics, supply_batch, winter_transport, winter_travel
from remake.travel import TravelCampaign

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'observer-enumeration'))
from enumeration import Campaign, observe


def check(base):
    batch = supply_batch.RouteBatch
    choices = batch.choices
    provisions = getattr(batch, 'provisions', None)
    forest, make = TravelCampaign._native_supply_quotes, TravelCampaign._quote
    command = Campaign.command
    counts, digests, results = Counter(), defaultdict(sha256), []
    inside = False

    def record(kind, row):
        counts[kind] += 1
        digests[kind].update((json.dumps(row, sort_keys=True, separators=(',', ':'))+'\n').encode())

    def rank(obj, source, target, policy, quotes):
        actual = choices(obj, source, target, policy, quotes)
        # Repeat against the same current mode entries without the weather
        # window's ranking or forecast memo. No alternate state is committed.
        token = winter_travel._quote_window.set(None)
        try:
            expected = logistics._safe_options(obj.game, obj.state, source, target, policy, quotes=quotes)
        finally:
            winter_travel._quote_window.reset(token)
        assert actual == expected
        record('rankings', (source.id, target.id, policy['allow_sea'], policy['allow_special'],
                            [(mode, supply_batch.direction(route)) for mode, route in actual]))
        return actual

    def price(obj, ids, outward, returning, *, reserves=0):
        actual = provisions(obj, ids, outward, returning, reserves=reserves)
        assert actual == winter_transport.seasonal_meals(obj.state, ids, outward, returning, reserves=reserves)
        record('meals', (ids, reserves, outward['total_ration_weight'], returning['total_ration_weight'], actual))
        return actual

    def quote(path, legs):
        if inside:
            counts['summaries'] += 1
        return make(path, legs)

    def paths(game, *args, **kwargs):
        nonlocal inside
        inside = True
        try:
            answers = forest(game, *args, **kwargs)
        finally:
            inside = False
        for (source, mode), cities in sorted(answers.items()):
            for dest, row in sorted(cities.items()):
                record('paths', (source, mode, dest, row))
        return answers

    def step(game, operation, *args, **kwargs):
        if operation == 'observe_turn':
            counts.clear()
            digests.clear()
        value = command(game, operation, *args, **kwargs)
        if operation == 'observe_turn':
            results.append(dict(counts=dict(counts), receipts={k:v.hexdigest() for k,v in digests.items()}))
        return value

    with ExitStack() as trace:
        trace.enter_context(patch.object(Campaign, 'command', step))
        trace.enter_context(patch.object(batch, 'choices', rank))
        if provisions:
            trace.enter_context(patch.object(batch, 'provisions', price))
        trace.enter_context(patch.object(TravelCampaign, '_quote', staticmethod(quote)))
        trace.enter_context(patch.object(TravelCampaign, '_native_supply_quotes', paths))
        rows = observe(base)
    return [dict(turn=row['turn'], save=row['save'], rng=row['rng'], **result)
            for row, result in zip(rows, results, strict=True)]


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    print(json.dumps(check(Path(sys.argv[1])), indent=2))
