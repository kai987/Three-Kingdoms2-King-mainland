"""Collect completed Actions timing artifacts and replay campaign partitions."""
import argparse
import gzip
import importlib.util
import json
import subprocess
from pathlib import Path
from statistics import median

import run_campaign_tests as runner

ROOT = runner.ROOT
spec = importlib.util.spec_from_file_location("workflow_time", Path(__file__).with_name("observer-workflow-time.py"))
workflow_time = importlib.util.module_from_spec(spec)
spec.loader.exec_module(workflow_time)


def collect(directory, output, browser_shards=5):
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
    expected = sorted((p, i) for p in ('desktop-chromium', 'touch-chromium')
                      for i in range(1, browser_shards+1))
    if browser["commit"] != run["head_sha"] or sorted(
            (r['project'], r['shard']) for r in browser['shards']) != expected:
        raise ValueError("Incomplete browser timing receipt")
    data = dict(run_id=run["id"], campaign=shards, browser=browser, workflow=summary)
    output.write_bytes(gzip.compress(json.dumps(data, separators=(",", ":")).encode(), mtime=0))


def read(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def module_times(data, backend):
    return {path: ms for row in data["campaign"][backend] for path, ms in row["module_ms"].items()}


def baseline(samples, *, latest_inventory=False):
    ids = [r["run_id"] for r in samples]
    backends = {}
    for backend in runner.BACKENDS:
        times = [module_times(r, backend) for r in samples]
        if not latest_inventory and any(t.keys() != times[0].keys() for t in times):
            raise ValueError("Calibration inventory changed")
        # A new module contributes only measured samples. Never impute its
        # duration from a removed module or from the scheduling fallback.
        backends[backend] = {path: round(median(t[path] for t in times if path in t))
                             for path in sorted(times[-1])}
    basis = ("Per-backend median across successful runs containing each module in the most recent inventory."
             if latest_inventory else "Median of the passing module_ms measurements for each backend.")
    return dict(schema="tk2-campaign-module-durations-v1",
                source=dict(run_ids=ids, basis=basis), backends=backends)


def model(data, estimates, weights, runner_reference=None):
    # Hold starts and non-module job costs fixed. Report a separate sensitivity
    # that normalizes each observation to its source runner then applies the
    # destination runner's median factor. Neither counterfactual schedules runners.
    ends = {}
    for backend in runner.BACKENDS:
        costs = module_times(data, backend)
        originals = data["campaign"][backend]
        normalized = dict(costs)
        factors = [1.0] * len(originals)
        if runner_reference:
            for i, shard in enumerate(originals):
                reference = runner_reference["backends"][backend]
                factor = median(ms/reference[k] for k,ms in shard["module_ms"].items() if reference[k] >= 500)
                factors[i] = factor
                for k,ms in shard["module_ms"].items():
                    normalized[k] = ms/factor
        groups = runner.partition_modules(sorted(costs), 6, durations=estimates["backends"][backend], weights=weights)
        for i, (group, original) in enumerate(zip(groups, originals, strict=True), 1):
            name = f"verify / campaign-rules ({backend}, {i})"
            job = next(j for j in data["workflow"]["jobs"] if j["job"] == name)
            # Concurrent workers overlap. A shard waits for its longest group.
            workers = original.get('workers', [original])
            actual = max(sum(original['module_ms'][p] for p in w['files']) for w in workers)
            overhead = job['elapsed'] - actual / 1000
            parts = runner.partition_modules(group, len(workers), durations=estimates['backends'][backend])
            work = max(sum(normalized[p] for p in part) for part in parts) * factors[i-1] / 1000
            ends[name] = round(job["start_after_workflow"] + overhead + work, 2)
    return max(ends.values())


def assess(samples, old):
    trained = baseline(samples[:3])
    alternatives = [
        ("original",old,(2,2,2,2,1,1)), ("durations only",trained,(2,2,2,2,1,1)),
        ("moderate fifth",trained,(5,5,5,5,3,2)), ("larger fifth",trained,(5,5,5,5,4,2)),
        ("full fifth",trained,(5,5,5,5,5,2)), ("equal",trained,(1,1,1,1,1,1))]
    report = []
    for data in samples:
        models = {name:dict(fixed_starts=model(data,est,w),
                            runner_adjusted=model(data,est,w,trained)) for name,est,w in alternatives}
        observed = {}
        for backend in runner.BACKENDS:
            reference = trained["backends"][backend]
            shards = []
            for row in data["campaign"][backend]:
                values = row["module_ms"]
                name = f"verify / campaign-rules ({backend}, {row['shard']})"
                job = next(j for j in data["workflow"]["jobs"] if j['job']==name)
                ordered = sorted(values, key=values.get, reverse=True)
                shards.append(dict(shard=row['shard'], predicted_ms=row['estimated_ms'], observed_ms=sum(values.values()),
                    test_step_seconds=next(s['seconds'] for s in job['steps'] if s['name'].startswith('Campaign behavior with')),
                    delay=job['after_dependencies'], runner_factor=median(v/reference[k] for k,v in values.items()
                                                                         if reference[k]>=500),
                    top=[(k,values[k],old['backends'][backend].get(k,runner.UNMEASURED_MS),reference[k]) for k in ordered[:5]]))
            observed[backend]=shards
        report.append(dict(run=data['run_id'],models=models,observed=observed,browser=data['browser']['shards']))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    collect_cmd = sub.add_parser("collect")
    collect_cmd.add_argument("directory", type=Path)
    collect_cmd.add_argument("output", type=Path)
    collect_cmd.add_argument("--browser-shards", choices=(3, 4, 5), type=int, default=5,
                             help="Use 3 or 4 for archived runs with fewer browser shards per device.")
    fit = sub.add_parser("fit")
    fit.add_argument("--latest-inventory", action="store_true",
                     help="Fit only the last input's inventory. Supply receipts oldest first.")
    fit.add_argument("receipts", type=Path, nargs="+")
    compare = sub.add_parser("assess")
    compare.add_argument("receipts", type=Path, nargs="+", help="Three training runs, then holdout and optional candidate runs")
    compare.add_argument("--baseline", default="ca284472108708311d43eb6d80fb2b2bb9bcdfa4")
    args = parser.parse_args()
    if args.mode == "collect":
        collect(args.directory, args.output, args.browser_shards)
    elif args.mode == "assess":
        old = json.loads(subprocess.check_output(["git","show",args.baseline+":tools/ci/campaign-durations.json"], cwd=ROOT))
        print(json.dumps(assess([read(p) for p in args.receipts], old), indent=2))
    else:
        estimates = baseline([read(p) for p in args.receipts], latest_inventory=args.latest_inventory)
        print(json.dumps(estimates, indent=2))
