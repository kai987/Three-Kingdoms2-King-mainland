"""Independently recompute the full-turn gate and check the paired receipts."""
import argparse
from hashlib import sha256
from math import ceil, isfinite
import json
from pathlib import Path
from statistics import mean, median


def summary(times):
    if not times or any(not isfinite(t) or t <= 0 for t in times):
        raise ValueError("Invalid or missing turn time")
    values = sorted(times)
    return dict(count=len(values), minimum=values[0], median=median(values), mean=mean(values),
                maximum=values[-1], p95=values[ceil(.95*len(values))-1],
                below_1000=sum(t < 1000 for t in values))


def check(data):
    builds = {}
    input_hashes, outputs, browser_versions = set(), set(), set()
    for name, sessions in data["acceptance_sessions"].items():
        times = []
        for session in sessions:
            input_hashes.add(session["input"])
            browser_versions.add(session["browser"])
            for sample in session["samples"]:
                if sample["turn"] != 736:
                    raise ValueError("Wrong benchmark turn")
                outputs.add(sample["checksum"])
                times.append(sample["ms"])
        builds[name] = summary(times)
        if len(times) < 12:
            raise ValueError("Insufficient July replays")
    if any(len(values) != 1 for values in (input_hashes, outputs, browser_versions)):
        raise ValueError("July inputs, browser versions or ending states differ")
    windows = {}
    traces = {}
    for name in ("control", "candidate"):
        windows[name] = {r["save_sha256"]: r for r in data["windows"][name]}
        traces[name] = {r["checkpoint"]: r["rows"] for r in data["native_traces"][name]}
    if traces["control"] != traces["candidate"]:
        raise ValueError("Native orders, decisions, RNG or state differ")
    if set(windows["control"]) != set(windows["candidate"]) or set(traces["control"]) != set(windows["control"]):
        raise ValueError("Unpaired checkpoints")
    scores = {}
    entries = 0
    for key, a in windows["control"].items():
        b = windows["candidate"][key]
        for build in (a, b):
            if (len(build["control_ms"]) != 5 or build["parity_turns"] != 5 or
                    len(build["view_checksums"]) != 5 or len(build["save_checksums"]) != 5):
                raise ValueError("Incomplete browser window")
        if a["save_checksums"] != b["save_checksums"] or a["view_checksums"] != b["view_checksums"]:
            raise ValueError("Browser replay diverged")
        rows = traces["control"][key]
        if len(rows) != 5 or [r["save"] for r in rows] != a["save_checksums"]:
            raise ValueError("Native and browser saves differ")
        scores[a["samples"][0]["turn"]] = [median(a["control_ms"]), median(b["control_ms"])]
        entries += sum(r["order_entries"] for r in rows)
    if set(scores) != {1, 181, 721, 736} or entries != 2100:
        raise ValueError("Unexpected replay population")
    return dict(july_ms=builds, window_medians_ms=scores, order_entries=entries,
                subsecond=builds["candidate"]["median"] < 1000)


def check_years(report, data):
    completed = {}
    for name, run in data["long_campaigns"].items():
        path = (report.parent / run["trace"]).resolve()
        if not path.is_relative_to(report.parent.resolve()):
            raise ValueError("Invalid receipt path")
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != run["control_sha256"] or run["control_sha256"] != run["candidate_sha256"]:
            raise ValueError("Campaign receipt hash mismatch")
        header, *rows, terminal = (json.loads(line) for line in raw.splitlines())
        if header["input"] != run["input"] or header["turns"] != run["turns"]:
            raise ValueError("Campaign input mismatch")
        if [row["turn"] for row in rows] != list(range(header["first"]+1, header["first"]+run["turns"]+1)):
            raise ValueError("Missing turn")
        if (terminal["completed"] != run["turns"] or terminal["final_checksum"] != run["final_checksum"] or
                sum("state_checksum" in row for row in rows) != run["exact_save_roundtrips"]):
            raise ValueError("Campaign terminal or reload receipt mismatch")
        completed[name] = terminal["completed"]
    return completed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--require-subsecond", action="store_true")
    args = parser.parse_args()
    data = json.loads(args.report.read_bytes())
    result = check(data)
    result["natural_campaign_turns"] = check_years(args.report, data)
    print(json.dumps(result, indent=2))
    if args.require_subsecond and not result["subsecond"]:
        raise SystemExit(1)
