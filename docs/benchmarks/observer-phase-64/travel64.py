"""Independent untimed checks of all four route and movement decision streams."""
from collections import Counter, defaultdict
from contextlib import ExitStack
import cProfile
from hashlib import sha256
import json
from pathlib import Path
import pstats
import sys
from unittest.mock import patch

from remake import army_ration_budget as budget, logistics, route_network, winter_travel as travel

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'observer-enumeration'))
from enumeration import Campaign, observe


def signature(route):
    return tuple((leg['id'], leg['from'], leg['to'], leg['days']) for leg in route['routes'])


def observe_work(base):
    samples = []
    counts = Counter()
    streams = defaultdict(sha256)
    command, day, segment = Campaign.command, travel.day, budget.segment
    validate, variants = logistics.validate, route_network.variants
    departure, cargo = route_network.valid_departure, logistics._validate_cargo
    scanning = False

    def record(event, *values):
        counts[event] += 1
        streams[event].update((repr(values) + '\n').encode())

    def daily(state, parts, position, **kw):
        result = day(state, parts, position, **kw)
        record('movement', parts, position, sorted(kw.items()), result)
        return result

    def price(game, state, quote, owner, **kw):
        result = segment(game, state, quote, owner, **kw)
        record('segments', owner, signature(quote), sorted(kw.items()), result)
        return result

    def dated(route, catalog, year, month):
        result = departure(route, catalog, year, month)
        record('departures', route['id'], year, month, result)
        return result

    def roads(routes):
        if not scanning:
            yield from variants(routes)
            return
        counts['indexes'] += 1
        for item in variants(routes):
            counts['route_entries'] += 1
            yield item

    def validate_convoys(game, state):
        nonlocal scanning
        scanning = True
        try:
            result = validate(game, state)
        finally:
            scanning = False
        counts['validations'] += 1
        for row in state.extension['logistics']['convoys']:
            for journey in row['journeys']:
                record('journeys', row['id'], journey['departure_year'], journey['departure_month'],
                       signature(journey['quote']), journey['supply']['remaining'])
        return result

    def validate_cargo(row, state, game):
        result = cargo(row, state, game)
        ledger = row['cargo_ledger']
        counts['cargo_entries'] += len(ledger)
        record('cargo_chains', row['id'], json.dumps(ledger, sort_keys=True), sorted(row['cargo'].items()))
        return result

    def replay(game, operation, *args, **kw):
        if operation != 'observe_turn':
            return command(game, operation, *args, **kw)
        counts.clear()
        streams.clear()
        with cProfile.Profile() as profile:
            result = command(game, operation, *args, **kw)
        for (file, _, name), (_, calls, _, _, parents) in pstats.Stats(profile).stats.items():
            module = Path(file).stem
            if module == 'fractions' and name == '__new__':
                counts['fraction_constructors'] += calls
                counts['travel_fractions'] += sum(row[1] for (src, _, _), row in parents.items()
                                                  if Path(src).stem == 'winter_travel')
            if (module, name) == ('army_ration_budget', '_quote_segment'):
                counts['segment_prices'] += calls
            if (module, name) == ('winter_weather', '_movement'):
                counts['weather_scans'] += calls
            if (module, name) == ('campaign', 'active_city_ids'):
                counts['calendar_scans'] += calls
            if (module, name) == ('copy', 'deepcopy'):
                counts['cargo_copies'] += sum(row[1] for (src, _, caller), row in parents.items()
                                             if Path(src).stem == 'logistics' and caller == '_validate_cargo')
        samples.append(dict(counts=dict(counts), receipts={k: v.hexdigest() for k, v in streams.items()}))
        return result

    with ExitStack() as tracing:
        for module, name, wrapper in ((Campaign, 'command', replay), (travel, 'day', daily),
                                      (budget, 'segment', price), (logistics, 'validate', validate_convoys),
                                      (route_network, 'variants', roads), (route_network, 'valid_departure', dated),
                                      (logistics, '_validate_cargo', validate_cargo)):
            tracing.enter_context(patch.object(module, name, wrapper))
        rows = observe(base)
    return [dict(turn=row['turn'], save=row['save'], rng=row['rng'], **sample)
            for row, sample in zip(rows, samples, strict=True)]


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    print(json.dumps(observe_work(Path(sys.argv[1])), indent=2))
