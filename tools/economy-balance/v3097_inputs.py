"""Authenticate the published opening and every game-produced state preceding order 287."""

import argparse
import hashlib
from pathlib import Path

from common import ROOT, to_json
from remake.campaign import digest
from v3081_observe import engine
from v3086_results import read
from v308_pairs import write

SPEC = read(ROOT / "docs/escort-food-cost-v3097/protocol.json")
CASE = "raw/final/holdout/227-02-936101"


def world(game):
    state = game.to_dict()
    return dict(turn=state["turn"], world=digest(state), rng=state["rng"])


def prepare(parent, out):
    out.mkdir(parents=True, exist_ok=True)
    sums = dict(
        line.split("  ", 1)[::-1]
        for line in (parent / "SHA256SUMS").read_text().splitlines()
    )

    def original(name):
        rel = CASE + "/" + name
        file = parent / rel
        assert hashlib.sha256(file.read_bytes()).hexdigest() == sums[rel]
        return read(file)

    official = original("plain/run.json")["worlds"]
    added = original("neighbour/run.json")
    game = engine("227-02")
    game.load_save(original("opening.json.gz"), 0)
    prefix = []
    while game.state.turn < 152:
        game.command("observe_turn", {}, game.revision)
        row = world(game)
        assert row == official[len(prefix)] == added["worlds"][len(prefix)], row["turn"]
        prefix.append(row)
    write(out / "turn-152.json.gz", game.export_save(compact=True))
    to_json(out / "prefix.json", prefix)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    prepare(args.parent, args.out)
