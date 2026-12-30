"""Settle four more meals from each fixed terminal file without another intervention."""

import argparse
from pathlib import Path
from contextlib import ExitStack
from common import to_json
from v3081_observe import engine
from v3086_results import read
from v308_pairs import write
from v3097_inputs import world
from v3098_run import Front


def follow(root):
    for f in sorted(root.glob("fixed-*/*/terminal.json.gz")):
        run = read(f.parent / "run.json")
        g = engine(run["scenario"])
        g.load_save(read(f), 0)
        assert world(g) == run["worlds"][-1]
        m = Front(g, "control", True, 1)
        with ExitStack() as stack:
            m.install(stack)
            while g.state.turn <= 184:
                g.command("observe_turn", {}, g.revision)
        write(f.parent / "followup.json.gz", dict(end=world(g), events=m.events))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    follow(p.parse_args().root)
