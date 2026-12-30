"""Recompute timing, behavior and memory checks from the archived faction-supply experiments."""

import argparse
import importlib.util
import json
from hashlib import sha256
from pathlib import Path
from statistics import median

spec = importlib.util.spec_from_file_location(
    "observer_receipts", Path(__file__).with_name("verify-observer-runtime.py")
)
observer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(observer)


def verify(report):
    data = json.loads(report.read_bytes())
    checks = observer.check(data)
    checks["years"] = observer.check_years(report, data)
    july = data["july_input"]
    for sessions in data["acceptance_sessions"].values():
        if len(sessions) != 8 or any(s["input"] != july or len(s["samples"]) != 3 for s in sessions):
            raise ValueError("Expected eight sessions of three July replays per build")
    for name in ("control", "candidate"):
        traces = {r["checkpoint"]: r["rows"] for r in data["native_traces"][name]}
        first = traces[july][0]
        if first["considered"] != 1910:
            raise ValueError("July supply coverage changed")
        if any(
            s["checksum"] != first["save"]
            for session in data["acceptance_sessions"][name]
            for s in session["samples"]
        ):
            raise ValueError("Timed response does not match the traced authoritative save")

    folder = report.parent.resolve()

    def artifact(name):
        path = (folder / name).resolve()
        if (
            not path.is_relative_to(folder)
            or sha256(path.read_bytes()).hexdigest() != data["files"][name]
        ):
            raise ValueError("Unverified evidence file: " + name)
        return path

    for name in data["files"]:
        artifact(name)
    memory = {}
    for device in ("desktop", "touch"):
        endings = []
        for build in ("control", "candidate"):
            run = json.loads(artifact(data["memory"][device][build]).read_bytes())
            steps = [r for r in run["snapshots"] if r["label"].startswith("turn-")]
            if len(steps) != (100 if device == "desktop" else 3) or len(run["peaks"]) != len(steps):
                raise ValueError("Incomplete sampled turns")
            if any(b["turn"] != a["turn"] + 1 for a, b in zip(steps, steps[1:])):
                raise ValueError("Memory trace skipped a turn")
            if any(s["buffers"][2] for s in run["snapshots"]):
                raise ValueError("Worker retained transferred reply buffer")
            if [r["label"] for r in run["snapshots"][-5:]] != [
                "reload-1",
                "reload-2",
                "reload-3",
                "other-scenario",
                "restored-original",
            ]:
                raise ValueError("Missing restore or scenario switch")
            ends = [r["rss"] for r in steps]
            memory[device, build] = dict(
                peak_sampled_rss=max(run["peaks"]),
                last_rss=ends[-1],
                early_median_rss=median(ends[:10]),
                late_median_rss=median(ends[-10:]),
                initial_heap=run["snapshots"][1]["heap"],
                final_heap=steps[-1]["heap"],
            )
            endings.append(run["checksum"])
        if endings[0] != endings[1]:
            raise ValueError("Memory replay changed campaign outcome")
    checks["memory"] = {f"{device}_{build}": v for (device, build), v in memory.items()}

    paired = {}
    for line in artifact(data["counterbalanced_windows"]).read_text().splitlines():
        row = json.loads(line)
        paired.setdefault((row["input"], row["block"]), {})[row["build"]] = row["rows"]
    if len(paired) != 8:
        raise ValueError("Incomplete counterbalanced windows")
    repeats = {}
    for (save, block), pair in paired.items():
        a, b = pair["control"], pair["candidate"]
        stamped = next(w for w in data["windows"]["control"] if w["save_sha256"] == save)
        if len(a) != 5 or len(b) != 5 or block not in (0, 1):
            raise ValueError("Missing window rows")
        for i, (x, y) in enumerate(zip(a, b)):
            if (x["turn"], x["view"], x["save"]) != (y["turn"], y["view"], y["save"]) or (
                x["save"] != stamped["save_checksums"][i] or x["view"] != stamped["view_checksums"][i]
            ):
                raise ValueError("Counterbalanced state/view mismatch")
        key = a[0]["turn"]
        group = repeats.setdefault(key, {"control": [], "candidate": []})
        for build in pair:
            group[build].extend(r["ms"] for r in pair[build])
    checks["counterbalanced_medians"] = {
        key: {b: median(v) for b, v in row.items()} for key, row in repeats.items()
    }
    return checks


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--require-subsecond", action="store_true")
    args = parser.parse_args()
    result = verify(args.report)
    print(json.dumps(result, indent=2))
    if args.require_subsecond and not result["subsecond"]:
        raise SystemExit(1)
