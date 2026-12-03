"""Follow the donor's real warehouse writes and population actions across its two bills."""

import argparse
from contextlib import ExitStack
from pathlib import Path
import sys
from unittest.mock import patch
from common import to_json
from remake.campaign import City, digest
from v3086_results import read
from v3081_observe import engine
from v3094_replay import SPEC, Observer


def audit(root, output):
    records = []
    case = next(c for c in SPEC["fixed"] if c["name"] == "shi-346")
    for mode in SPEC["modes"]:
        game = engine(case["scenario"])
        monitor = Observer(game, mode, case)
        game.load_save(read(root / "checkpoints/shi-346/checkpoint.json.gz"), 0)
        expected = {
            r["turn"]: r["world"]
            for r in read(root / "final/fixed/shi-346" / mode / "run.json")["worlds"]
        }
        observe = game._observe_turn
        emit = game._emit_event
        set_value = City.__setattr__
        active = None
        journal = []

        def track(state, payload):
            nonlocal active
            active = state
            try:
                return observe(state, payload)
            finally:
                active = None

        def warehouse(city, key, value):
            if (
                active is not None
                and key == "grain"
                and city is active.cities["cangwu"]
                and city.grain != value
            ):
                frame = sys._getframe(1)
                journal.append(
                    dict(
                        turn=active.turn,
                        event="warehouse",
                        service=frame.f_globals["__name__"]
                        + "."
                        + frame.f_code.co_name,
                        before=city.grain,
                        after=value,
                    )
                )
            return set_value(city, key, value)

        def event(state, kind, *args, **kw):
            if (
                state is active
                and "cangwu" in kw.get("city_ids", ())
                and kind in ("city_developed", "grain_traded")
            ):
                journal.append(
                    dict(
                        turn=state.turn,
                        event=kind,
                        details=kw.get("details", {}).copy(),
                    )
                )
            return emit(state, kind, *args, **kw)

        with ExitStack() as hooks:
            monitor.install(hooks)
            hooks.enter_context(patch.object(game, "_observe_turn", track))
            hooks.enter_context(patch.object(game, "_emit_event", event))
            hooks.enter_context(patch.object(City, "__setattr__", warehouse))
            initial = game.state.cities["cangwu"].grain
            for _ in range(2):
                game.command("observe_turn", {}, game.revision)
                assert digest(game.to_dict()) == expected[game.state.turn]
        stock = initial
        for row in journal:
            if row["event"] == "warehouse":
                assert row["before"] == stock
                stock = row["after"]
        assert stock == game.state.cities["cangwu"].grain
        records.append(dict(mode=mode, opening=initial, closing=stock, entries=journal))
    to_json(output, records)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    audit(a.root, a.out)
