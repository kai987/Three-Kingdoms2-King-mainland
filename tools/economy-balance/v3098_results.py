"""Recompute forecast-to-actual timing, paid meals, donor incidence and physical military receipts."""

import argparse
import hashlib
from collections import Counter, defaultdict
from pathlib import Path

from common import to_csv, to_json
from v3086_results import read
from v3096_results import outcome
from v3098_inputs import SPEC


def select(events, kind, **match):
    return [
        r
        for r in events
        if r["event"] == kind and all(r.get(k) == v for k, v in match.items())
    ]


def meals(events):
    return {(r["city"], r["event_turn"]): r for r in select(events, "meal")}


def military(events):
    moving = select(events, "movement", action="city_received")
    transfers = []
    for r in select(events, "transfer_order"):
        delivered = next(
            (
                p
                for p in moving
                if p["unit_id"] == r["ident"]
                and p["birth_turn"] == r["turn"]
                and p["owner"] == r["owner"]
                and p["city"] == r["target"]
            ),
            None,
        )
        transfers.append(
            dict(
                kind="city_transfer",
                owner=r["owner"],
                source=r["source"],
                target=r["target"],
                sent_turn=r["turn"],
                people=sorted(map(str, r["troops"])),
                sent=sum(r["troops"].values()),
                eta=r["eta"],
                arrival=delivered["event_turn"] if delivered else None,
                received=(
                    sum(p["troops"] for p in delivered["people"]) if delivered else None
                ),
            )
        )
    landed = select(events, "battle_reinforcement", action="received")
    reinforcement = []
    for r in select(events, "battle_reinforcement", action="departed"):
        delivered = next(
            (
                p
                for p in landed
                if (p["fight"], p["owner"], p["city"], p["sent_day"], p["people"])
                == (r["fight"], r["owner"], r["city"], r["sent_day"], r["people"])
            ),
            None,
        )
        reinforcement.append(
            dict(
                kind="battle",
                owner=r["owner"],
                source=r["city"],
                target=r["target"],
                sent_turn=r["turn"],
                people=sorted(map(str, r["people"])),
                sent=r["soldiers"],
                eta=r["expected_day"],
                arrival=delivered["round"] if delivered else None,
                received=delivered["soldiers"] if delivered else None,
            )
        )
    return transfers + reinforcement


def meal_pairs(a, b, city=None, start=0):
    n = Counter()
    for k in a.keys() | b.keys():
        if k[1] < start or city is not None and k[0] != city:
            continue
        x, y = a.get(k), b.get(k)
        if not x or not y or x["owner"] != y["owner"]:
            n["unmatched"] += 1
            continue
        n["matched"] += 1
        n["new"] += int(x["missing_grain"] == 0 < y["missing_grain"])
        n["worse"] += int(y["missing_grain"] > x["missing_grain"])
        for col in ("missing_grain", "required_grain", "paid_grain"):
            n[col] += y[col] - x[col]
    return {
        k: n[k]
        for k in (
            "matched",
            "unmatched",
            "new",
            "worse",
            "required_grain",
            "paid_grain",
            "missing_grain",
        )
    }


def compare_missions(left, right):
    def index(rows):
        ranked = defaultdict(list)
        for r in rows:
            key = (
                r["kind"],
                r["owner"],
                r["sent_turn"],
                r["source"],
                r["target"],
                tuple(r["people"]),
            )
            ranked[key].append(r)
        return ranked

    a, b = index(left), index(right)
    counts = defaultdict(Counter)
    for k in a.keys() | b.keys():
        c = counts[k[0]]
        before, after = a[k], b[k]
        c["control_only"] += max(0, len(before) - len(after))
        c["comparison_only"] += max(0, len(after) - len(before))
        for x, y in zip(before, after):
            c["matched"] += 1
            if x["arrival"] is None:
                c["previously_open_or_unreceived"] += 1
            elif y["arrival"] is None:
                c["receipt_missing_by_end"] += 1
            else:
                c["later"] += int(y["arrival"] > x["arrival"])
                c["fewer_people_delivered"] += int(y["received"] < x["received"])
    return [
        dict(
            kind=k,
            **{
                n: c[n]
                for n in (
                    "matched",
                    "control_only",
                    "comparison_only",
                    "previously_open_or_unreceived",
                    "receipt_missing_by_end",
                    "later",
                    "fewer_people_delivered",
                )
            },
        )
        for k, c in sorted(counts.items())
    ]


def fixed_tables(events, offers, tag, tables):
    receipts = defaultdict(list)
    meal_sequence = {}
    for seq, r in enumerate(events):
        if (
            r["event"] == "convoy"
            and r["action"] == "transport_arrived"
            and r["target"] == "yulin"
        ):
            receipts[r["id"]].append((seq, r))
        elif r["event"] == "meal" and r["city"] == "yulin":
            meal_sequence[r["event_turn"]] = seq
    for entry in select(events, "wallet"):
        tables["warehouse"].append(dict(**tag, **entry))
    for row in offers:
        if (row["phase"], row["side"]) not in (
            ("urgent", "after"),
            ("personnel", "after"),
        ):
            continue
        tables["forecasts"].append(
            dict(
                **tag,
                turn=row["turn"],
                phase=row["phase"],
                city=row["city"],
                stock=row["grain"],
                gold=row["gold"],
                active=row["active"],
                held=row["held_grain"],
                books=row["books"],
                protected_books=row["committed_sortie_books"],
                market=row["market"],
                market_reason=row["market_reason"],
                payable=row["market_payable"],
                cost=row["market_gold"],
                visible_gaps=row["gaps"],
                future_meals=row["timeline"],
                donors=row["source_cities"],
            )
        )
        for fact in row["convoys"]:
            seq, arrival = next(
                (
                    (seq, r)
                    for seq, r in receipts[fact["convoy"]]
                    if r["turn"] >= row["turn"]
                ),
                (None, None),
            )
            for meal_turn in (175, 176, 177, 178):
                if not row["turn"] <= meal_turn < row["turn"] + SPEC["lookahead"]:
                    continue
                before = arrival is not None and seq < meal_sequence[meal_turn]
                tables["inbound"].append(
                    dict(
                        **tag,
                        asof=row["turn"],
                        phase=row["phase"],
                        meal_turn=meal_turn,
                        convoy=fact["convoy"],
                        source=fact["source"],
                        status=fact["status"],
                        quoted_net=fact["net"],
                        warehouse_turn_estimate=row["turn"] + fact["eta"],
                        expected_before=fact["status"] == "reliable"
                        and row["turn"] + fact["eta"] <= meal_turn,
                        actual_turn=arrival["turn"] if arrival else None,
                        actual_unloaded=arrival["grain"] if arrival else None,
                        actual_before=before,
                        actual_credited_before=arrival["grain"] if before else 0,
                    )
                )
    for e in select(events, "meal", city="yulin"):
        tables["yulin-meals"].append(dict(**tag, **e))
    for e in select(events, "persuasion", city="yulin"):
        tables["accessions"].append(dict(**tag, **e))


def export(root, parent, out):
    out.mkdir(parents=True, exist_ok=True)
    tables = defaultdict(list)
    verification = {}
    sums = dict(
        line.split("  ", 1)[::-1]
        for line in (parent / "SHA256SUMS").read_text().splitlines()
    )
    for group in ["fixed-normal", "fixed-neighbour"] + [
        f"{s}-{n}" for s, n in SPEC["holdouts"]
    ]:
        fixed = group.startswith("fixed")
        folder = root / group
        ctrl = folder / "control"
        base = read(ctrl / "run.json")
        base_events = read(ctrl / "events.json.gz")
        a = meals(base_events)
        expected_arms = (
            {"control"}
            if group == "fixed-normal"
            else (
                {
                    "control",
                    "local",
                    "local-167",
                    "ordinary",
                    "adjacent",
                    "adjacent-167",
                }
                if fixed
                else {
                    "control",
                    "local",
                    "ordinary",
                    "adjacent",
                    "local-front",
                    "adjacent-front",
                }
            )
        )
        assert {p.parent.name for p in folder.glob("*/run.json")} == expected_arms
        base_moves = military(base_events)
        if fixed:
            lane = group.split("-")[1]
            sub = f"raw/227-02-937103/{lane}/"
            for name in ("opening.json.gz", "run.json", "events.json.gz"):
                assert (
                    hashlib.sha256((parent / sub / name).read_bytes()).hexdigest()
                    == sums[sub + name]
                )
            original = read(parent / sub / "run.json")
            prefix = read(root / "prefix" / lane / "prefix.json")
            assert prefix["worlds"] + base["worlds"] == original["worlds"]
            assert prefix["interventions"] == original["interventions"]
            historical = {
                k: v
                for k, v in meals(read(parent / sub / "events.json.gz")).items()
                if k[1] >= SPEC["fixed_start"]
            }
            assert a == historical
            verification[group] = dict(
                identical_world_rng=len(original["worlds"]),
                matched_prior_invoices=len(a),
            )
        for arm in sorted(folder.iterdir()):
            if not (arm / "run.json").is_file():
                continue
            run = read(arm / "run.json")
            events = read(arm / "events.json.gz")
            offers = read(arm / "offers.json.gz")
            assert run["opening"] == base["opening"] and len(run["worlds"]) == len(
                base["worlds"]
            )
            assert len(run["interventions"]) <= 1
            tag = dict(group=group, arm=arm.name)
            b = meals(events)
            order = next(iter(run["interventions"]), None)
            if order:
                assert (
                    run["worlds"][: order["turn"] - run["opening"]["turn"]]
                    == base["worlds"][: order["turn"] - run["opening"]["turn"]]
                )
                # A no-payment replay prices the exact order even when the ordinary
                # control logger omitted a blocked market with a viable granary.
                proof = read(root / "proofs" / (group + "-" + arm.name + ".json"))
                assert proof["world"] == order["world"] and not proof["conflicts"]
                assert (
                    proof["available_books"] - proof["reserved_books"] >= order["books"]
                )
                assert all(
                    proof[k] == order[k]
                    for k in ("turn", "source", "target", "escorts", "load", "channel")
                )
                assert order["books"] > 0 and order["success"]
                end = None
                if order["channel"] != "local":
                    end = next(
                        iter(
                            select(
                                events,
                                "terminal",
                                id=order["convoy"],
                                owner=order["owner"],
                                source=order["source"],
                            )
                        ),
                        None,
                    )
                ship = next(
                    iter(
                        select(
                            events,
                            "convoy",
                            action="transport_arrived",
                            id=order.get("convoy"),
                            target=order["target"],
                        )
                    ),
                    None,
                )
                at = next(
                    x
                    for x in offers
                    if x.get("world") == order["world"]
                    and x["city"] == order["target"]
                    and x["phase"] == order["phase"]
                    and x["side"] == order["side"]
                )
                if not fixed:
                    for row in select(events, "wallet"):
                        tables["intervention-warehouse"].append(dict(**tag, **row))
                tables["actions"].append(
                    dict(
                        **tag,
                        turn=order["turn"],
                        source=order["source"],
                        target=order["target"],
                        cash_at_target=at["gold"],
                        stock_market=at["market"]["market_stock"],
                        books_at_order=at["books"],
                        protected_books=at["committed_sortie_books"],
                        donor_proof=at["source_cities"].get(order["source"]),
                        city_role=(
                            "donor" if order["channel"] != "local" else "local_market"
                        ),
                        channel=order["channel"],
                        gold=order["gold_spent"],
                        books=order["books"],
                        cargo=order["load"],
                        bag=order["quoted_rations"],
                        source_delta=order["source_grain_delta"],
                        arrived=(
                            ship["turn"]
                            if ship
                            else order["turn"] if order["channel"] == "local" else None
                        ),
                        credited=(
                            ship["grain"]
                            if ship
                            else order["load"] if order["channel"] == "local" else None
                        ),
                        escort_actual=(
                            end["ration_spent"]
                            if end
                            else 0 if order["channel"] == "local" else None
                        ),
                        escort_person_days=(
                            (end["end_tick"] - 10 * (order["turn"] - 1))
                            * len(order["escorts"])
                            if end
                            else 0 if order["channel"] == "local" else None
                        ),
                        dock=end["outcome"] if end else None,
                        world=order["world"],
                        deadline=order["deadline"],
                    )
                )
                deadline_key = (order["target"], order["deadline"] // 10)
                late_control, late_observed = ({}, {})
                if fixed and deadline_key[1] > SPEC["turns"]:
                    late_control = meals(read(ctrl / "followup.json.gz")["events"])
                    late_observed = meals(read(arm / "followup.json.gz")["events"])
                tables["deadline-meals"].append(
                    dict(
                        **tag,
                        city=order["target"],
                        turn=deadline_key[1],
                        control=a.get(deadline_key, late_control.get(deadline_key)),
                        observed=b.get(deadline_key, late_observed.get(deadline_key)),
                    )
                )
                for role, key in (
                    ("destination", order["target"]),
                    ("paying_city", order["source"]),
                ):
                    tables["affected-cities"].append(
                        dict(
                            **tag,
                            turn=order["turn"],
                            role=role,
                            city=key,
                            **meal_pairs(a, b, key, order["turn"]),
                        )
                    )
                    for ident in sorted(a.keys() & b.keys()):
                        if ident[0] == key and ident[1] >= order["turn"]:
                            tables["affected-invoices"].append(
                                dict(
                                    **tag,
                                    role=role,
                                    city=key,
                                    turn=ident[1],
                                    control=a[ident],
                                    observed=b[ident],
                                )
                            )
            else:
                assert run["worlds"] == base["worlds"]
            stats = outcome(events)
            moves = military(events)
            for result in compare_missions(base_moves, moves):
                tables["matched-missions"].append(dict(**tag, **result))
            for r in moves:
                tables["military"].append(dict(**tag, **r))
            for kind in ("city_transfer", "battle"):
                rows = [r for r in moves if r["kind"] == kind]
                stats[kind + "_ordered"] = len(rows)
                stats[kind + "_received"] = sum(r["arrival"] is not None for r in rows)
                stats[kind + "_timely"] = sum(
                    r["arrival"] is not None and r["arrival"] <= r["eta"] for r in rows
                )
                stats[kind + "_soldiers_received"] = sum(
                    r["received"] or 0 for r in rows
                )
            tables["campaigns"].append(dict(**tag, added=int(bool(order)), **stats))
            tables["paired-meals"].append(dict(**tag, **meal_pairs(a, b)))
            if fixed:
                fixed_tables(events, offers, tag, tables)
    audit = read(root / "source-audit.json")
    to_json(out / "source-audit.json", audit)
    to_json(out / "verified.json", verification)
    for name, rows in tables.items():
        to_csv(out / (name + ".csv"), rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("root", "parent", "out"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    export(a.root, a.parent, a.out)
