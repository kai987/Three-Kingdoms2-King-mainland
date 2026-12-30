"""Test every arithmetic crossover by replaying the actual original order and the real alternative."""

import argparse
from pathlib import Path
from common import to_json
from v3086_results import read
from v3095_run import run


def audit(root, out):
    paired = []
    for group in ("screen", "holdout"):
        for d in sorted((root / group).iterdir()):
            base = d / "normal"
            info = read(base / "run.json")
            orders = read(base / "orders.json.gz")
            for m in info["matches"]:
                city = m["city"]
                t = m["turn"]
                scenario = d.name[:6]
                for i in m["indices"]:
                    # A single triggered proposal is deferred; later allocation uses actual rules.
                    # A different later decision is an outcome of that intervention.
                    name = f"{d.name}-{city}-{t}-{i}"
                    folder = root / "attribution" / name
                    original = base / f"before-{t}.json.gz"
                    for mode in ("normal", "suppress", "defer", "buy"):
                        run(
                            original,
                            scenario,
                            t + 1,
                            mode,
                            folder / mode,
                            forced=(city, t, i),
                            reference=info["worlds"] if mode == "normal" else [],
                            saves=True,
                        )
                    src = next(
                        x
                        for x in orders
                        if (x["turn"], x["city"], x["index"]) == (t, city, i)
                    )
                    primary_world = None
                    arms = {}
                    for mode in ("normal", "suppress", "defer", "buy"):
                        stream = read(folder / mode / "orders.json.gz")
                        dec = next(
                            x
                            for x in stream
                            if (x["turn"], x["city"], x["index"]) == (t, city, i)
                        )
                        if primary_world is None:
                            primary_world = dec["world"]
                        assert (
                            dec["world"] == primary_world and dec["rng"] == src["rng"]
                        )
                        ev = read(folder / mode / "events.json.gz")
                        (meal,) = [
                            r
                            for r in ev
                            if r["event"] == "meal"
                            and (r["event_turn"], r["city"]) == (t, city)
                        ]
                        arms[mode] = dict(
                            action=dec["outcome"],
                            visible_risk=dec["risk"],
                            stock=meal["grain_before_settlement"],
                            population=meal["population"],
                            due=meal["required_grain"],
                            paid=meal["paid_grain"],
                            unpaid=meal["missing_grain"],
                        )
                    assert arms["normal"]["unpaid"] == m["unpaid"]
                    row = dict(
                        source_group=group,
                        scenario=scenario,
                        seed=d.name,
                        city=city,
                        turn=t,
                        index=i,
                        original=m,
                        world=primary_world,
                        checkpoint=str(original.relative_to(root)),
                        arms=arms,
                        confirmed=bool(
                            m["continuous_population"]
                            and m["same_owner"]
                            and not arms["suppress"]["unpaid"]
                        ),
                    )
                    to_json(folder / "metadata.json", row)
                    paired.append(row)
    to_json(out, paired)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    audit(a.root, a.out)
