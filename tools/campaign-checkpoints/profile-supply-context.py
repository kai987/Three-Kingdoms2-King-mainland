"""Profile one real observer order on the revision selected by PYTHONPATH."""

import argparse
import json
from collections import Counter
from contextlib import ExitStack
from functools import wraps
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns
from unittest.mock import patch

from remake import (
    faction_economy,
    grain_dispatch,
    granary_planning,
    logistics,
    military_budget,
    regional_procurement,
    transport_candidates,
    transport_coordination,
    travel,
    winter_forecast,
)
from remake.session import CampaignSession


def profile(path):
    raw = path.read_bytes()
    save = json.loads(raw)
    catalog = Path("game/data/campaigns") / (save["scenario"].removeprefix("mainland") + ".json")
    game = CampaignSession([catalog], record_journal=False)
    game.load_save(save, 0)
    calls, inclusive, exclusive = Counter(), Counter(), Counter()
    returned_books, route_hits = {}, 0
    visited_paths, cross_phase_paths = {}, set()
    active_phase = None
    arrival_batches = []
    stack = []

    def measure(obj, method):
        name = obj.__name__ + "." + method
        original = getattr(obj, method)

        @wraps(original)
        def wrapped(*args, **kwargs):
            nonlocal route_hits, active_phase
            previous_phase = active_phase
            if method == "_run_recovery":
                active_phase = args[2:4]
            if method == "_arrivals":
                state = args[1]
                marches = state.extension["travel"]["marches"]
                arrival_batches.append(
                    dict(
                        marches=len(marches),
                        convoys=len(state.extension["logistics"]["convoys"]),
                        due_at_entry=sum(
                            r["supply"]["route_days"] >= r["quote"]["days"]
                            and r["checked_turn"] != state.turn
                            for r in marches
                        ),
                    )
                )
            if method == "_safe_options" and active_phase and (quotes := kwargs.get("quotes")):
                source, target = args[2].id, args[3].id
                for mode in ("land", "fastest", "river", "sea"):
                    quote = quotes.get(f"{source}:{target}:{mode}")
                    if quote is None:
                        continue
                    key = active_phase[0], source, target, mode, id(quote)
                    first = visited_paths.setdefault(key, (active_phase[1], quote))
                    if first[0] != active_phase[1]:
                        cross_phase_paths.add(key)
            calls[name] += 1
            stack.append(0)
            start = perf_counter_ns()
            try:
                result = original(*args, **kwargs)
                if method == "route_book" and result is not None:
                    owner = args[2]
                    if returned_books.get(owner) is result:
                        route_hits += 1
                    returned_books[owner] = result
                return result
            finally:
                elapsed = perf_counter_ns() - start
                inclusive[name] += elapsed
                exclusive[name] += elapsed - stack.pop()
                if stack:
                    stack[-1] += elapsed
                active_phase = previous_phase

        return patch.object(obj, method, wrapped)

    targets = [
        (regional_procurement.Planner, name)
        for name in ("__init__", "_source_offer", "_sources", "_route_book", "prepare_page", "options")
    ]
    targets += [
        (grain_dispatch, "_donors"),
        (grain_dispatch, "_options"),
        (logistics, "_safe_options"),
        (granary_planning.Network, "_donor"),
        (granary_planning.Network, "collect"),
        (transport_candidates.Pass, "_search_routes"),
        (transport_candidates.Pass, "trip"),
        (transport_coordination, "_run_recovery"),
        (transport_coordination, "_commit"),
        (travel.TravelCampaign, "_arrivals"),
        (travel.TravelCampaign, "_resolve_ai_battle"),
        (faction_economy, "plan"),
        (faction_economy, "capacity"),
        (military_budget, "budgets"),
        (winter_forecast, "_project"),
    ]
    if hasattr(transport_candidates, "supply_sources"):
        targets.extend(
            [
                (transport_candidates.supply_sources.SupplySources, "__init__"),
                (transport_candidates.supply_sources, "route_book"),
            ]
        )
    with ExitStack() as patches:
        for obj, method in targets:
            if hasattr(obj, method):
                patches.enter_context(measure(obj, method))
        game.command("observe_turn", {}, game.revision)
    return dict(
        input_sha256=sha256(raw).hexdigest(),
        save_checksum=game.game.export_save()["checksum"],
        calls=dict(calls),
        inclusive_ms={k: v / 1e6 for k, v in inclusive.items()},
        exclusive_ms={k: v / 1e6 for k, v in exclusive.items()},
        repeated_route_books=route_hits,
        directed_modes_read_in_both_phases=len(cross_phase_paths),
        arrival_batches=arrival_batches,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("save", type=Path)
    print(json.dumps(profile(parser.parse_args().save), sort_keys=True))
