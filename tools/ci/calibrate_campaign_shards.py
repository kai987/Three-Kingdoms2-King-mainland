"""Collect completed Actions timing artifacts and replay campaign partitions."""
import argparse
import gzip
import importlib.util
import json
from pathlib import Path
from statistics import median

import run_campaign_tests as runner

ROOT = runner.ROOT
spec = importlib.util.spec_from_file_location("workflow_time", Path(__file__).with_name("observer-workflow-time.py"))
workflow_time = importlib.util.module_from_spec(spec)
spec.loader.exec_module(workflow_time)


def collect(directory, output):
    run = json.loads((directory / "run.json").read_bytes())
    jobs = [j for p in json.loads((directory / "jobs.json").read_bytes()) for j in p["jobs"]]
    summary = workflow_time.summarize(run, jobs, (ROOT / ".github/workflows/web-checks.yml").read_text(), run["head_sha"])
    if summary["conclusion"] != "success":
        raise ValueError("Passing full run required")
    shards = {}
    inventory = set(runner.load_registry()[0]["modules"])
    for backend in runner.BACKENDS:
        rows = []
        for path in sorted(directory.glob(f"campaign-timings-{backend}-*-{run['head_sha']}-attempt-{run['run_attempt']}/campaign-timings.json")):
            row = json.loads(path.read_bytes())
            if (not row["passed"] or row["backend"] != backend or set(row["module_ms"]) != set(row["files"])
                    or len(row["files"]) != row["file_count"] or row["all_file_count"] != len(inventory)):
                raise ValueError(f"Invalid execution receipt in {path}")
            rows.append(row)
        if ([r["shard"] for r in rows] != list(range(1, 7)) or
                sorted(n for r in rows for n in r["files"]) != sorted(inventory)):
            raise ValueError(f"Incomplete {backend} run")
        shards[backend] = rows
    browser = json.loads(next(directory.glob(f"browser-timing-summary-{run['head_sha']}/summary.json")).read_bytes())
    if browser["commit"] != run["head_sha"] or len(browser["shards"]) != 6:
        raise ValueError("Incomplete browser timing receipt")
    data = dict(run_id=run["id"], campaign=shards, browser=browser, workflow=summary)
    output.write_bytes(gzip.compress(json.dumps(data, separators=(",", ":")).encode(), mtime=0))


def read(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def module_times(data, backend):
    return {path: ms for row in data["campaign"][backend] for path, ms in row["module_ms"].items()}


def baseline(samples):
    ids = [r["run_id"] for r in samples]
    backends = {}
    for backend in runner.BACKENDS:
        times = [module_times(r, backend) for r in samples]
        if any(t.keys() != times[0].keys() for t in times):
            raise ValueError("Calibration inventory changed")
        backends[backend] = {path: round(median(t[path] for t in times)) for path in sorted(times[0])}
    return dict(schema="tk2-campaign-module-durations-v1",
                source=dict(run_ids=ids, basis="Median of the passing module_ms measurements for each backend."),
                backends=backends)


def model(data, estimates, weights):
    # Keep each historical job's actual start and its non-module overhead.
    # Moving measured module work between runners is a counterfactual, not an elapsed benchmark.
    ends = {}
    for backend in runner.BACKENDS:
        costs = module_times(data, backend)
        groups = runner.partition_modules(sorted(costs), 6, durations=estimates["backends"][backend], weights=weights)
        for i, (group, original) in enumerate(zip(groups, data["campaign"][backend], strict=True), 1):
            name = f"verify / campaign-rules ({backend}, {i})"
            job = next(j for j in data["workflow"]["jobs"] if j["job"] == name)
            overhead = job["elapsed"] - sum(original["module_ms"].values()) / 1000
            ends[name] = round(job["start_after_workflow"] + overhead + sum(costs[p] for p in group) / 1000, 2)
    return ends


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    collect_cmd = sub.add_parser("collect")
    collect_cmd.add_argument("directory", type=Path)
    collect_cmd.add_argument("output", type=Path)
    fit = sub.add_parser("fit")
    fit.add_argument("receipts", type=Path, nargs="+")
    args = parser.parse_args()
    if args.mode == "collect":
        collect(args.directory, args.output)
    else:
        print(json.dumps(baseline([read(p) for p in args.receipts]), indent=2))
