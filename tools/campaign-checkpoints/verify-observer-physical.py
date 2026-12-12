"""Recompute July and consecutive-window latencies and check the independent simulation receipts."""
import argparse
import gzip
import json
from collections import defaultdict
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from statistics import median

spec = spec_from_file_location("runtime", Path(__file__).with_name("verify-observer-runtime.py"))
runtime = module_from_spec(spec)
spec.loader.exec_module(runtime)

BUILDS = ("control", "economy")
JULY = "5b9b813dc06107b6e5d9c6852bac7421f7dfab840ea1686e74b91540a98b1f59"


def records(path):
    raw = gzip.decompress(path.read_bytes()) if path.suffix == ".gz" else path.read_bytes()
    return [json.loads(line) for line in raw.splitlines()]


def check(root):
    manifest = json.loads((root / "manifest.json").read_bytes())
    files = {p.name for p in root.iterdir() if p.is_file() and p.name != "manifest.json"}
    if files != set(manifest["files"]):
        raise ValueError("Incomplete evidence manifest")
    for name, expected in manifest["files"].items():
        if sha256((root/name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Evidence checksum mismatch: {name}")
    first, terminal = timed(root, "july", "windows.jsonl")
    confirm, terminal_again = timed(root, "recheck", "windows-recheck.jsonl")
    if terminal != terminal_again:
        raise ValueError("Confirmation restored a different July outcome")
    campaigns = {}
    for name in ("orders", "long", "cold"):
        left, right = [records(root/f"{name}-{build}.jsonl.gz") for build in BUILDS]
        if left != right:
            raise ValueError(f"{name} receipts diverged")
        if name == "orders":
            expected = {manifest["inputs"][name] for name in ("000.json","180.json","720.json","735.json")}
            if {w["checkpoint"] for w in left} != expected or any(len(w["rows"]) != 5 for w in left):
                raise ValueError("Incomplete native windows")
            saves = {(w["checkpoint"], row["turn"]-1):row["save"] for w in left for row in w["rows"]}
            for series in ("windows.jsonl", "windows-recheck.jsonl"):
                for window in records(root/series):
                    for row in window["rows"]:
                        if row["save"] != saves[(window["input"], row["turn"])]:
                            raise ValueError("Native and browser saves differ")
            orders = sum(row["order_entries"] for window in left for row in window["rows"])
            july = next(w for w in left if w["checkpoint"] == JULY)["rows"][0]
            if orders != 2100 or july["considered"] != 1910 or july["save"] not in terminal:
                raise ValueError("Wrong work or terminal receipt")
        else:
            turns = len(left)-2
            reloads = sum("state_checksum" in row for row in left)
            if (turns, reloads) != {"long": (720, 21), "cold": (180, 6)}[name]:
                raise ValueError(f"Incomplete {name} campaign")
            campaigns[name] = dict(turns=turns, reloads=reloads, checksum=left[-1]["final_checksum"])
    projection = records(root/"projections.jsonl.gz")
    signature = sha256(gzip.decompress((root/"projections.jsonl.gz").read_bytes())).hexdigest()
    if not projection[-1]["bounded"] or set(manifest["projection_sha256"].values()) != {signature}:
        raise ValueError("Projection or daily meal receipts differ")
    for device, turns in (("desktop", 100), ("touch", 3)):
        saves = set()
        for build in BUILDS:
            data = json.loads((root/f"memory-{build}-{device}.json").read_bytes())
            snapshots = data["snapshots"]
            labels = [s["label"] for s in snapshots]
            if (len(data["peaks"]) != turns or labels != ["ready", "restored"] +
                    [f"turn-{i}" for i in range(1, turns+1)] +
                    ["reload-1", "reload-2", "reload-3", "other-scenario", "restored-original"]):
                raise ValueError("Incomplete memory sequence")
            if any(s["buffers"][2] for s in snapshots) or not snapshots[-1]["buffers"][0]:
                raise ValueError("Transfer detachment check failed")
            saves.add(data["checksum"])
        if len(saves) != 1:
            raise ValueError("Scenario switch/reload diverged")
    return dict(first=first, confirmation=confirm, order_entries=orders, july_offers=july["considered"],
                campaigns=campaigns, projection_cases=len(projection))


def timed(root, prefix, windows_file):
    pool = defaultdict(list)
    pairs = []
    terminal = set()
    browsers = set()
    for i in range(1, 9):
        pair = {}
        for build in BUILDS:
            run = json.loads((root/f"{prefix}-{build}-{i}.json").read_bytes())
            if run["input"] != JULY or len(run["samples"]) != 3:
                raise ValueError("Wrong checkpoint or restore count")
            browsers.add(run["browser"])
            values = []
            for row in run["samples"]:
                if row["turn"] != 736:
                    raise ValueError("Wrong turn")
                terminal.add(row["checksum"])
                values.append(row["ms"])
            pool[build].extend(values)
            pair[build] = median(values)
        pairs.append(pair)
    if len(terminal) != 1 or len(browsers) != 1:
        raise ValueError("July replays diverged")
    windows = defaultdict(dict)
    for row in records(root/windows_file):
        key = row["input"], row["block"]
        if row["build"] in windows[key] or len(row["rows"]) != 5:
            raise ValueError("Duplicate or incomplete Chromium window")
        windows[key][row["build"]] = row["rows"]
    summaries = defaultdict(lambda: defaultdict(list))
    if len(windows) != 8:
        raise ValueError("Expected four paired windows measured in both orders")
    for pair in windows.values():
        for left, right in zip(pair["control"], pair["candidate"], strict=True):
            if any(left[k] != right[k] for k in ("turn", "save", "view")):
                raise ValueError("Complete browser state/view divergence")
        for build, rows in pair.items():
            summaries[rows[0]["turn"]][build].extend(row["ms"] for row in rows)
    if sorted(summaries) != [1, 181, 721, 736]:
        raise ValueError("Unexpected checkpoint turns")
    if any(len(values) != 10 for pair in summaries.values() for values in pair.values()):
        raise ValueError("Incomplete paired window")
    return dict(july={b:runtime.summary(v) for b,v in pool.items()}, pairs=pairs,
                window_medians={k:{b:median(v) for b,v in pair.items()} for k,pair in summaries.items()}), terminal



if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--require-subsecond", action="store_true")
    args = parser.parse_args()
    report = check(args.directory)
    print(json.dumps(report, indent=2))
    if args.require_subsecond and any(report[k]["july"]["economy"]["median"] >= 1000
                                      for k in ("first", "confirmation")):
        raise SystemExit("July median is still above the release target")
