"""Explain repeated fresh prices across scheduler instances on one actual turn.

These observed input comparisons are necessary checks only. They do not certify
everything that a compound offer reads, and cannot authorize a cached order.
"""
import argparse
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch
import json

from compare_supply_offers import replay
from remake import command_books, transport_candidates, transport_coordination


def endpoint(state, key):
    city = state.cities[key]
    return city.owner, city.grain, city.gold, city.reserves, tuple(
        (i, state.officers[i].troops, state.officers[i].health, state.officers[i].alive,
         state.extension["officer_actions"].get(str(i))) for i in city.roster.officer_ids)


def explain(path):
    contexts = []
    seen = {}
    counts = Counter()
    priced = transport_candidates.Pass._city_routes
    run = transport_coordination._run_recovery

    def phase(game, state, owner, name):
        contexts.append(name)
        try:
            return run(game, state, owner, name)
        finally:
            contexts.pop()

    def prices(scheduler, *args, **kwargs):
        for row in priced(scheduler, *args, **kwargs):
            state = scheduler.state
            name = contexts[-1] if contexts else "other"
            key = json.dumps(asdict(row), sort_keys=True, separators=(",", ":"))
            snapshot = (endpoint(state, row.source), endpoint(state, row.target),
                        command_books.remaining(state, scheduler.owner))
            if key in seen:
                previous, old, instance = seen[key]
                differences = tuple(field for field, a, b in zip(("source", "target", "books"),
                                                                  old, snapshot, strict=True) if a != b)
                counts[(row.channel, previous, name, instance is scheduler, differences)] += 1
            seen[key] = name, snapshot, scheduler
            yield row

    with patch.object(transport_candidates.Pass, "_city_routes", prices), patch.object(
            transport_coordination, "_run_recovery", phase):
        original = replay(path, 1)
    return dict(input=original["checkpoint"], receipt=original["rows"][0],
                repeat_groups=[dict(channel=c, first=p, second=q, same_pass=s, changed=fields, count=n)
                               for (c, p, q, s, fields), n in sorted(counts.items())])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("save", type=Path)
    print(json.dumps(explain(parser.parse_args().save)))
