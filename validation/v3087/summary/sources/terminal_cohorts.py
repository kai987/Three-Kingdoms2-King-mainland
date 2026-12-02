"""Run from the V3.0.8.7 code checkout: pass the published raw and output paths."""
import argparse
from collections import Counter
from pathlib import Path
import sys

sys.path.insert(0, str(Path.cwd() / "tools/economy-balance"))
from common import to_json
from remake.campaign import verified_save_content
from v3085_results import lines
from v3086_results import read


def summarize(directory):
    state = verified_save_content(read(directory / "end.json.gz"))["state"]
    active = state["extension"]["logistics"]["convoys"]
    exposed = {event["convoy"] for turn in lines(directory / "turns.jsonl.gz")
               for event in turn["moves"] if event["event"] == "observed_capture_during_return"}
    cohorts = {"all_open": active, "exposed_open": [row for row in active if row["id"] in exposed]}
    return {name: {"count": len(rows), "by_status": dict(Counter(row["status"] for row in rows)),
                   "at_waiting_node": [row["id"] for row in rows if row["status"] == "waiting"]}
            for name, rows in cohorts.items()}


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("raw", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()
before, after = ({d.name: summarize(d) for d in sorted((args.raw / "paired" / group).iterdir())}
                 for group in ("control", "release"))
assert before == after
to_json(args.output, after)
