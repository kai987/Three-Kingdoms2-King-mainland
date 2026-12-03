"""Launch matched real campaign replays with the historical normal game transaction."""

import argparse
from contextlib import ExitStack
from pathlib import Path
from common import ROOT, to_json
from remake.campaign import digest
from v3081_observe import engine
from v3086_results import read
from v308_pairs import write
from v3093_inputs import SPEC
from v3093_watch import Watch


def run(out, game, end, mode, case=None, reference=(), *, observer=None):
    out.mkdir(parents=True, exist_ok=True)
    old = {r["turn"]: r for r in reference}
    monitor = observer if observer is not None else Watch(game, mode, case)
    worlds = []
    with ExitStack() as stack:
        if mode != "plain":
            monitor.install(stack)
        while game.state.turn <= end and game.state.phase != "finished":
            game.command("observe_turn", {}, game.revision)
            world = game.to_dict()
            step = dict(turn=game.state.turn, world=digest(world), rng=world["rng"])
            if step["turn"] in old and not monitor.book:
                assert step == old[step["turn"]]
            worlds.append(step)
            if case and game.state.turn in (
                59,
                60,
                61,
                64,
                65,
                72,
                92,
                95,
                96,
                112,
                114,
            ):
                write(
                    out / f"turn-{game.state.turn}.json.gz",
                    game.export_save(compact=True),
                )
    write(out / "terminal.json.gz", game.export_save(compact=True))
    write(out / "events.json.gz", monitor.events)
    write(out / "offers.json.gz", monitor.orders)
    to_json(
        out / "run.json",
        dict(mode=mode, case=case, worlds=worlds, battles=game.state.battle_counter),
    )


def fixed(root, out, case, mode):
    p = root / case["name"]
    meta = read(p / "prefix.json")
    import hashlib

    assert (
        hashlib.sha256((p / "checkpoint.json.gz").read_bytes()).hexdigest()
        == meta["checkpoint_sha256"]
    )
    g = engine(case["scenario"])
    g.load_save(read(p / "checkpoint.json.gz"), 0)
    run(out / case["name"] / mode, g, case["end"], mode, case, meta["replay"])


def holdout(out, index, mode):
    info = SPEC["seeds"][index]
    folder = out / (info["scenario"] + "-" + str(info["seed"]))
    folder.mkdir(parents=True, exist_ok=True)
    g = engine(info["scenario"])
    initial = folder / "opening.json.gz"
    if mode == "prepare":
        options = read(ROOT / "docs/personnel-competition-v3075/opening.json")
        g.command("new", dict(options, seed=info["seed"]), 0)
        write(initial, g.export_save(compact=True))
        return
    g.load_save(read(initial), 0)
    run(folder / mode, g, info["turns"], mode)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="kind", required=True)
    a = sub.add_parser("fixed")
    a.add_argument("inputs", type=Path)
    a.add_argument("out", type=Path)
    a.add_argument("case", choices=[c["name"] for c in SPEC["fixed"]])
    a.add_argument("mode", choices=SPEC["modes"])
    h = sub.add_parser("holdout")
    h.add_argument("out", type=Path)
    h.add_argument("index", type=int, choices=[0, 1])
    h.add_argument("mode", choices=["prepare", "plain", *SPEC["modes"]])
    a = p.parse_args()
    if a.kind == "fixed":
        fixed(
            a.inputs,
            a.out,
            next(c for c in SPEC["fixed"] if c["name"] == a.case),
            a.mode,
        )
    else:
        holdout(a.out, a.index, a.mode)
