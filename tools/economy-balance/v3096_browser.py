"""Reimport original campaign saves for the two Zangke shortages and Lujiang warehouse."""

import argparse, gzip, json
from pathlib import Path
from common import to_json
from v3081_observe import engine
from v3086_results import read
from v3095_browser import snapshot, verify
from v3096_inputs import SPEC


def make(root, out):
    samples = []
    for case in SPEC["fixed"]:
        name = case["name"]
        d = root / "fixed" / name
        arms = [("normal", case["start"], case["miss"] + 3)]
        if name == "zangke-123":
            arms.append(("last_meal", 124, 130))
        if name == "lujiang-104":
            arms.append(("ordinary", 104, 108))
        for mode, start, end in arms:
            source = (
                d / "opening.json.gz"
                if start == case["start"]
                else d / mode / f"turn-{start}.json.gz"
            )
            game = engine(case["scenario"])
            game.load_save(read(source), 0)
            save = game.export_save(compact=bool(len(samples) % 2))
            key = name + "-" + mode
            dest = out / key
            dest.mkdir(parents=True, exist_ok=True)
            file = dest / "before.json.gz"
            file.write_bytes(
                gzip.compress(
                    json.dumps(
                        save, ensure_ascii=False, separators=(",", ":")
                    ).encode(),
                    mtime=0,
                )
            )
            game.load_save(read(file), game.revision)
            city = case["city"]
            expected = [snapshot(read(file), city)]
            worlds = {r["turn"]: r for r in read(d / mode / "run.json")["worlds"]}
            while game.state.turn < end:
                game.command("observe_turn", {}, game.revision)
                payload = game.export_save(compact=True)
                x = snapshot(payload, city)
                ref = worlds[x["turn"]]
                assert (x["world"], x["rng"]) == (ref["world"], ref["rng"])
                game.load_save(payload, game.revision)
                expected.append(x)
            samples.append(
                dict(
                    name=key,
                    populationCity=city,
                    input_version=save["version"],
                    expected=expected,
                )
            )
    to_json(out / "samples.json", samples)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("make", "verify"))
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    (make if a.action == "make" else verify)(a.source, a.out)
