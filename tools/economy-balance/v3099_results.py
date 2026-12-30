"""Independently reconcile Wudu actions, matched decision states, physical warehouses and military effects."""

import argparse, hashlib
from collections import Counter, defaultdict
from pathlib import Path
from common import to_csv, to_json
from remake.campaign import digest, verified_save_content
from v3086_results import read
from v3096_results import outcome
from v3098_results import meals, meal_pairs, military, compare_missions, select
from v3099_history import BASE, SPEC

BILLS = (47, 48, 49, 50, 52, 53, 55, 56)


def first_fork(root):
    hist = root / "history"
    a, b = [read(hist / m / "run.json") for m in SPEC["arms"]]
    same_a, same_b = a["boundaries"][0], b["boundaries"][0]
    assert same_a == same_b and a["worlds"][:26] == b["worlds"][:26]
    x, y = [
        read(hist / m / "actions.json.gz")[same_a["tape_offset"] :]
        for m in SPEC["arms"]
    ]
    i = next(i for i, (u, v) in enumerate(zip(x, y)) if u["choice"] != v["choice"])
    assert i == 0 and y[i]["injected"] and not x[i]["injected"]
    r0, r1 = [
        read(hist / m / "rng.json.gz")[same_a["rng_offset"] :] for m in SPEC["arms"]
    ]
    j = next(
        j
        for j, (u, v) in enumerate(zip(r0, r1))
        if (u["caller"], u["params"]) != (v["caller"], v["params"])
    )
    assert r0[j]["before"] == r1[j]["before"] and r0[j]["after"] == r1[j]["after"]
    assert b["boundaries"][1]["who"]["rng"] == b["boundaries"][2]["who"]["rng"]
    return dict(
        boundary=same_a,
        buy_before=b["boundaries"][1],
        buy_after=b["boundaries"][2],
        first_different_commands=[x[i], y[i]],
        next_formal_actions=[x[i], next(v for v in y if not v["injected"])],
        first_rng_consumer=[r0[j], r1[j]],
        executed_development=next(
            t
            for t in read(hist / "control/decisions.json")
            if t["kind"] == "development"
        ),
    )


def attributable(events, action):
    rows = select(events, "wallet", city=action["target"], field="grain")
    idx = next(
        i
        for i, r in enumerate(rows)
        if r["turn"] == action["turn"]
        and r["details"].get("direction") == "buy"
        and r["details"]["grain"] == action["load"]
    )
    credited = rows[idx]
    assert credited["after"] - credited["before"] == action["load"]
    low = high = action["load"]
    uses = []
    for row in rows[idx + 1 :]:
        cost = max(0, row["before"] - row["after"])
        uses.append(
            dict(
                turn=row["turn"],
                service=row["service"],
                stock=row["before"],
                spend=cost,
                min_use=max(0, cost - (row["before"] - low)),
                max_use=min(cost, high),
            )
        )
        low = max(0, low - cost)
        high = min(high, row["after"])
        if high == 0:
            break
    return dict(credit=credited, remaining_min=low, remaining_max=high, uses=uses)


def export(root, parent, out):
    out.mkdir(parents=True, exist_ok=True)
    tables = defaultdict(list)
    verified = {}
    lots = {}
    sums = dict(
        line.split("  ", 1)[::-1]
        for line in (parent / "SHA256SUMS").read_text().splitlines()
    )
    for lane in SPEC["arms"]:
        signed = parent / BASE / lane
        for name in ("opening.json.gz", "run.json", "events.json.gz"):
            assert (
                hashlib.sha256((signed / name).read_bytes()).hexdigest()
                == sums[f"{BASE}/{lane}/{name}"]
            )
        hist = root / "history" / lane
        h = read(hist / "run.json")
        original = read(signed / "run.json")
        assert (
            h["worlds"] == original["worlds"][:60]
            and h["interventions"] == original["interventions"]
        )
        prior = meals(read(signed / "events.json.gz"))
        a = meals(read(hist / "events.json.gz"))
        assert a == {k: v for k, v in prior.items() if k[1] <= 60}
        verified[lane] = dict(
            world_rng=len(h["worlds"]), meal_invoices=len(a), input=BASE + "/" + lane
        )
        for r in read(hist / "decisions.json"):
            if r["kind"] == "political_attempt":
                tables["political-decisions"].append(dict(lane=lane, **r))
    to_json(out / "first-decision.json", first_fork(root))
    anchor = read(root / "anchor.json")
    assert (
        digest(read(root / "post-accession-state.json.gz"))
        == anchor["in_command_world"]
    )
    assert (
        digest(
            verified_save_content(
                read(root / "fixed-local-front/control/turn-40.json.gz")
            )["state"]
        )
        == anchor["resume_turn"]["world"]
    )
    to_json(out / "post-accession-anchor.json", anchor)
    for group in ["fixed-control", "fixed-local-front"] + [
        f"{s}-{n}" for s, n in SPEC["holdouts"]
    ]:
        fixed = group.startswith("fixed")
        folder = root / group
        expected = (
            {"control", "loss"}
            if group == "fixed-control"
            else (
                {
                    "control",
                    "local",
                    "adjacent",
                    "control-reload",
                    "local-reload",
                    "adjacent-reload",
                }
                if fixed
                else {"control", "loss", "local", "adjacent"}
            )
        )
        assert {p.parent.name for p in folder.glob("*/run.json")} == expected
        loss_pay = read(root / "loss-payments" / (group + ".json.gz"))
        for row in loss_pay:
            tables["loss-payments"].append(dict(group=group, **row))
        decisions = Counter(r["decision"] for r in loss_pay)
        transfers = select(read(folder / "control/events.json.gz"), "transfer")
        tables["loss-summary"].append(
            dict(
                group=group,
                actual_troop_transfers=len(transfers),
                removed_forecast=sum(bool(r["removed"]) for r in transfers),
                removed_installments=sum(len(r["removed"]) for r in transfers),
                purchases=sum(r["operation"] == "purchase" for r in loss_pay),
                shipments=sum(r["operation"] == "dispatch" for r in loss_pay),
                reason_counts=dict(decisions),
                purposes=dict(
                    Counter(
                        (r["demand"] or {}).get("purpose", "unverified")
                        for r in loss_pay
                    )
                ),
            )
        )
        previous_control = None
        for arm in sorted(expected, key=lambda s: (s.endswith("-reload"), s)):
            path = folder / arm
            ctrl = folder / ("control-reload" if arm.endswith("-reload") else "control")
            if ctrl != previous_control:
                previous_control = ctrl
                control = read(ctrl / "run.json")
                ce = read(ctrl / "events.json.gz")
                co = read(ctrl / "offers.json.gz")
                cm = meals(ce)
                control_moves = military(ce)
            h = read(path / "run.json")
            ev = read(path / "events.json.gz")
            off = read(path / "offers.json.gz")
            bm = meals(ev)
            tag = dict(group=group, arm=arm)
            assert h["opening"] == control["opening"] and len(h["actions"]) <= 1
            if fixed:
                lane = group[6:]
                start = h["opening"]["turn"]
                original = read(root / "history" / lane / "run.json")["worlds"]
                assert control["worlds"] == original[start - 1 : 60]
            else:
                assert len(h["worlds"]) == 180
            action = next(iter(h["actions"]), None)
            if not action and not h["omission"]:
                assert h["worlds"] == control["worlds"]
            if action:
                assert (
                    h["worlds"][: action["turn"] - h["opening"]["turn"]]
                    == control["worlds"][: action["turn"] - h["opening"]["turn"]]
                )
                quote = next(
                    r
                    for r in co
                    if r.get("world") == action["world"]
                    and r["city"] == action["target"]
                )
                candidate = next(
                    o
                    for o in quote["available_options"]
                    if (o["channel"], o["source"], o["load"], o["escorts"])
                    == (
                        action["channel"],
                        action["source"],
                        action["load"],
                        action["escorts"],
                    )
                )
                assert (
                    candidate["rations"] == action["quoted_rations"]
                    and candidate["net"] == action["quoted_net"]
                )
                assert not set(quote["protected_officers"]).intersection(
                    action["escorts"]
                )
                assert (
                    action["books"] <= quote["books"] - quote["committed_sortie_books"]
                )
                terminal = next(
                    iter(
                        select(
                            ev,
                            "terminal",
                            id=action.get("convoy"),
                            source=action["source"],
                        )
                    ),
                    None,
                )
                arrival = next(
                    iter(
                        select(
                            ev,
                            "convoy",
                            id=action.get("convoy"),
                            target=action["target"],
                            action="transport_arrived",
                        )
                    ),
                    None,
                )
                local = action["channel"] == "local"
                if terminal:
                    assert terminal["delivered"]["grain"] == (
                        arrival["grain"] if arrival else 0
                    )
                if local:
                    lots[group + "/" + arm] = attributable(ev, action)
                deadline = (action["target"], action["deadline"] // 10)
                tables["payments"].append(
                    dict(
                        **tag,
                        turn=action["turn"],
                        source=action["source"],
                        city=action["target"],
                        channel=action["channel"],
                        physical_debit=action["source_grain_delta"],
                        gold_paid=action["gold_spent"],
                        available_gold=quote["gold"],
                        source_proof=quote["source_cities"].get(action["source"]),
                        available_books=quote["books"]
                        - quote["committed_sortie_books"],
                        books=action["books"],
                        people=action["escorts"],
                        load=action["load"],
                        bag=action["quoted_rations"],
                        credited=(
                            action["load"]
                            if local
                            else arrival["grain"] if arrival else None
                        ),
                        receipt_turn=(
                            action["turn"]
                            if local
                            else arrival["turn"] if arrival else None
                        ),
                        escort_spent=(
                            terminal["ration_spent"]
                            if terminal
                            else 0 if local else None
                        ),
                        officer_days=(
                            (terminal["end_tick"] - 10 * (action["turn"] - 1))
                            * len(action["escorts"])
                            if terminal
                            else 0 if local else None
                        ),
                        returned=terminal["outcome"] if terminal else None,
                        deadline=deadline[1],
                        control_meal=cm.get(deadline),
                        actual_meal=bm.get(deadline),
                        world=action["world"],
                    )
                )
                for role, city in (
                    ("target", action["target"]),
                    ("paying_city", action["source"]),
                ):
                    tables["city-effects"].append(
                        dict(
                            **tag,
                            role=role,
                            city=city,
                            **meal_pairs(cm, bm, city, action["turn"]),
                        )
                    )
            stats = outcome(ev)
            moves = military(ev)
            for kind in ("city_transfer", "battle"):
                rows = [r for r in moves if r["kind"] == kind]
                stats[kind + "_issued"] = len(rows)
                stats[kind + "_received"] = sum(r["arrival"] is not None for r in rows)
                stats[kind + "_on_time"] = sum(
                    r["arrival"] is not None and r["arrival"] <= r["eta"] for r in rows
                )
            tables["campaigns"].append(
                dict(**tag, added=int(bool(action)), omission=h["omission"], **stats)
            )
            tables["paired-meals"].append(dict(**tag, **meal_pairs(cm, bm)))
            for row in compare_missions(control_moves, moves):
                tables["military-pairs"].append(dict(**tag, **row))
            for row in moves:
                tables["military-receipts"].append(dict(**tag, **row))
            for row in select(ev, "wallet"):
                tables["warehouse"].append(dict(**tag, **row))
            for row in select(ev, "transfer"):
                tables["strength-changes"].append(
                    dict(
                        **tag,
                        turn=row["turn"],
                        source=row["source"],
                        target=row["target"],
                        owner=row["owner"],
                        previous=row["old_owner"],
                        officer=row["officer"],
                        name=row["name"],
                        troops=row["troops"],
                        removed_meals=row["removed"],
                        active_before=row["prior"]["active"],
                        after_loss=(
                            row["after_loss"]["active"] if row["after_loss"] else None
                        ),
                        after_gain=row["after_gain"]["active"],
                        before_gaps=[
                            (v["meal_turn"], v["missing"])
                            for v in row["prior"]["meals"]
                            if v["missing"]
                        ],
                        after_loss_gaps=(
                            [
                                (v["meal_turn"], v["missing"])
                                for v in row["after_loss"]["meals"]
                                if v["missing"]
                            ]
                            if row["after_loss"]
                            else None
                        ),
                    )
                )
            for row in select(ev, "loss_quote"):
                tables["loss-review"].append(dict(**tag, **row))
            if fixed:
                for row in select(ev, "meal", city="wudu"):
                    tables["wudu-meals"].append(dict(**tag, **row))
                for row in off:
                    tables["forecasts"].append(
                        dict(
                            **tag,
                            turn=row["turn"],
                            phase=row["phase"],
                            side=row["side"],
                            active=row["active"],
                            city=row["city"],
                            cash=row["gold"],
                            stock=row["grain"],
                            books=row["books"],
                            market=row["market"],
                            market_reason=row["market_reason"],
                            options=row["available_options"],
                            timeline=row["timeline"],
                            sources=row["source_cities"],
                            granary_blockers=row["granary_blockers"],
                            receipts=row["convoys"],
                            eligible=row["eligible"],
                            world=row.get("world"),
                        )
                    )
    to_json(out / "lot-attribution.json", lots)
    to_json(out / "verified-controls.json", verified)
    for key, rows in tables.items():
        to_csv(out / (key + ".csv"), rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("root", "parent", "out"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    export(a.root, a.parent, a.out)
