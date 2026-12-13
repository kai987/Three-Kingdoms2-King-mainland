"""Exclusive of the generator consumer, inclusive of route and channel services."""
import json
from time import perf_counter
from remake.transport_candidates import Pass

rows = []
_original_routes = Pass._city_routes


def measured(op, demands, plan, *, sources=None):
    count = 0
    elapsed = 0
    start = perf_counter()
    for row in _original_routes(op, demands, plan, sources=sources):
        elapsed += perf_counter() - start
        count += 1
        yield row
        start = perf_counter()
    elapsed += perf_counter() - start
    rows.append([len(sources) if sources is not None else len(plan.budgets), len(demands), count, elapsed*1000])


Pass._city_routes = measured


def start_probe():
    rows.clear()


def stop_probe():
    return json.dumps(rows)
