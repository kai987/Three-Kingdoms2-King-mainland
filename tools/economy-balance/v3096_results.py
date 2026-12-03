"""Recompute real settlement outcomes, purchase attribution and donor incidence from archived ledgers."""

import argparse, csv
from collections import Counter, defaultdict
from pathlib import Path
from common import to_csv, to_json
from remake.campaign import verified_save_content
from v3086_results import read
from v3096_inputs import SPEC


def streak(meals):
    previous = {}
    longest = 0
    for r in meals:
        key = r["city"], r["owner"]
        turn = r["event_turn"]
        t, n = previous.get(key, (-2, 0))
        current = ((n if t == turn - 1 else 0) + 1) if r["missing_grain"] else 0
        previous[key] = turn, current
        longest = max(longest, current)
    return longest


def outcome(events, selection=None):
    def allowed(r):
        return selection is None or r.get("city") in selection

    meals = [r for r in events if r["event"] == "meal" and allowed(r)]
    trades = [
        r
        for r in events
        if r["event"] == "trade" and r["direction"] == "buy" and allowed(r)
    ]
    books = [r for r in events if r["event"] == "book" and allowed(r)]
    wages = [r for r in events if r["event"] == "payroll" and allowed(r)]
    military = [r for r in events if r["event"] == "ration" and r["unit"] == "march"]
    return dict(
        city_due=sum(r["required_grain"] for r in meals),
        city_paid=sum(r["paid_grain"] for r in meals),
        city_missing=sum(r["missing_grain"] for r in meals),
        shortage_turns=sum(bool(r["missing_grain"]) for r in meals),
        longest=streak(meals),
        buy_gold=sum(r["gold"] for r in trades),
        bought=sum(r["grain"] for r in trades),
        books=sum(r["count"] for r in books),
        buy_books=sum(r["count"] for r in books if r["kind"] == "trade_grain"),
        transport_books=sum(
            r["count"] for r in books if r["kind"] == "dispatch_transport"
        ),
        payroll_gold_due=sum(r["gold"] for r in wages),
        payroll_gold_missing=sum(r["gold"] - r["gold_paid"] for r in wages),
        payroll_grain_missing=sum(r["grain"] - r["grain_paid"] for r in wages),
        military_claim=sum(r["claim"] for r in military),
        unpaid_claim=sum(r["claim"] - r["claim_paid"] for r in military),
        army_missing=sum(r["missing"] for r in military),
        hunger_losses=sum(r["loss"] for r in military),
        attacks=sum(r["count"] for r in books if r["kind"] == "depart"),
    )


def inventory_range(events, city, turn, grain):
    """Exact stock path, marginal bounds for a fungible lot. Marginal maxima cannot be added."""
    ledger = [
        r
        for r in events
        if r["event"] == "wallet" and r["city"] == city and r["field"] == "grain"
    ]
    (start,) = [
        i
        for i, r in enumerate(ledger)
        if r["turn"] == turn
        and r["details"].get("direction") == "buy"
        and r["details"]["grain"] == grain
    ]
    pre = ledger[start]["before"]
    tag_min = tag_max = grain
    rows = []
    for r in ledger[start + 1 :]:
        spent = max(0, r["before"] - r["after"])
        lower = max(0, spent - (r["before"] - tag_min))
        upper = min(spent, tag_max)
        tag_min = max(0, tag_min - spent)
        tag_max = min(tag_max, r["after"])
        rows.append(
            dict(
                turn=r["turn"],
                service=r["service"],
                details=r["details"],
                before=r["before"],
                after=r["after"],
                spent=spent,
                purchased_component_min=lower,
                purchased_component_max=upper,
                purchased_left_min=tag_min,
                purchased_left_max=tag_max,
            )
        )
        if tag_max == 0:
            break
    assert rows and tag_max == 0
    return dict(
        city=city,
        turn=turn,
        old_stock=pre,
        purchase=grain,
        closing_stock=rows[-1]["after"],
        uses=rows,
    )


def export(root, out, parent):
    out.mkdir(parents=True, exist_ok=True)
    tables = defaultdict(list)
    verified = []
    opportunities = []

    def add(t, key, **v):
        tables[t].append(dict(**key, **v))

    for group in ("fixed", "holdout"):
        for case in sorted((root / group).iterdir()):
            normal = case / ("normal" if group == "fixed" else "shadow")
            controls = read(normal / "events.json.gz")
            dates = read(normal / "run.json")["worlds"]
            bills = {
                (r["city"], r["event_turn"]): r
                for r in controls
                if r["event"] == "meal"
            }
            if group == "fixed":
                spec = read(normal / "run.json")["case"]
                city = spec["city"]
                assert read(case / "reference.json") == dates
                loc = f"raw/screen/{spec['scenario']}-{spec['seed']}/normal/events.json.gz"
                orig = read(parent / loc)
                signed = {
                    (r["city"], r["event_turn"]): r
                    for r in orig
                    if r["event"] == "meal"
                    and spec["start"] <= r["event_turn"] <= spec["end"]
                }
                assert signed == bills
                verified.append(
                    dict(
                        case=case.name,
                        complete_worlds=len(dates),
                        matched_original_city_invoices=len(signed),
                    )
                )
            else:
                assert dates == read(case / "plain/run.json")["worlds"]
                verified.append(
                    dict(case=case.name, unobserved_control_states=len(dates))
                )
            base_offers = read(normal / "offers.json.gz")

            def supplying(records):
                first = {}
                for x in records:
                    if (
                        x["event"] == "convoy"
                        and x["action"] == "transport_departed"
                        and x["target_march"] is None
                        and x["grain"] > 0
                    ):
                        identity = x["owner"], x["source"]
                        first.setdefault(identity, x["turn"])
                return first

            control_sources = supplying(controls)
            for p in sorted(case.iterdir()):
                if not (p / "run.json").is_file() or p.name == "plain":
                    continue
                result = read(p / "run.json")
                ev = read(p / "events.json.gz")
                q = read(p / "offers.json.gz")
                key = dict(group=group, case=case.name, mode=p.name)
                scores = outcome(ev)
                assert (
                    scores["city_due"] == scores["city_paid"] + scores["city_missing"]
                )
                if not result["interventions"]:
                    assert result["worlds"] == dates
                add(
                    "campaigns",
                    key,
                    turns=len(result["worlds"]),
                    interventions=len(result["interventions"]),
                    **scores,
                )
                donors = {
                    r["source"]
                    for r in result["interventions"]
                    if r["channel"] == "ordinary"
                }
                if group == "fixed":
                    opening = verified_save_content(read(case / "opening.json.gz"))[
                        "state"
                    ]["cities"][city]
                    terminal = verified_save_content(read(p / "terminal.json.gz"))[
                        "state"
                    ]["cities"][city]
                    balance = {k: opening[k] for k in ("gold", "grain")}
                    for r in ev:
                        if r["event"] == "wallet" and r["city"] == city:
                            k = r["field"]
                            assert balance[k] == r["before"], (case, p, r, balance)
                            balance[k] = r["after"]
                            add(
                                "warehouse",
                                key,
                                **{k: v for k, v in r.items() if k != "event"},
                            )
                    assert balance == {k: terminal[k] for k in balance}
                    add(
                        "fixed-outcomes",
                        key,
                        **{
                            k: v
                            for k, v in outcome(ev, {city}).items()
                            if k
                            not in (
                                "unpaid_claim",
                                "military_claim",
                                "hunger_losses",
                                "army_missing",
                            )
                        },
                    )
                    for r in q:
                        add(
                            "decision-windows",
                            key,
                            **{
                                k: v
                                for k, v in r.items()
                                if k
                                not in (
                                    "source_cities",
                                    "routes",
                                    "convoys",
                                    "cashflow",
                                )
                            },
                            cashflow=r["cashflow"],
                        )
                        if p.name == "normal":
                            for source, record in r["source_cities"].items():
                                add(
                                    "neighbours",
                                    key,
                                    turn=r["turn"],
                                    phase=r["phase"],
                                    side=r["side"],
                                    source=source,
                                    record=record,
                                    routes=[
                                        t for t in r["routes"] if t["source"] == source
                                    ],
                                )
                            for fact in r["convoys"]:
                                receipt = next(
                                    (
                                        x
                                        for x in ev
                                        if x["event"] == "convoy"
                                        and x["id"] == fact["convoy"]
                                        and x["action"] == "transport_arrived"
                                        and x["target"] == city
                                        and x["target_march"] is None
                                    ),
                                    None,
                                )
                                add(
                                    "inbound-receipts",
                                    key,
                                    quote_turn=r["turn"],
                                    phase=r["phase"],
                                    side=r["side"],
                                    convoy=fact["convoy"],
                                    source=fact["source"],
                                    status=fact["status"],
                                    net=fact["net"],
                                    estimated_tick=(r["turn"] - 1 + fact["eta"]) * 10,
                                    receipt_turn=receipt["turn"] if receipt else None,
                                    actual_net=receipt["grain"] if receipt else None,
                                    before_original_meal=(
                                        receipt["tick"] < spec["miss"] * 10
                                    )
                                    if receipt
                                    else None,
                                )
                    if case.name == "lujiang-104" and p.name == "normal":
                        to_json(
                            out / "lujiang-purchase.json",
                            inventory_range(ev, city, 103, 5322),
                        )
                    for r in ev:
                        if r["event"] == "meal" and r["city"] == city:
                            add(
                                "target-meals",
                                key,
                                **{k: v for k, v in r.items() if k != "event"},
                            )
                        if (
                            r["event"] == "scheduler"
                            and p.name == "normal"
                            and r.get("target") == city
                        ):
                            add("scheduler-trace", key, record=r)
                else:
                    for r in q:
                        add("independent-quotes", key, quote=r)
                for r in result["interventions"]:
                    if group == "fixed":
                        original = next(
                            (
                                o
                                for o in base_offers
                                if (o["turn"], o["phase"], o["side"])
                                == (r["turn"], r["phase"], r["side"])
                            ),
                            None,
                        )
                        assert original and original["world"] == r["world"]
                    convoy = [
                        x
                        for x in ev
                        if x["event"] == "convoy" and x["id"] == r.get("convoy")
                    ]
                    add("payments-and-receipts", key, order=r, lifecycle=convoy)
                differences = Counter()
                donor_new = 0
                unpaired = 0
                network_changes = Counter()
                active_sources = supplying(ev)
                seen = set()
                for r in ev:
                    if r["event"] != "meal":
                        continue
                    k = r["city"], r["event_turn"]
                    seen.add(k)
                    old = bills.get(k)
                    if not old or old["owner"] != r["owner"]:
                        unpaired += 1
                        if not r["missing_grain"] and not (
                            old and old["missing_grain"]
                        ):
                            continue
                        status = "unpaired_or_owner_changed"
                    else:
                        if r["missing_grain"] == old["missing_grain"]:
                            continue
                        status = (
                            "new"
                            if not old["missing_grain"]
                            else "worse"
                            if r["missing_grain"] > old["missing_grain"]
                            else "improved"
                        )
                        differences[status] += 1
                        donor_new += status in ("new", "worse") and r["city"] in donors
                    has_supplied = (
                        min(
                            active_sources.get((r["owner"], r["city"]), 10**9),
                            control_sources.get((r["owner"], r["city"]), 10**9),
                        )
                        <= r["event_turn"]
                    )
                    if has_supplied:
                        network_changes[status] += 1
                    add(
                        "city-differences",
                        key,
                        actual_convoy_source=has_supplied,
                        city=r["city"],
                        turn=r["event_turn"],
                        status=status,
                        owner=r["owner"],
                        baseline_owner=old["owner"] if old else None,
                        missing=r["missing_grain"],
                        baseline_missing=old["missing_grain"] if old else None,
                        donor=r["city"] in donors,
                    )
                add(
                    "paired-meals",
                    key,
                    new=int(differences["new"]),
                    worse=int(differences["worse"]),
                    improved=int(differences["improved"]),
                    donor_count=len(donors),
                    donor_new_or_worse=donor_new,
                    all_shipment_source_new=network_changes["new"],
                    all_shipment_source_worse=network_changes["worse"],
                    unpaired=unpaired + len(bills.keys() - seen),
                )
    for name, rows in tables.items():
        to_csv(out / (name + ".csv"), rows)
    to_json(out / "verified-controls.json", verified)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("parent", type=Path)
    a = p.parse_args()
    export(a.root, a.out, a.parent)
