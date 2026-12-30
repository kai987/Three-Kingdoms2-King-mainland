"""Run one reproducible full-world observer or a fixed-border household panel."""

import gzip
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, "tools/population-balance")
import run as engine

ROOT = Path("docs/verification/civic")
PLAN = json.loads((ROOT / "plan.json").read_text())


def configure(arm):
    engine.PLAN["override"].update(PLAN["override"])
    assert engine.PLAN["turns"] == PLAN["turns"] and engine.PLAN["months"] == PLAN["months"]
    if arm in ("civic", "relief"):
        engine.PLAN["override"]["civic_affairs"] = True
    else:
        assert arm == "base"
    sales = []
    if arm == "relief":
        from sale_trial import install

        install(sales)
    sample = engine.sample

    def record(game, billed):
        result = sample(game, billed)
        extra = game.state.extension.get("civic_affairs")
        if extra is not None:
            result["actions"] = dict(extra["counts"])
        if arm == "relief" and sales:
            result["emergencySales"] = sales.copy()
            sales.clear()
        return result

    engine.sample = record


def launch(arm, mode, workers):
    assert arm in [*PLAN["arms"], "relief"] and mode in ("observer", "panel")
    folder = ROOT / "raw" / arm / mode
    stage = 24 if mode == "observer" else "active"

    def job(key):
        case, seed = key
        file = folder / str(seed) / str(stage) / (case + ".json.gz")
        if file.exists():
            with gzip.open(file) as fp:
                doc = json.load(fp)
            if doc["status"] == "complete":
                return 0
            raise RuntimeError(f"Archive partial result before rerun: {file}")
        return subprocess.call(
            [sys.executable, "-B", __file__, arm, "one", str(folder), case, str(seed), str(stage)]
        )

    with ThreadPoolExecutor(max_workers=workers) as pool:
        return int(any(list(pool.map(job, [(c, s) for c in engine.CASES for s in PLAN["seeds"]]))))


if __name__ == "__main__":
    arm, mode, *args = sys.argv[1:]
    if mode == "one":
        configure(arm)
        folder, case, seed, stage = args
        sys.exit(engine.run(folder, case, int(seed), 24 if stage == "24" else stage))
    sys.exit(launch(arm, mode, int(args[0])))
