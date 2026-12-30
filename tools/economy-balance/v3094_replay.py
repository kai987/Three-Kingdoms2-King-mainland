"""Matched live simulations; only the diagnostic arms change additional outbound provisions."""

import argparse
import hashlib
from functools import partial
from pathlib import Path
from unittest.mock import patch
from common import ROOT
from remake import logistics, transport_infrastructure
from v3081_observe import engine
from v3086_results import read
from v308_pairs import write
from v3093_replay import run
from v3093_watch import Watch
from v3094_budget import price

SPEC = read(ROOT / "docs/two-meal-reserve-v3094/protocol.json")


class Observer(Watch):
    def __init__(self, game, mode, case):
        super().__init__(
            game,
            "normal" if mode == "normal" else "protected-early",
            case,
            price=partial(price, two=mode == "two"),
        )

    def install(self, stack):
        super().install(stack)
        unload = logistics._unload

        def unload_city(game, state, row, target):
            previous = row["delivered"]["grain"]
            value = unload(game, state, row, target)
            self.events.append(
                dict(
                    event="city_delivery",
                    channel="convoy",
                    id=row["id"],
                    owner=row["owner"],
                    city=target.id,
                    tick=(state.turn - 1) * 10,
                    net=row["delivered"]["grain"] - previous,
                )
            )
            return value

        def wharf(kind, row):
            if kind == "delivery":
                self.events.append(
                    dict(
                        event="city_delivery",
                        channel="wharf",
                        id=row["chain"],
                        owner=row["owner"],
                        city=row["city"],
                        tick=row["tick"],
                        net=row["grain"],
                    )
                )

        stack.enter_context(patch.object(logistics, "_unload", unload_city))
        stack.enter_context(transport_infrastructure.observing(wharf))


def simulate(root, group, name, mode):
    if group == "fixed":
        case = next(r for r in SPEC["fixed"] if r["name"] == name)
        path = root / "checkpoints" / name
        source = path / "checkpoint.json.gz"
        prefix = read(path / "prefix.json")
        assert (
            hashlib.sha256(source.read_bytes()).hexdigest()
            == prefix["checkpoint_sha256"]
        )
        game = engine(case["scenario"])
        reference = prefix["replay"]
        end = case["end"]
    else:
        case = None
        seed = SPEC["seeds"][int(name)]
        name = f"{seed['scenario']}-{seed['seed']}"
        source = root / "final" / group / name / "opening.json.gz"
        source.parent.mkdir(parents=True, exist_ok=True)
        game = engine(seed["scenario"])
        if mode == "prepare":
            options = read(ROOT / "docs/personnel-competition-v3075/opening.json")
            game.command("new", dict(options, seed=seed["seed"]), 0)
            write(source, game.export_save(compact=True))
            return
        reference = ()
        end = seed["turns"]
    game.load_save(read(source), 0)
    run(
        root / "final" / group / name / mode,
        game,
        end,
        mode,
        case,
        reference,
        observer=Observer(game, mode, case),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("group", choices=("fixed", "holdouts"))
    p.add_argument("name")
    p.add_argument("mode", choices=["prepare", "plain", *SPEC["modes"]])
    a = p.parse_args()
    simulate(a.root, a.group, a.name, a.mode)
