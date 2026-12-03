"""Recompute physical cargo, escort expenses, matched meals and Liucheng's warehouse bridge."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from common import to_csv, to_json
from remake.logistics import valid_grain_receipt
from v3086_results import read
from v3096_results import outcome
from v3097_inputs import CASE, SPEC


def subset(events, kind, **terms):
    return [
        r
        for r in events
        if r["event"] == kind and all(r.get(k) == v for k, v in terms.items())
    ]


def single(rows):
    (result,) = rows
    return result


def account_shipment(events, order, tag, tables):
    number = order["convoy"]
    receipts = subset(events, "manifest", id=number)
    departures = [r for r in receipts if r["action"] == "transport_departed"]
    departed = single(departures)
    closed = [
        r for r in receipts if r["action"] == "transport_returned" and not r["active"]
    ]
    end = next(iter(subset(events, "terminal", id=number)), None)
    current = closed[-1] if closed else receipts[-1]
    days = subset(events, "escort_meal", unit_id=number)
    by_leg = Counter()
    for r in days:
        by_leg[r["source"], r["target"]] += r["paid_grain"]
    identity = dict(
        **tag, convoy=number, source=order["source"], destination=order["target"]
    )
    for idx, j in enumerate(current["journeys"]):
        b = j["supply"]
        assert (
            b["loaded"] + b["received"]
            == b["consumed"] + b["remaining"] + b["returned_to_cargo"]
        )
        tables["journeys"].append(
            dict(
                **identity,
                leg=idx + 1,
                origin=j["source"],
                target=j["target"],
                route=j["quote"]["path"],
                troops=j["departure_troops"],
                meal_days=b["elapsed_days"],
                loaded=b["loaded"],
                refills=b["refills"],
                actual_eaten=b["consumed"],
                transferred_to_cargo=b["returned_to_cargo"],
                remaining=b["remaining"],
                hunger_loss=b["lost"],
            )
        )
    external = sum(
        f["grain"]
        for j in current["journeys"]
        for f in j["supply"]["refills"]
        if f["kind"] != "cargo"
    )
    paid = sum(by_leg.values())
    returned = None
    if end:
        assert valid_grain_receipt(end["cargo_receipt"])
        assert end["ration_spent"] == paid
        if closed:
            assert len(closed) == 1
            if end["city"] == order["source"]:
                assert all(i in current["stationed"] for i in end["received_officers"])
            returned = end["rations"]["remaining"]
            cargo = end["cargo_receipt"]
            assert -order["source_grain_delta"] + external == (
                paid
                + returned
                + cargo["cargo_delivered"]
                + cargo["cargo_returned"]
                + cargo["cargo_route_loss"]
                + cargo["cargo_weather_loss"]
                + cargo.get("cargo_waypoint_unloaded", 0)
            )
            for j in current["journeys"]:
                assert by_leg[j["source"], j["target"]] == j["supply"]["consumed"]
    tables["shipments"].append(
        dict(
            **identity,
            turn=order["turn"],
            officer=order["escorts"],
            escort_troops=departed["officers"],
            physical_debit=-order["source_grain_delta"],
            cargo=order["load"],
            initial_bag=order["quoted_rations"],
            external_refill=external,
            actual_paid_through_window=paid,
            received=(
                end["delivered"]["grain"] if end else current["delivered"]["grain"]
            ),
            returned_bag=returned,
            end_tick=end["end_tick"] if end else None,
            actual_officer_days=(
                (end["end_tick"] - (order["turn"] - 1) * 10) * len(order["escorts"])
                if end
                else None
            ),
            dock_turn=current["turn"] if closed else None,
            released_for_reuse=end["reusable_turn"] if end else None,
            route_loss=end["cargo_receipt"]["cargo_route_loss"] if end else None,
            terminal=end["outcome"] if end else None,
            hunger_loss=sum(r["losses"] for r in days),
            command_books=order["books"],
        )
    )


def delivered_lot(events, order, tag, tables):
    target = order["target"]
    arrival = single(
        subset(events, "manifest", id=order["convoy"], action="transport_arrived")
    )
    index = events.index(arrival)
    credit = [
        r
        for r in events[:index]
        if r["event"] == "wallet" and r["field"] == "grain" and r["city"] == target
    ][-1]
    amount = arrival["delivered"]["grain"]
    assert (
        credit["service"] == "remake.logistics._unload"
        and credit["after"] - credit["before"] == amount
    )
    minimum = maximum = amount
    for row in events[index + 1 :]:
        if row["event"] != "wallet" or row["city"] != target or row["field"] != "grain":
            continue
        if row["turn"] * 10 > order["deadline"]:
            break
        spent = max(0, row["before"] - row["after"])
        used_min = max(0, spent - (row["before"] - minimum))
        used_max = min(spent, maximum)
        minimum, maximum = max(0, minimum - spent), min(maximum, row["after"])
        tables["received-lot"].append(
            dict(
                **tag,
                convoy=order["convoy"],
                city=target,
                turn=row["turn"],
                original_delivery=amount,
                service=row["service"],
                before=row["before"],
                after=row["after"],
                possible_use_min=used_min,
                possible_use_max=used_max,
                remaining_min=minimum,
                remaining_max=maximum,
            )
        )


def liucheng(events, tag, tables):
    bill = single(subset(events, "meal", city="liucheng", event_turn=180))
    writes = subset(
        events[: events.index(bill)], "wallet", city="liucheng", field="grain"
    )
    assert (
        writes[-1]["before"] == bill["grain_before_settlement"]
        and writes[-1]["after"] == bill["grain_after_settlement"]
    )
    assert all(a["after"] == b["before"] for a, b in zip(writes, writes[1:]))
    bridge = Counter()
    for row in writes[:-1]:
        bridge[row["service"]] += row["after"] - row["before"]
    assert writes[0]["before"] + sum(bridge.values()) == bill["grain_before_settlement"]
    tables["liucheng"].append(
        dict(
            **tag,
            opening=writes[0]["before"],
            net_by_service=dict(bridge),
            available=bill["grain_before_settlement"],
            due=bill["required_grain"],
            paid=bill["paid_grain"],
            missing=bill["missing_grain"],
            remaining=bill["grain_after_settlement"],
        )
    )
    for i, row in enumerate(writes):
        tables["liucheng-ledger"].append(dict(**tag, sequence=i + 1, **row))
    for row in subset(events, "convoy", action="transport_arrived", target="liucheng"):
        tables["liucheng-inbound"].append(dict(**tag, **row))


def export(root, parent, dest):
    tables = defaultdict(list)
    fixed = root / "fixed"
    refs = {m: read(parent / CASE / m / "run.json") for m in ("plain", "neighbour")}
    history = {}
    boundaries = {}
    prefix = read(fixed / "prefix.json")
    for scenario, seed in [
        SPEC["fixed"],
        *SPEC["holdouts"],
        *SPEC["supplement"]["holdouts"],
    ]:
        is_fixed = seed == SPEC["fixed"][1]
        group = fixed if is_fixed else root / f"{scenario}-{seed}"
        modes = (
            ("00", "10", "11", "01", "L0", "1L")
            if is_fixed
            else ("normal", "neighbour")
        )
        paired = {}
        for mode in modes:
            folder = group / mode
            run = read(folder / "run.json")
            events = read(folder / "events.json.gz")
            tag = dict(scenario=scenario, seed=seed, arm=mode)
            totals = outcome(events)
            convoys = subset(events, "ration", unit="convoy")
            totals["escort_consumption"] = sum(
                r["required"] - r["missing"] for r in convoys
            )
            totals["escort_hunger_losses"] = sum(r["loss"] for r in convoys)
            totals["actual_convoy_departures"] = len(
                subset(events, "convoy", action="transport_departed")
            )
            tables["campaigns"].append(
                dict(**tag, added=len(run["interventions"]), **totals)
            )
            paired[mode] = {
                (r["city"], r["event_turn"]): r for r in subset(events, "meal")
            }
            for order in run["interventions"]:
                account_shipment(events, order, tag, tables)
                if is_fixed:
                    delivered_lot(events, order, tag, tables)
            for offer in subset(events, "escort_offer"):
                for officer in offer["roster"]:
                    tables["escorts"].append(
                        dict(
                            **tag,
                            turn=offer["turn"],
                            source=offer["source"],
                            target=offer["target"],
                            selected=offer["selected"],
                            **officer,
                        )
                    )
            if is_fixed:
                history[mode] = run["worlds"]
                boundaries[mode] = {r["turn"]: r for r in subset(events, "boundary")}
                if mode in ("00", "11"):
                    ref = refs["plain" if mode == "00" else "neighbour"]
                    assert prefix + history[mode] == ref["worlds"]
                    assert run["interventions"] == ref["interventions"]
                liucheng(events, tag, tables)
                for r in subset(events, "meal"):
                    if (
                        r["city"] in ("hanzhong", "baxi", "bajun", "fuling", "liucheng")
                        or r["missing_grain"]
                    ):
                        tables["meals"].append(dict(**tag, **r))
            else:
                assert len(run["worlds"]) == SPEC["turns"]
        control_arm = "00" if is_fixed else "normal"
        for arm in modes:
            for row in read(group / arm / "run.json")["interventions"]:
                control = "10" if is_fixed and row["turn"] == 157 else control_arm
                key = (row["target"], row["deadline"] // 10)
                first = paired[control].get(key)
                second = paired[arm].get(key)
                comparable = bool(
                    first
                    and second
                    and first["owner"] == second["owner"] == row["owner"]
                )
                tables["target-invoices"].append(
                    dict(
                        scenario=scenario,
                        seed=seed,
                        arm=arm,
                        control=control,
                        convoy=row["convoy"],
                        target=key[0],
                        deadline=row["deadline"],
                        matched_owner=comparable,
                        control_invoice=first,
                        dispatch_invoice=second,
                        same_owner_reduction=(
                            first["missing_grain"] - second["missing_grain"]
                            if comparable
                            else None
                        ),
                    )
                )
        if not is_fixed:
            assert (group / "normal/opening.json.gz").read_bytes() == (
                group / "neighbour/opening.json.gz"
            ).read_bytes()
        for left, right in (
            [("00", "10"), ("10", "11"), ("00", "11")]
            if is_fixed
            else [("normal", "neighbour")]
        ):
            a, b = paired[left], paired[right]
            counts = Counter()
            for key in a.keys() | b.keys():
                first, second = a.get(key), b.get(key)
                if not first or not second or first["owner"] != second["owner"]:
                    counts["unpaired"] += 1
                    continue
                counts["matched"] += 1
                counts["new_shortages"] += int(
                    first["missing_grain"] == 0 < second["missing_grain"]
                )
                counts["worse_shortages"] += int(
                    first["missing_grain"] < second["missing_grain"]
                )
                counts["missing_change"] += (
                    second["missing_grain"] - first["missing_grain"]
                )
            tables["paired"].append(
                dict(
                    scenario=scenario,
                    seed=seed,
                    control=left,
                    comparison=right,
                    **{
                        k: counts[k]
                        for k in (
                            "matched",
                            "unpaired",
                            "new_shortages",
                            "worse_shortages",
                            "missing_change",
                        )
                    },
                )
            )
    assert (
        history["L0"] == history["01"] == history["00"]
        and history["1L"] == history["10"]
    )
    for modes, turn in [
        (("00", "10", "11", "01", "L0", "1L"), 152),
        (("10", "11", "1L"), 157),
        (("00", "01", "L0"), 157),
    ]:
        assert all(boundaries[m][turn] == boundaries[modes[0]][turn] for m in modes)
    for key, rows in tables.items():
        to_csv(dest / (key + ".csv"), rows)
    to_json(
        dest / "verified.json",
        dict(
            original_prefix=len(prefix),
            matched_formal=len(history["00"]),
            matched_both=len(history["11"]),
            decision_boundaries=boundaries,
            no_lighter_equal_control=["L0=00", "1L=10"],
            absent_second_offer_without_first=history["01"] == history["00"],
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("root", "parent", "out"):
        p.add_argument(arg, type=Path)
    a = p.parse_args()
    export(a.root, a.parent, a.out)
