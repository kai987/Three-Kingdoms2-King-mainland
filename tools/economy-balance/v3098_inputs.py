"""Restore the authentic V3097 worlds, saving both controls before the Yulin build-up."""

import argparse
import hashlib
import json
from contextlib import ExitStack
from pathlib import Path
from common import ROOT, to_json
from v3081_observe import engine
from v3086_results import read
from v308_pairs import write
from v3097_inputs import world
from v3097_run import EscortMonitor

SPEC = read(ROOT / "docs/frontline-grain-v3098/protocol.json")


def prepare(parent, out, arm):
    key = "raw/227-02-937103/" + arm + "/"
    sums = dict(
        line.split("  ", 1)[::-1]
        for line in (parent / "SHA256SUMS").read_text().splitlines()
    )

    def get(name):
        path = parent / (key + name)
        assert hashlib.sha256(path.read_bytes()).hexdigest() == sums[key + name]
        return read(path)

    ref = get("run.json")
    g = engine(SPEC["scenario"])
    g.load_save(get("opening.json.gz"), 0)
    dest = out / arm
    dest.mkdir(parents=True, exist_ok=True)
    monitor = EscortMonitor(g, False, arm)
    ledger = []
    with ExitStack() as stack:
        monitor.install(stack)
        while g.state.turn < 151:
            s = g.state
            if s.turn in (120, 135, 145, 150):
                write(dest / f"turn-{s.turn}.json.gz", g.export_save(compact=True))
            g.command("observe_turn", {}, g.revision)
            observed = world(g)
            assert observed == ref["worlds"][len(ledger)], observed["turn"]
            ledger.append(observed)
    write(dest / "turn-151.json.gz", g.export_save(compact=True))
    assert json.loads(json.dumps(monitor.acted)) == [
        r for r in ref["interventions"] if r["turn"] < 151
    ]
    to_json(
        dest / "prefix.json",
        dict(
            worlds=ledger,
            interventions=monitor.acted,
            original={k: v for k, v in sums.items() if k.startswith(key)},
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("parent", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("arm", choices=("normal", "neighbour"))
    a = p.parse_args()
    prepare(a.parent, a.out, a.arm)
