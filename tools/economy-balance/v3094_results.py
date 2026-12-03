"""Replay audit: dated city invoices, settled shipments, matched military orders and source provenance."""

import argparse
import csv
from collections import Counter, defaultdict
from pathlib import Path
from common import to_csv, to_json
from v3086_results import read
from v3093_results import analyze as previous_tables
from v3094_replay import SPEC


def city_bills(events):
    return {
        (r["city"], r["settlement_tick"]): r for r in events if r["event"] == "city"
    }


def returns(events):
    """Use the original order and original personnel and strength. Identity numbers alone may diverge."""
    orders = {}
    finished = defaultdict(list)
    ordered_home = set()
    for r in events:
        if r["event"] != "move":
            continue
        ident = r["unit_id"]
        if r["action"] in ("departed", "battle_return_departed"):
            orders[ident] = (
                r["owner"],
                r["birth_turn"],
                r["journey_source"],
                r["original_target"],
                r["action"],
                tuple((p["id"], p["troops"]) for p in r["people"]),
            )
        if r["action"] in ("return_successor", "battle_return_departed"):
            ordered_home.add(ident)
        if (
            r["action"] in ("retreat_received", "city_received")
            and ident in ordered_home
            and ident in orders
        ):
            finished[orders[ident]].append(
                (r["event_turn"], r["city"], sum(p["troops"] for p in r["people"]))
            )
    return finished


def quote_checks(case, mode, offers, events):
    bills = city_bills(events)
    line_positions = {
        (r["city"], r["settlement_tick"]): i
        for i, r in enumerate(events)
        if r["event"] == "city"
    }
    grant_positions = {
        (r["id"], r["tick"], r["city"]): i
        for i, r in enumerate(events)
        if r["event"] == "grant"
    }
    receipts = defaultdict(list)
    for i, r in enumerate(events):
        if r["event"] == "city_delivery":
            receipts[r["channel"], r["id"], r["owner"], r["city"]].append((i, r))
    for o in offers:
        if not o["paid"] and case not in {c["name"] for c in SPEC["fixed"]}:
            continue
        s = o["store"]
        b = o["two_meals"]
        city = o["city"]
        for j, m in enumerate(b["meals"], 1):
            key = (city, m["tick"])
            real = bills.get(key)
            credits = [r for r in b["receipts"] if r["credit"] and r["period"] <= j]
            audited = []
            for r in credits:
                after = grant_positions.get((o["unit"], o["tick"], city))
                before = line_positions.get(key)
                known = after is not None and before is not None
                settled = (
                    sum(
                        d["net"]
                        for i, d in receipts[r["channel"], r["id"], o["owner"], city]
                        if known and after < i < before
                    )
                    if known
                    else None
                )
                audited.append(
                    dict(
                        channel=r["channel"],
                        id=r["id"],
                        forecast=r["credit"],
                        arrived=settled,
                    )
                )
            yield dict(
                case=case,
                mode=mode,
                unit=o["unit"],
                city=city,
                tick=o["tick"],
                role=o["role"],
                restoration=o["restoration"],
                requested=o.get("requested"),
                paid=o["paid"],
                stock=s["stock"],
                own_claim=s["own_claim"],
                other_claims=s["other_staging"] + s["other_contracts"],
                one_free=s["one_meal_free"],
                two_free=s["two_meal_free"],
                required_floor=b["required"],
                period=j,
                bill_tick=m["tick"],
                stationed=m["stationed"],
                incoming=m["incoming"],
                reserves=m["reserves"],
                population=m["population"],
                food=m["food"],
                wages=m["wages"],
                prospective_harvest=m["projected_harvest"],
                credited=sum(r["credit"] for r in credits),
                receipt_audit=audited,
                actual_owner=real["owner"] if real else None,
                actual_due=real["required_grain"] if real else None,
                actual_paid=real["paid_grain"] if real else None,
                actual_missing=real["missing_grain"] if real else None,
                after=real["grain_after_settlement"] if real else None,
            )


def analyze(root, parent, out):
    previous_tables(root, out, spec=SPEC)
    payment = []
    pairs = []
    matched = []
    per_city = []
    original = []
    groups = [("fixed", c["name"]) for c in SPEC["fixed"]] + [
        ("holdouts", d.name) for d in sorted((root / "holdouts").iterdir())
    ]
    for kind, case in groups:
        folder = root / kind / case
        control = read(folder / "normal/events.json.gz")
        old = city_bills(control)
        old_returns = returns(control)
        for mode in SPEC["modes"]:
            p = folder / mode
            events = read(p / "events.json.gz")
            payment.extend(quote_checks(case, mode, read(p / "offers.json.gz"), events))
            actual = city_bills(events)
            counts = Counter()
            for key in sorted(old.keys() | actual.keys()):
                a, b = old.get(key), actual.get(key)
                comparable = (
                    a is not None and b is not None and a["owner"] == b["owner"]
                )
                if comparable:
                    if b["missing_grain"] > a["missing_grain"]:
                        reason = "new" if not a["missing_grain"] else "worse"
                    elif b["missing_grain"] < a["missing_grain"]:
                        reason = "improved"
                    else:
                        reason = "equal"
                else:
                    reason = "owner_changed" if a and b else "not_in_both"
                counts[reason] += 1
                if reason in ("new", "worse", "improved") or (
                    not comparable
                    and ((a and a["missing_grain"]) or (b and b["missing_grain"]))
                ):
                    per_city.append(
                        dict(
                            case=case,
                            mode=mode,
                            city=key[0],
                            bill_tick=key[1],
                            status=reason,
                            control_owner=a["owner"] if a else None,
                            actual_owner=b["owner"] if b else None,
                            control_due=a["required_grain"] if a else None,
                            actual_due=b["required_grain"] if b else None,
                            control_unpaid=a["missing_grain"] if a else None,
                            actual_unpaid=b["missing_grain"] if b else None,
                        )
                    )
            cur_returns = returns(events)
            paired = late = early = same = 0
            for k in sorted(old_returns.keys() & cur_returns.keys()):
                if len(old_returns[k]) != 1 or len(cur_returns[k]) != 1:
                    continue
                (a,) = old_returns[k]
                (b,) = cur_returns[k]
                if a[1] != b[1]:
                    continue
                paired += 1
                late += b[0] > a[0]
                early += b[0] < a[0]
                same += a[0] == b[0]
                matched.append(
                    dict(
                        case=case,
                        mode=mode,
                        owner=k[0],
                        order_turn=k[1],
                        source=k[2],
                        target=k[3],
                        crew=k[5],
                        receipt_city=b[1],
                        old_turn=a[0],
                        turn=b[0],
                        old_troops=a[2],
                        troops=b[2],
                    )
                )
            pairs.append(
                dict(
                    case=case,
                    mode=mode,
                    matched_bills=sum(
                        counts[k] for k in ("new", "worse", "improved", "equal")
                    ),
                    new=counts["new"],
                    worse=counts["worse"],
                    improved=counts["improved"],
                    owner_changed=counts["owner_changed"],
                    unpaired_bills=counts["not_in_both"],
                    paired_returns=paired,
                    early_returns=early,
                    late_returns=late,
                    same_returns=same,
                    unmatched_control_returns=sum(map(len, old_returns.values()))
                    - paired,
                    unmatched_trial_returns=sum(map(len, cur_returns.values()))
                    - paired,
                )
            )
            if kind == "fixed" and mode != "two":
                pp = (
                    parent
                    / "raw/final/fixed"
                    / case
                    / ("normal" if mode == "normal" else "protected-early")
                )
                assert read(pp / "run.json")["worlds"] == read(p / "run.json")["worlds"]
                prev = read(pp / "events.json.gz")
                same_events = [r for r in events if r["event"] != "city_delivery"]
                assert prev == same_events
                original.append(
                    dict(
                        case=case,
                        mode=mode,
                        events=len(prev),
                        daily_meals=sum(r["event"] == "meal" for r in prev),
                    )
                )
    to_csv(out / "two-meal-budgets.csv", payment)
    to_csv(out / "city-and-return-comparison.csv", pairs)
    to_csv(out / "city-bill-differences.csv", per_city)
    to_csv(out / "matched-return-timing.csv", matched)
    to_json(out / "original-replay-verification.json", original)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("raw", type=Path)
    p.add_argument("v3093", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    analyze(a.raw, a.v3093, a.out)
