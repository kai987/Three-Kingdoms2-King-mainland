"""Rebuild the historical turn starts from archived game-produced saves and per-turn hashes."""

import argparse, hashlib, json
from pathlib import Path
from common import ROOT, to_json
from remake.campaign import digest
from v3081_observe import engine
from v3086_results import read
from v308_pairs import write

SPEC = read(ROOT / "docs/recurring-city-shortages-v3096/protocol.json")


def prepare(parent, out, case):
    folder = out / case["name"]
    folder.mkdir(exist_ok=True, parents=True)
    hashes = {
        n: h
        for h, n in (
            l.split("  ", 1) for l in (parent / "SHA256SUMS").read_text().splitlines()
        )
    }
    loc = f"raw/screen/{case['scenario']}-{case['seed']}/"

    def get(rel):
        path = parent / (loc + rel)
        assert hashlib.sha256(path.read_bytes()).hexdigest() == hashes[loc + rel]
        return read(path)

    g = engine(case["scenario"])
    g.load_save(get("opening.json.gz"), 0)
    history = get("normal/run.json")["worlds"]
    verified = []
    while g.state.turn < case["start"]:
        g.command("observe_turn", {}, g.revision)
        r = history[g.state.turn - 2]
        s = g.to_dict()
        assert (g.state.turn, digest(s), s["rng"]) == (r["turn"], r["world"], r["rng"])
        verified.append(r)
    write(folder / "opening.json.gz", g.export_save(compact=True))
    to_json(
        folder / "reference.json",
        [r for r in history if case["start"] < r["turn"] <= case["end"] + 1],
    )
    to_json(
        folder / "provenance.json",
        dict(
            parent=SPEC["parent"],
            original={
                loc + k: hashes[loc + k]
                for k in ("opening.json.gz", "normal/run.json", "normal/events.json.gz")
            },
            checkpoint_sha256=hashlib.sha256(
                (folder / "opening.json.gz").read_bytes()
            ).hexdigest(),
            prefix=verified,
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("parent", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("case")
    a = p.parse_args()
    prepare(a.parent, a.out, next(c for c in SPEC["fixed"] if c["name"] == a.case))
