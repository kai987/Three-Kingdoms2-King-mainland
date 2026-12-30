"""Matched native AI and end-to-end observer measurements, including the wire format."""
import json
import os
import runpy
import subprocess
import sys
from pathlib import Path
from statistics import median
from time import process_time_ns

plan = json.loads(Path("docs/verification/trade34/plan.json").read_text())
p = plan["speed"]


def one():
    from remake import strategic_ai, faction_economy
    prior = runpy.run_path("tools/perf31/speed.py")
    runner = prior["bench"]
    prior["P"].update(p)
    runner["BASE"]["override"].update(prior["PLAN"]["override"], adaptive_payroll=True, **plan["override"])
    records = []
    run = strategic_ai.run

    def measure_ai(game, state, payload):
        start = process_time_ns()
        row = dict(plans=0, forecasts=0)
        records.append(row)
        result = run(game, state, payload)
        row["aiNs"] = process_time_ns() - start
        return result

    def count(method, key):
        def counted(*args, **kwargs):
            if records:
                records[-1][key] += 1
            return method(*args, **kwargs)
        return counted

    strategic_ai.run = measure_ai
    faction_economy.plan = count(faction_economy.plan, "plans")
    faction_economy._forecast = count(faction_economy._forecast, "forecasts")
    rows = runner["measure"]("enabled")
    assert len(rows) == len(records)
    print(json.dumps([a | b for a, b in zip(rows, records)]))


def compare(data):
    summary = {}
    for name, runs in data.items():
        assert len(runs) == p["repeat"]
        for run in runs:
            assert len(run) == p["turns"] + p["warmup"]
            for a, b in zip(run, data["base"][0]):
                assert all(a[f] == b[f] for f in ("turn", "save", "view")), (name, a, b)
        summary[name] = {}
        for field in ("aiNs", "commandNs", "cpuNs", "wallNs", "plans", "forecasts"):
            values = [sum(t[field] for t in run[p["warmup"]:]) for run in runs]
            if field.endswith("Ns"):
                summary[name][field[:-2]+"Ms"] = median(values) / (1e6 * p["turns"])
            else:
                summary[name][field] = median(values)
    summary["lowerCPU"] = summary["candidate"]["cpuMs"] < summary["base"]["cpuMs"]
    return summary


def measure(base, dest):
    data = {"base": [], "candidate": []}
    for n in range(p["repeat"]):
        for name in list(data)[:: -1 if n % 2 else 1]:
            env = dict(os.environ, PYTHONPATH=base if name == "base" else "source",
                       PYTHONHASHSEED="0", MARCH_CORE_BACKEND="rust")
            rows = json.loads(subprocess.check_output([sys.executable, "-B", __file__, "one"], env=env))
            data[name].append(rows)
            dest.write_text(json.dumps(data, indent=2)+"\n")
            print(n, name, flush=True)
    print(compare(data))


if __name__ == "__main__":
    if sys.argv[1] == "one":
        one()
    elif sys.argv[1] == "verify":
        print(compare(json.loads(Path(sys.argv[2]).read_text())))
    else:
        measure(sys.argv[1], Path(sys.argv[2]))
