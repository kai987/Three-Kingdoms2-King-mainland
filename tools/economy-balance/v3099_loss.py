"""Screen actual local purchases and physical city shipments following defections, including non-scheduler orders."""

import argparse, sys
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
from common import to_json
from remake import facilities, logistics
from v3081_observe import engine
from v3086_results import read
from v308_pairs import write
from v3097_inputs import world
from v3099_history import SPEC
from v3099_run import Study, state_facts


def origin():
    stack = []
    demand = None
    frame = sys._getframe(2)
    while frame:
        if frame.f_globals.get("__name__", "").startswith("remake."):
            name = frame.f_code.co_name
            stack.append(name)
            if name == "_commit":
                row = frame.f_locals.get("row")
                if hasattr(row, "demand"):
                    d = row.demand
                    demand = dict(
                        purpose=d.kind,
                        episode=d.episode,
                        created=d.created,
                        deadline=d.original_deadline,
                        channel=row.channel,
                        gold=d.gold,
                    )
        frame = frame.f_back
    return stack, demand


def audit(root, group):
    folder = root / group / "control"
    run = read(folder / "run.json")
    fixed = group.startswith("fixed-")
    lane = group.removeprefix("fixed-")
    source = (
        root / "history" / lane / "turn-39.json.gz"
        if fixed
        else folder / "opening.json.gz"
    )
    g = engine(run["scenario"])
    g.load_save(read(source), 0)
    m = Study(g, "control", fixed, "wudu")
    rows = []

    def check(s, key):
        if key not in s.cities:
            return None
        loss = m.losses.get((s.cities[key].owner, key))
        if not loss or s.turn - loss["turn"] >= SPEC["watch"]:
            return None
        facts = state_facts(g, s, key)
        stack, d = origin()
        reason = (
            "other_or_unverified_purpose"
            if not d or d["purpose"] != "city" or d["gold"]
            else (
                "different_meal_or_new_order"
                if d["created"] > loss["turn"] or d["deadline"] not in loss["removed"]
                else (
                    "outstanding_meal_or_wages"
                    if any(
                        x["missing"] or x["wage_paid"] < x["wages"]
                        for x in facts["meals"]
                    )
                    else (
                        "unfunded_commitment"
                        if facts["stock"] < facts["committed"]
                        else "obsolete_old_order"
                    )
                )
            )
        )
        return dict(
            turn=s.turn,
            city=key,
            owner=s.cities[key].owner,
            loss=loss,
            decision=reason,
            service=stack[:10],
            demand=d,
            before=facts,
        )

    buy = facilities._settle_grain_trade

    def trade(game, s, c, actor, direction, batches, grain, gold, rate, **kw):
        pre = check(s, c.id) if direction == "buy" else None
        result = buy(game, s, c, actor, direction, batches, grain, gold, rate, **kw)
        if pre:
            rows.append(
                dict(
                    **pre,
                    operation="purchase",
                    source=c.id,
                    grain=grain,
                    gold=gold,
                    officers=[actor],
                    convoy=None
                )
            )
        return result

    dispatch = logistics.dispatch

    def shipment(game, s, payload, owner, **kw):
        pre = (
            check(s, payload["target"])
            if payload["cargo"].get("grain", 0) > 0
            and "target_march" not in payload
            and "target_convoy" not in payload
            else None
        )
        r = dispatch(game, s, payload, owner, **kw)
        if pre:
            rows.append(
                dict(
                    **pre,
                    operation="dispatch",
                    source=payload["source"],
                    grain=r["initial_cargo"]["grain"],
                    gold=r["initial_cargo"]["gold"],
                    officers=list(r["officers"]),
                    convoy=r["id"]
                )
            )
        return r

    with ExitStack() as st:
        m.install(st)
        st.enter_context(patch.object(facilities, "_settle_grain_trade", trade))
        st.enter_context(patch.object(logistics, "dispatch", shipment))
        for r in run["worlds"]:
            g.command("observe_turn", {}, g.revision)
            assert world(g) == r
    out = root / "loss-payments"
    out.mkdir(exist_ok=True)
    write(out / (group + ".json.gz"), rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("group")
    a = p.parse_args()
    audit(a.root, a.group)
