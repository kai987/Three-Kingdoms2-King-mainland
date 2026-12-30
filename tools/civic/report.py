"""Rebuild all comparisons from raw archives, retaining unmatched and stopped samples."""

import json
import runpy
import sys
from collections import Counter
from pathlib import Path

ROOT = Path("docs/verification/civic")
PLAN = json.loads((ROOT / "plan.json").read_text())
SUPPLEMENT = json.loads((ROOT / "relief.json").read_text())
ARMS = [*PLAN["arms"], SUPPLEMENT["next"]]
assert ARMS == ["base", "civic", "relief"] and SUPPLEMENT["previous"] == "civic"
# Preserve the same per-turn thresholds and denominators as earlier runs.
ref = runpy.run_path("tools/population-balance/report.py")
for key in ("economic", "family", "technical", "months", "turns"):
    assert ref["PLAN"][key] == PLAN[key]
CASES = Path(PLAN["scenarioList"]).read_text().splitlines()
assert CASES == ref["CASES"] and len(set(PLAN["seeds"])) == len(PLAN["seeds"]) >= 2


def read_actions(doc, arm):
    """Strip instrumentation before comparing otherwise identical rows."""
    previous = {}
    sold = set()
    for row in doc["rows"]:
        if arm == "base":
            assert "actions" not in row
            continue
        counters = row.pop("actions")
        assert all(type(n) is int and n >= 0 for n in counters.values())
        if previous:
            assert previous.keys() == counters.keys() and all(counters[k] >= v for k, v in previous.items())
        else:
            assert not any(counters.values())
        assert counters["borrowed"] >= counters["repaid"]
        assert counters["warnings"] >= counters["averted"] + counters["revolts"]
        assert counters["revolts"] == counters["defections"] + counters["suppressed"]
        previous = counters
        for turn, owner, city, amount in row.pop("emergencySales", []):
            assert arm == "relief" and amount == 100 and city and (turn, owner) not in sold
            sold.add((turn, owner))
    return dict(previous, emergencySales=len(sold))


def measure(doc, actions):
    stats = ref["stats"](doc)
    stats["unpaidPct"] = ref["payroll_rate"](doc["rows"])
    stats["goldGap"] = stats["gold"] - stats["gold_paid"]
    stats["grainGap"] = stats["grain"] - stats["grain_paid"]
    stats["finalPopulation"] = ref["world"](doc["rows"][-1])[3]
    stats["startPopulation"] = ref["world"](doc["rows"][0])[3]
    stats["actions"] = actions
    return stats


def pooled(samples, arms):
    result = {}
    for seed in [*PLAN["seeds"], "all"]:
        group = {}
        for arm in arms:
            rows = [r.copy() for r in samples if r["arm"] == arm and (seed == "all" or r["seed"] == seed)]
            if not rows:
                continue
            actions = Counter()
            for row in rows:
                actions.update(row.pop("actions"))
            total = ref["totals"](rows)
            total.update(actions=dict(sorted(actions.items())))
            total["debt"] = actions["borrowed"] - actions["repaid"]
            group[arm] = total
        if group:
            result[str(seed)] = group
    return result


def collect(mode, dst, arms):
    observer = mode == "observer"
    stage = 24 if observer else "active"
    count = PLAN["turns" if observer else "months"]
    samples, pairs, stops, revisions, sale = [], [], [], [], []
    compare = ref["economic_pair" if observer else "family_pair"]
    for case in CASES:
        for seed in PLAN["seeds"]:
            docs, actions = {}, {}
            key = dict(case=case, seed=seed)
            for arm in arms:
                path = ROOT / "raw" / arm / mode / str(seed) / str(stage) / (case + ".json.gz")
                doc, stop = ref["read"](path, case, seed, stage, count)
                if stop:
                    stops.append(dict(**key, arm=arm, reason=stop))
                    continue
                actions[arm] = read_actions(doc, arm)
                docs[arm] = doc
            if len(docs) != len(arms):
                continue
            base, first, final = docs["base"], docs["civic"], docs[arms[-1]]
            assert base["rows"][0] == first["rows"][0] == final["rows"][0]
            actions["base"] = dict.fromkeys(actions["civic"], 0)
            for arm, doc in docs.items():
                samples.append(dict(**key, arm=arm, **measure(doc, actions[arm])))
            pairs.append(dict(**key, **compare(base, first)))
            if "relief" in docs:
                sale.append(dict(**key, **compare(base, final)))
                revisions.append(dict(**key, **compare(first, final)))

    def verdict(rows):
        return dict(
            failures=dict(Counter(k for row in rows for k in row["fail"].split(",") if k)),
            failedPairs=sum(bool(r["fail"]) for r in rows),
        )

    result = dict(
        matched=len(pairs),
        unpaired=len(CASES) * len(PLAN["seeds"]) - len(pairs),
        stops=stops,
        **verdict(pairs),
        cohorts=pooled(samples, arms),
    )
    result["passed"] = bool(pairs) and not (result["failedPairs"] or result["unpaired"])
    if revisions:
        for tag, rows in (("sale", sale), ("revision", revisions)):
            result[tag] = verdict(rows)
            ref["write_csv"](dst / (mode + "-" + tag + ".csv"), rows)
    ref["write_csv"](dst / (mode + "-pairs.csv"), pairs)
    census = []
    for row in samples:
        counters = row.pop("actions")
        census.append(dict(**row, **counters))
    ref["write_csv"](dst / (mode + "-runs.csv"), census)
    return result


if __name__ == "__main__":
    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT
    arms = PLAN["arms"] if sys.argv[2:] == ["interim"] and dest != ROOT else ARMS
    dest.mkdir(exist_ok=True, parents=True)
    report = {mode: collect(mode, dest, arms) for mode in ("panel", "observer")}
    (dest / "summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    )
    for mode, data in report.items():
        print(mode, data["matched"], "pairs", data["unpaired"], "unpaired", data["failures"])
        for seed, group in data["cohorts"].items():
            print(
                seed,
                " · ".join(
                    f"{arm}: {t['unpaid']}/{t['persons']} = {t['unpaidPct']:.4f}%, peak {t['peak']}, waiting {t['maxWaiting']}"
                    for arm, t in group.items()
                ),
            )
    if any(r["unpaired"] for r in report.values()) and dest == ROOT:
        raise SystemExit("Official report contains incomplete pairs")

    if arms == ARMS and all(not r["unpaired"] for r in report.values()):
        from tables import render

        render(dest)
