"""Alternate paired runs using the original winter-supply timing and parity checks."""

import json
import os
import runpy
import subprocess
import sys
from pathlib import Path

ROOT = Path("docs/verification/perf31")
PLAN = json.loads((ROOT / "plan.json").read_text())
P = PLAN["speed"]
bench = runpy.run_path("tools/winter-supply/speed.py")
bench["measure"].__globals__["P"] = P


def one(mode):
    opts = bench["BASE"]["override"]
    opts.update(PLAN["override"])
    if mode == "enabled":
        opts["adaptive_payroll"] = True
    print(json.dumps(bench["measure"](mode)))


def time_runs(before, dest):
    data = {k: [] for k in ("base", "optimized", "enabled")}
    for i in range(P["repeat"]):
        for k in list(data)[:: 1 if not i % 2 else -1]:
            source = before if k == "base" else "source"
            env = dict(os.environ, PYTHONPATH=source, PYTHONHASHSEED="0", MARCH_CORE_BACKEND="rust")
            row = json.loads(subprocess.check_output([sys.executable, "-B", __file__, "one", k], env=env))
            data[k].append(row)
            print(i, k, sum(t["cpuNs"] for t in row[P["warmup"] :]) / 1e9, flush=True)
            dest.write_text(json.dumps(dict(data=data), indent=2) + "\n")
    summary = bench["compare"](data)
    dest.write_text(json.dumps(dict(data=data, summary=summary), indent=2) + "\n")
    print(summary)


if __name__ == "__main__":
    if sys.argv[1] == "one":
        one(sys.argv[2])
    elif sys.argv[1] == "verify":
        data = json.loads(Path(sys.argv[2]).read_text())
        assert bench["compare"](data["data"]) == data["summary"]
        print(data["summary"])
    else:
        time_runs(sys.argv[1], Path(sys.argv[2]))
