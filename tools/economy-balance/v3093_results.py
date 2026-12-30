"""Recalculate actual debits, custody, city meals and military outcomes from the archived ledgers."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path
from common import to_csv, to_json
from v3086_results import read
from v3092_inputs import authentic
from v3093_custody import reconcile
from v3093_inputs import SPEC


def city_summary(events):
    sums = defaultdict(Counter)
    for row in events:
        if row["event"] == "city":
            assert row["required_grain"] == row["paid_grain"] + row["missing_grain"]
            account = sums[row["city"]]
            for key in ("required_grain", "paid_grain", "missing_grain"):
                account[key] += row[key]
            account["meals"] += 1
    return sums


def measures(events, run):
    moves = [r for r in events if r["event"] == "move"]
    meals = [r for r in events if r["event"] == "meal"]
    grants = [r for r in events if r["event"] == "grant"]
    for r in grants:
        assert (
            r["paid"]
            == r["stock_before"] - r["stock_after"]
            == r["bag_after"] - r["bag_before"]
            > 0
        )
    returns = {
        r["unit_id"]
        for r in moves
        if r["action"] in ("return_successor", "battle_return_departed")
    }
    arrivals = [
        r for r in moves if r["action"] in ("retreat_received", "city_received")
    ]
    arrivals_home = [r for r in arrivals if r["unit_id"] in returns]
    q = dict(
        turns=len(run["worlds"]),
        battles_at_end=run["battles"],
        battles_settled=sum(r["event"] == "battle" for r in events),
        departures=sum(r["action"] == "departed" for r in moves),
        attacks=sum(
            r["action"] == "departed" and r["mission"]["kind"] == "attack"
            for r in moves
        ),
        reserve_orders=sum(not r["restore"] for r in grants),
        reserve=sum(r["paid"] for r in grants if not r["restore"]),
        restored_ordinary=sum(r["paid"] for r in grants if r["restore"]),
        returned_armies=len(arrivals_home),
        returned_troops=sum(p["troops"] for r in arrivals_home for p in r["people"]),
        received_without_return=sum(r["unit_id"] not in returns for r in arrivals),
        army_due=sum(r["required_grain"] for r in meals),
        army_paid=sum(r["paid_grain"] for r in meals),
        army_missing=sum(r["missing_grain"] for r in meals),
        hunger=sum(r["losses"] for r in meals),
        return_hunger=sum(
            r["losses"] for r in meals if r["unit_status"] == "returning"
        ),
        outward_hunger=sum(
            r["losses"] for r in meals if r["unit_status"] == "outbound"
        ),
        city_due=sum(r["required_grain"] for r in events if r["event"] == "city"),
        city_paid=sum(r["paid_grain"] for r in events if r["event"] == "city"),
        city_missing=sum(r["missing_grain"] for r in events if r["event"] == "city"),
    )
    assert q["army_due"] == q["army_paid"] + q["army_missing"]
    return q


def analyze(root, out, archive=None, fixed_only=False, *, spec=SPEC):
    data = defaultdict(list)
    original_checks = []

    def put(table, key, **row):
        data[table].append(dict(**key, **row))

    groups = [("fixed", c["name"], c) for c in spec["fixed"]]
    if not fixed_only:
        groups.extend(
            ("holdouts", p.name, None)
            for p in sorted((root / "holdouts").iterdir())
            if p.is_dir()
        )
        assert len(groups) == 5
    for kind, name, case in groups:
        folder = root / kind / name
        baseline = read(folder / "normal/events.json.gz")
        norm_offers = read(folder / "normal/offers.json.gz")
        normal_meals = {
            (r["city"], r["settlement_tick"]): r
            for r in baseline
            if r["event"] == "city"
        }
        ref_city = city_summary(baseline)
        normrun = read(folder / "normal/run.json")
        if not case:
            assert normrun["worlds"] == read(folder / "plain/run.json")["worlds"]
        elif archive:
            rel = (
                f"raw/holdouts/{case['scenario']}-{case['seed']}/"
                + ("advance/" if case["lane"] == "advance" else "")
                + "events.json.gz"
            )
            old = authentic(archive, rel)
            old_meals = [
                r
                for r in old
                if r["event"] == "march_meal"
                and r["unit_id"] == case["id"]
                and r["event_turn"] >= case["checkpoint"]
            ]
            new_meals = [
                r
                for r in baseline
                if r["event"] == "meal" and r["unit_id"] == case["id"]
            ]
            assert old_meals and len(old_meals) == len(new_meals)
            for x, y in zip(old_meals, new_meals):
                assert all(x[k] == y[k] for k in x if k != "event")
            (receipt,) = [
                r
                for r in old
                if r["event"] == "march"
                and r["id"] == case["id"]
                and r["action"] in ("city_received", "retreat_received")
            ]
            (actual,) = [
                r
                for r in baseline
                if r["event"] == "move"
                and r["unit_id"] == case["id"]
                and r["action"] in ("city_received", "retreat_received")
            ]
            assert (
                receipt["turn"],
                receipt["troops"],
                receipt["city"],
                receipt["people"],
            ) == (
                actual["event_turn"],
                sum(p["troops"] for p in actual["people"]),
                actual["city"],
                [p["id"] for p in actual["people"]],
            )
            original_checks.append(
                dict(
                    case=name,
                    source=rel,
                    daily_meals=len(new_meals),
                    receipt_turn=receipt["turn"],
                    troops=receipt["troops"],
                )
            )
        for mode in spec["modes"]:
            key = dict(group=kind, case=name, mode=mode)
            path = folder / mode
            ev = baseline if mode == "normal" else read(path / "events.json.gz")
            offers = norm_offers if mode == "normal" else read(path / "offers.json.gz")
            run = read(path / "run.json")
            stats = measures(ev, run)
            donors = {o["city"] for o in offers if o["paid"]}
            cities = city_summary(ev)
            stats["donor_city_missing"] = sum(
                cities[c]["missing_grain"] for c in donors
            )
            stats["same_city_control_missing"] = sum(
                ref_city[c]["missing_grain"] for c in donors
            )
            for c in sorted(cities.keys() | ref_city.keys()):
                put(
                    "city-meals",
                    key,
                    city=c,
                    donated=c in donors,
                    **cities[c],
                    control_unpaid=ref_city[c]["missing_grain"],
                )
            bills = defaultdict(list)
            lifecycle = defaultdict(list)
            for event in ev:
                if event["event"] == "city":
                    bills[event["city"]].append(event)
                elif event["event"] == "staging":
                    key_fields = ("army", "city", "turn", "route_day")
                    lifecycle[tuple(event[k] for k in key_fields)].append(event)
            for o in offers:
                if o["paid"]:
                    store = o["store"]
                    allowance = store["above_promises"] + (
                        store["normal_entitlement"] if o["restoration"] else 0
                    )
                    assert o["paid"] <= min(o["capacity"], allowance)
                    if not o["restoration"]:
                        assert o["paid"] <= o["requested"]
                    later = [
                        r for r in bills[o["city"]] if r["settlement_tick"] >= o["tick"]
                    ]
                    for n, r in enumerate(later[:3], 1):
                        old = normal_meals.get((r["city"], r["settlement_tick"]))
                        put(
                            "donor-next-meals",
                            key,
                            unit=o["unit"],
                            debit_tick=o["tick"],
                            debit=o["paid"],
                            city=r["city"],
                            meal_number=n,
                            tick=r["settlement_tick"],
                            owner=r["owner"],
                            due=r["required_grain"],
                            paid=r["paid_grain"],
                            unpaid=r["missing_grain"],
                            warehouse_before=r["grain_before_settlement"],
                            warehouse_after=r["grain_after_settlement"],
                            control_owner=old["owner"] if old else None,
                            control_due=old["required_grain"] if old else None,
                            control_paid=old["paid_grain"] if old else None,
                            control_unpaid=old["missing_grain"] if old else None,
                        )
                    for claim in o.get("staging_claims", []):
                        trail = lifecycle[
                            tuple(
                                claim[k] for k in ("army", "city", "turn", "route_day")
                            )
                        ]
                        # event_turn has ten-day granularity. Preserve the full raw sequence
                        # without assigning same-turn events an invented day or order.
                        put(
                            "donor-commitments",
                            key,
                            unit=o["unit"],
                            debit_tick=o["tick"],
                            debit=o["paid"],
                            city=o["city"],
                            claim=claim,
                            lifecycle=[
                                dict(
                                    turn=e["event_turn"],
                                    status=e["status"],
                                    reserved=e["reserved"],
                                )
                                for e in trail
                            ],
                        )

                if case or o["paid"]:
                    put(
                        "outward-quotes",
                        key,
                        unit=o["unit"],
                        tick=o["tick"],
                        city=o["city"],
                        role=o["role"],
                        target=o["target"],
                        pivot=o["pivot"],
                        known_owner=o["pivot_owner"],
                        store=o["store"],
                        bag=o["bag"],
                        capacity=o["capacity"],
                        outward=o["outward_cost"],
                        priced_to=o["outward_priced_to"],
                        ordinary=o["ordinary"],
                        rear=o.get("rear"),
                        current=o.get("current"),
                        forecast=o.get("forecast"),
                        requested=o.get("requested"),
                        paid=o["paid"],
                        restoration=o["restoration"],
                        reason=o["reason"],
                        claims=o.get("staging_claims", []),
                    )
            end = (run["worlds"][-1]["turn"] - 1) * 10
            lots = reconcile(ev, end)
            assert len(lots) == stats["reserve_orders"]
            for lot in lots:
                put("reserve-custody", key, **lot)
            stats["reserve_grain_days"] = sum(
                l["march_grain_days"] + l["battle_grain_days"] for l in lots
            )
            for label, pred in [
                ("turned", lambda l: l["turned"] or l["battle_withdrawal"]),
                ("other", lambda l: not (l["turned"] or l["battle_withdrawal"])),
            ]:
                group = [l for l in lots if pred(l)]
                flows = Counter()
                for l in group:
                    flows.update(l["flows"])
                put(
                    "reserve-use",
                    key,
                    cohort=label,
                    lots=len(group),
                    reserved=sum(l["original"] for l in group),
                    march_grain_days=sum(l["march_grain_days"] for l in group),
                    battle_grain_days=sum(l["battle_grain_days"] for l in group),
                    flows=dict(flows),
                )
            asks = [
                r
                for r in ev
                if r["event"] == "meal"
                and r["refill"]
                and r["refill"]["own_reserved_grain"] > 0
            ]
            counters = Counter()
            for r in asks:
                ref = r["refill"]
                claim = min(ref["requested_refill"], ref["own_reserved_grain"])
                short = max(0, claim - ref["actual_received_grain"])
                counters["exercised_requests"] += 1
                counters["claimed"] += claim
                counters["unpaid"] += short
                if short:
                    put(
                        "exercised-claim-deficits",
                        key,
                        unit=r["unit_id"],
                        tick=r["tick"],
                        city=r["current_city"],
                        eligible=claim,
                        unpaid=short,
                    )
            put(
                "military-claims",
                key,
                exercised=counters["exercised_requests"],
                due=counters["claimed"],
                unpaid=counters["unpaid"],
                lifecycle=dict(
                    Counter(r["status"] for r in ev if r["event"] == "staging")
                ),
            )
            if case:
                id = case["id"]
                moves = [r for r in ev if r["event"] == "move" and r["unit_id"] == id]
                (departure,) = [r for r in moves if r["action"] == "departed"]
                (turn,) = [r for r in moves if r["action"] == "return_successor"]
                (receipt,) = [
                    r
                    for r in moves
                    if r["action"] in ("retreat_received", "city_received")
                ]
                first = next((o for o in offers if o["paid"]), None)
                if first:
                    (same,) = [
                        o
                        for o in norm_offers
                        if (o["tick"], o["city"]) == (first["tick"], first["city"])
                    ]
                    assert same["world"] == first["world"]
                assert any(
                    r["people"] == departure["people"]
                    and r["mission"] == departure["mission"]
                    for r in baseline
                    if r["event"] == "move"
                    and r["action"] == "departed"
                    and r["unit_id"] == id
                )
                normal_issues = Counter()
                for r in ev:
                    if (
                        r["event"] == "meal"
                        and r["refill"]
                        and r["unit_status"] == "outbound"
                    ):
                        normal_issues[r["current_city"]] += r["refill"][
                            "actual_received_grain"
                        ]
                border = next(
                    (
                        r
                        for r in ev
                        if r["event"] == "meal"
                        and r["arrival_node"] == turn["city"]
                        and r["unit_status"] == "outbound"
                    ),
                    None,
                )
                put(
                    "fixed-receipts",
                    key,
                    unit=id,
                    crew=departure["people"],
                    target=departure["original_target"],
                    departure_turn=departure["event_turn"],
                    branch_world=first["world"] if first else None,
                    normal_outbound_issues=dict(normal_issues),
                    extra=stats["reserve"],
                    restored=stats["restored_ordinary"],
                    pivot=turn["city"],
                    first_arrival_tick=border["tick"] if border else None,
                    first_arrival_bag=border["remaining_rations"] if border else None,
                    return_order_tick=turn["tick"],
                    return_bag=turn["bag"],
                    home=receipt["city"],
                    received_turn=receipt["event_turn"],
                    received_troops=sum(p["troops"] for p in receipt["people"]),
                    stored=receipt["stored_grain"],
                    hunger=stats["hunger"],
                    donor_unpaid=stats["donor_city_missing"],
                    donor_normal=stats["same_city_control_missing"],
                )
            put("campaigns", key, **stats)
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in data.items():
        to_csv(out / (name + ".csv"), rows)
    if archive:
        to_json(out / "original-verification.json", original_checks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--fixed-only", action="store_true")
    args = parser.parse_args()
    analyze(args.root, args.out, args.archive, args.fixed_only)
