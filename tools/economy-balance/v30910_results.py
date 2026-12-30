"""Recalculate signed paired states, coincident daily meal payments, donor costs and real receptions."""

import argparse
from pathlib import Path

from common import to_csv, to_json
from v3086_results import read
from v3098_results import military, compare_missions, meal_pairs
from v30910_history import SPEC


def choose(events, kind, **tests):
    return [
        r
        for r in events
        if r["event"] == kind and all(r[k] == v for k, v in tests.items())
    ]


def meal_key(r):
    u = r["identity"]
    return (
        u["owner"],
        u["born"],
        u["id"],
        u["home"],
        u["goal"],
        tuple(u["people"]),
        u["leg"],
        r["tick"],
        r["last"],
        r["next"],
    )


def windows(rows):
    return [
        r for r in rows if 44 <= r["event_turn"] <= 50 and r["owner"] == "liu_zhang"
    ]


def actual(rows):
    return {
        field: sum(r[field] for r in rows)
        for field in ("required_grain", "paid_grain", "missing_grain", "losses")
    }


def stamp(event):
    return event["city"], event["event_turn"]


def measures(events):
    cities = choose(events, "meal")
    result = dict(
        city_due=sum(x["required_grain"] for x in cities),
        city_missing=sum(x["missing_grain"] for x in cities),
        short_city_turns=sum(bool(x["missing_grain"]) for x in cities),
    )
    for kind in ("march", "convoy"):
        rs = choose(events, "ration", unit=kind)
        for key in ("required", "missing", "loss", "claim", "claim_paid"):
            result[kind + "_" + key] = sum(r[key] for r in rs)
    ms = military(events)
    for kind in ("city_transfer", "battle"):
        group = [r for r in ms if r["kind"] == kind]
        result[kind + "_orders"] = len(group)
        result[kind + "_received"] = sum(r["arrival"] is not None for r in group)
        result[kind + "_timely"] = sum(
            r["arrival"] is not None and r["arrival"] <= r["eta"] for r in group
        )
    books = choose(events, "book")
    result.update(
        books=sum(r["count"] for r in books),
        attacks=sum(r["count"] for r in books if r["kind"] == "depart"),
        transport_books=sum(
            r["count"] for r in books if r["kind"] == "dispatch_transport"
        ),
        purchased_gold=sum(r["gold"] for r in choose(events, "trade", direction="buy")),
    )
    return result


def run(root, out, fixed_only=False):
    results = []
    paired = []
    costs = []
    forces = []
    ledgers = []
    portions = []
    daily = []
    quotes = []
    branch_delta = []
    previous = {
        lane: read(root / "history" / lane / "run.json")
        for lane in ("control", "adjacent")
    }
    input_days = {
        lane: windows(read(root / "history" / lane / "days.json.gz"))
        for lane in previous
    }
    control = actual(input_days["control"])
    diag = actual(input_days["adjacent"])
    assert control["missing_grain"] == 0 and diag["missing_grain"] == 22486
    for t in range(44, 51):
        branch_delta.append(
            dict(
                turn=t,
                official=actual(
                    [r for r in input_days["control"] if r["event_turn"] == t]
                ),
                prior_intervention=actual(
                    [r for r in input_days["adjacent"] if r["event_turn"] == t]
                ),
            )
        )
    standard = root / "fixed-both/normal"
    reference = read(standard / "run.json")
    assert reference["worlds"] == previous["adjacent"]["worlds"][38:80]
    original = windows(read(standard / "days.json.gz"))
    assert {
        (x["unit_id"], x["tick"], x["missing_grain"])
        for x in original
        if x["missing_grain"]
    } == {
        (x["unit_id"], x["tick"], x["missing_grain"])
        for x in input_days["adjacent"]
        if x["missing_grain"]
    }
    for folder in sorted(root.glob("fixed-*/*")):
        group = folder.parent.name
        arm = folder.name
        name = group + "/" + arm
        record = read(folder / "run.json")
        rows = windows(read(folder / "days.json.gz"))
        by = {meal_key(r): r for r in rows}
        assert len(by) == len(rows) and record["opening"] == reference["opening"]
        events = read(folder / "events.json.gz")
        for uid in (189, 190):
            ref = [r for r in original if r["unit_id"] == uid]
            units = [r for r in rows if r["unit_id"] == uid]
            matched_gain = unmatched = 0
            for r in ref:
                q = by.get(meal_key(r))
                gained = (
                    min(r["missing_grain"], max(0, q["paid_grain"] - r["paid_grain"]))
                    if q
                    else 0
                )
                if r["missing_grain"] and not q:
                    unmatched += 1
                matched_gain += gained
                daily.append(
                    dict(
                        case=name,
                        unit=uid,
                        tick=r["tick"],
                        turn=r["event_turn"],
                        last=r["last"],
                        next=r["next"],
                        due=r["required_grain"],
                        paid=r["paid_grain"],
                        missing=r["missing_grain"],
                        paired_due=q["required_grain"] if q else None,
                        paired_paid=q["paid_grain"] if q else None,
                        paired_missing=q["missing_grain"] if q else None,
                        newly_paid_on_time=gained,
                    )
                )
            sources = [a for a in record["actions"] if a["unit"] == uid]
            receives = [
                r
                for r in choose(events, "movement", unit_id=uid, action="city_received")
                if r["birth_turn"] == 40
            ]
            portions.append(
                dict(
                    case=name,
                    unit=uid,
                    meals=len(units),
                    **actual(units),
                    original_due=actual(ref)["required_grain"],
                    original_missing=actual(ref)["missing_grain"],
                    covered_original=matched_gain,
                    unmatched_original=unmatched,
                    before_meal_payments=sum(a.get("amount", 0) for a in sources),
                    received_at_goal=any(r["city"] == "xincheng" for r in receives),
                    receipts=[
                        dict(
                            city=r["city"],
                            turn=r["event_turn"],
                            tick=r["tick"],
                            bag=r["stored_grain"],
                            troops=sum(p["troops"] for p in r["people"]),
                        )
                        for r in receives
                    ],
                )
            )
        for q in read(folder / "offers.json.gz"):
            if arm == "neighbour":
                quotes.append(
                    dict(
                        case=name,
                        turn=q["turn"],
                        phase=q["phase"],
                        books=q["books"],
                        needs=q["demands"],
                        windows=q["windows"],
                        rejections=q["blockers"],
                        offers=q["offers"],
                    )
                )
    groups = [
        (
            "fixed",
            standard,
            [f for f in sorted(root.glob("fixed-*/*")) if f != standard],
        )
    ]
    if not fixed_only:
        for sc, seed in SPEC["holdouts"]:
            group = f"{sc}-{seed}"
            groups.append(
                (
                    group,
                    root / group / "normal",
                    [root / group / a for a in ("node", "neighbour")],
                )
            )
    for group, normal, rest in groups:
        ref = read(normal / "run.json")
        ev0 = read(normal / "events.json.gz")
        a = {stamp(r): r for r in choose(ev0, "meal")}
        expected = 42 if group == "fixed" else SPEC["turns"]
        assert len(ref["worlds"]) == expected
        for folder in [normal, *rest]:
            rec = read(folder / "run.json")
            events = read(folder / "events.json.gz")
            name = folder.relative_to(root).as_posix()
            assert rec["opening"] == ref["opening"] and len(rec["worlds"]) == expected
            if not rec["actions"]:
                assert rec["worlds"] == ref["worlds"], name
            results.append(dict(case=name, turns=expected, **measures(events)))
            b = {stamp(r): r for r in choose(events, "meal")}
            paired.append(
                dict(
                    case=name,
                    **meal_pairs(a, b),
                    same_final_world=ref["worlds"][-1] == rec["worlds"][-1],
                )
            )
            for r in compare_missions(military(ev0), military(events)):
                forces.append(dict(case=name, **r))
            for action in rec["actions"]:
                city = action["source"]
                if action["channel"] == "node":
                    idx = next(
                        i
                        for i, r in enumerate(events)
                        if r["event"] == "node_payment" and r["unit"] == action["unit"]
                    )
                else:
                    idx = next(
                        i
                        for i, r in enumerate(events)
                        if r["event"] == "intervention"
                        and r.get("convoy") == action["convoy"]
                    )
                nxt = next(
                    (
                        r
                        for r in events[idx + 1 :]
                        if r["event"] == "meal" and r["city"] == city
                    ),
                    None,
                )
                old = a.get(stamp(nxt)) if nxt else None
                assert (
                    nxt is None
                    or nxt["paid_grain"] + nxt["missing_grain"] == nxt["required_grain"]
                )
                hand = (
                    choose(
                        events, "handoff", convoy=action["convoy"], army=action["unit"]
                    )
                    if "convoy" in action
                    else []
                )
                terminal = (
                    choose(events, "terminal", id=action["convoy"])
                    if "convoy" in action
                    else []
                )
                days = (
                    0
                    if action["channel"] == "node"
                    else (
                        (terminal[0]["end_tick"] - (action["turn"] - 1) * 10)
                        * len(action["escorts"])
                        if terminal
                        else None
                    )
                )
                costs.append(
                    dict(
                        case=name,
                        unit=action["unit"],
                        source=city,
                        action=action,
                        first_donor_meal=nxt,
                        control_donor_meal=old,
                        donor_same_owner=old["owner"] == nxt["owner"]
                        if old and nxt
                        else None,
                        actual_handoffs=hand,
                        terminal=terminal,
                        closed_escort_days=days,
                    )
                )
                for key, meal in b.items():
                    if key[0] == city and key[1] >= action["turn"] and key in a:
                        ledgers.append(
                            dict(
                                case=name,
                                city=city,
                                turn=key[1],
                                owner=meal["owner"],
                                ref_owner=a[key]["owner"],
                                due=meal["required_grain"],
                                paid=meal["paid_grain"],
                                missing=meal["missing_grain"],
                                ref_due=a[key]["required_grain"],
                                ref_missing=a[key]["missing_grain"],
                            )
                        )
    out.mkdir(parents=True, exist_ok=True)
    for file, rs in (
        ("campaign-outcomes", results),
        ("paired-city-meals", paired),
        ("reinforcement-comparison", forces),
        ("actual-source-and-handoff", costs),
        ("donor-meals", ledgers),
        ("matched-first-window", portions),
        ("original-day-payment", daily),
        ("neighbour-quotes", quotes),
        ("prior-worlds-window", branch_delta),
    ):
        to_csv(out / (file + ".csv"), rs)
    witness = next(r for r in input_days["adjacent"] if r["missing_grain"])
    assert (
        witness["unit_id"],
        witness["tick"],
        witness["paid_grain"],
        witness["required_grain"],
    ) == (189, 435, 216, 340)
    joint = [r for r in portions if r["case"] == "fixed-both/node"]
    baseline = [r for r in portions if r["case"] == "fixed-both/normal"]
    assert sum(r["missing_grain"] for r in baseline) == diag["missing_grain"]
    gross = sum(r["covered_original"] for r in joint)
    net = diag["missing_grain"] - sum(r["missing_grain"] for r in joint)
    missed = sum(r["unmatched_original"] for r in joint)
    assert missed == 0
    assert all(
        r["required_grain"] == r["paid_grain"] + r["missing_grain"] for r in portions
    )
    assert all(r["covered_original"] <= r["original_missing"] for r in portions)
    to_json(
        out / "fixed-stage.json",
        dict(
            original_turns_verified_per_arm=80,
            same_state_turns_verified=42,
            first_unpaid_meal=witness,
            original_unpaid=diag["missing_grain"],
            observed_added_payments=gross,
            original_unpaid_without_verified_extra_payment=diag["missing_grain"]
            - gross,
            net_unpaid_reduction=net,
            matched_without_receipt=missed,
            fixed_arms=sorted({r["case"] for r in portions}),
            additional_node_withdrawal=sum(r["before_meal_payments"] for r in joint),
            change_in_live_soldier_demand=sum(r["required_grain"] for r in joint)
            - sum(r["required_grain"] for r in baseline),
            window_hunger_losses_prevented=sum(r["losses"] for r in baseline)
            - sum(r["losses"] for r in joint),
        ),
    )
    return results, portions, costs


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--fixed-only", action="store_true")
    a = p.parse_args()
    run(a.root, a.out, a.fixed_only)
