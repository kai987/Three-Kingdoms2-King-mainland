"""Reproduce the targeted arrears panel and trace unpaid city months."""
import json
import os
import runpy
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PLAN = json.loads(Path("docs/verification/turn32/plan.json").read_text())


def one(out, mode, case, seed):
    from remake import payroll
    runner = runpy.run_path("tools/perf31/run.py")
    runner["configure"](PLAN["arm"])
    engine = runner["engine"]
    assert engine.PLAN["turns"] == PLAN["turns"] and engine.PLAN["months"] == PLAN["months"]
    if os.environ.get("LOCAL_FINANCE") == "1":
        engine.PLAN["override"]["local_finance"] = True
    if os.environ.get("TURN32_STORAGE") == "1":
        check = json.loads(Path("docs/verification/turn32/storage-check.json").read_text())
        assert [case, seed] in check["cases"] and mode == "observer" and check["turns"] == PLAN["turns"]
        engine.PLAN["override"].update(check["override"])
    sample = engine.sample
    pay = payroll.pay_city
    deficits = {}

    def observe(state, city, previous, shortfalls):
        cash, stock = city.gold, city.grain
        receipts = pay(state, city, previous, shortfalls)
        unpaid = sum(r["gold_paid"] < r["gold"] or r["grain_paid"] < r["grain"] for r in receipts.values())
        if unpaid:
            acc = state.extension["taxation"]["cities"][city.id]
            money, grain, gap, missing = (sum(r[k] for r in receipts.values())
                                         for k in ("gold", "grain", "gold_paid", "grain_paid"))
            deficits[city.id] = [city.owner, unpaid, money-gap, grain-missing, cash, stock, money, grain,
                                 acc["stipend"].get("gold", 0), acc["settlement"]["covered"],
                                 state.extension["civic_affairs"]["loans"].get(city.id, 0)]
        return receipts

    def record(game, billed):
        row = sample(game, billed)
        row["deficits"] = deficits.copy()
        deficits.clear()
        assert sum(x[1] for x in row["deficits"].values()) == billed["unpaid"]
        return row

    engine.sample = record
    payroll.pay_city = observe
    return engine.run(str(out/mode), case, seed, 24 if mode == "observer" else "active")


if __name__ == "__main__":
    if sys.argv[1] == "one":
        sys.exit(one(Path(sys.argv[2]), *sys.argv[3:5], int(sys.argv[5])))
    out, workers = sys.argv[1:]
    jobs = [(m, c, s) for m in ("observer", "panel") for c in PLAN[m] for s in PLAN["seeds"]]

    def launch(job):
        return subprocess.call([sys.executable, "-B", __file__, "one", out, *map(str, job)])

    with ThreadPoolExecutor(int(workers)) as pool:
        sys.exit(int(any(list(pool.map(launch, jobs)))))
