"""Run one reproducible full-world observer or a fixed-border household panel."""

import gzip
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, "tools/population-balance")
import run as engine

ROOT = Path("docs/verification/perf31")
PLAN = json.loads((ROOT / "plan.json").read_text())


def configure(arm):
    engine.PLAN["override"].update(PLAN["override"])
    assert engine.PLAN["turns"] == PLAN["turns"] and engine.PLAN["months"] == PLAN["months"]
    assert arm in PLAN["arms"]
    if arm == "adaptive":
        engine.PLAN["override"]["adaptive_payroll"] = True
    sample = engine.sample

    def record(game, billed):
        result = sample(game, billed)
        state = game.state
        result["actions"] = dict(state.extension["civic_affairs"]["counts"])
        from remake.han_autonomy import local
        prefectures = [k for k in state.extension["han_autonomy"]["cities"] if local(state, k)]
        if prefectures:
            values = state.extension["city_development"]["cities"]
            amounts = [(state.cities[k].gold, state.cities[k].grain, values[k]["population"]) for k in prefectures]
            assert min(map(min, amounts)) >= 0
            result["local"] = [len(amounts), *map(sum, zip(*amounts))]
        return result

    engine.sample = record


def done(file, case, seed, stage):
    if not file.exists():
        return False
    with gzip.open(file) as fp:
        doc = json.load(fp)
    if (doc["case"], doc["seed"], str(doc["arm"]), doc["status"]) == (case, int(seed), str(stage), "complete"):
        return True
    raise RuntimeError(f"Archive partial or mismatched result before rerun: {file}")


def launch(arm, mode, workers):
    revision = arm in ("revision", "connected")
    assert (arm in PLAN["arms"] or revision) and mode in ("observer", "panel")
    folder = Path(os.environ.get("PERF31_RAW", ROOT / "raw")) / arm / mode
    stage = 24 if mode == "observer" else "active"

    def job(key):
        case, seed = key
        file = folder / str(seed) / str(stage) / (case + ".json.gz")
        if revision and mode == "observer":
            # The only changes are stricter vetoes immediately before the first
            # write. If the original never wrote, the entire execution is shared.
            for prior in (["adaptive", "revision"] if arm=="connected" else ["adaptive"]):
                original = folder.parents[1] / prior / mode / file.relative_to(folder)
                with gzip.open(original) as fp:
                    doc = json.load(fp)
                assert doc["status"] == "complete" and len(doc["rows"]) == PLAN["turns"] + 1
                if not doc["rows"][-1]["actions"]["in_kind_cities"]:
                    return 0
        if done(file, case, seed, stage):
            return 0
        return subprocess.call(
            [sys.executable, "-B", __file__, "adaptive" if revision else arm, "one", str(folder),
             case, str(seed), str(stage)]
        )

    with ThreadPoolExecutor(max_workers=workers) as pool:
        return int(any(list(pool.map(job, [(c, s) for c in engine.CASES for s in PLAN["seeds"]]))))


if __name__ == "__main__":
    arm, mode, *args = sys.argv[1:]
    if mode == "one":
        configure(arm)
        folder, case, seed, stage = args
        if done(Path(folder)/seed/stage/(case+".json.gz"), case, seed, stage):
            sys.exit(0)
        sys.exit(engine.run(folder, case, int(seed), 24 if stage == "24" else stage))
    sys.exit(launch(arm, mode, int(args[0])))
