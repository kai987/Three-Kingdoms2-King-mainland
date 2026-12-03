"""Compute campaign, actual invoice, order cost and follow-up comparisons from raw ledgers."""

import argparse, csv
from collections import Counter
from pathlib import Path
from common import to_csv, to_json
from remake.campaign import verified_save_content
from v3086_results import read


def campaign(path):
    run = read(path / "run.json")
    ev = read(path / "events.json.gz")
    orders = read(path / "orders.json.gz")
    state = verified_save_content(read(path / "terminal.json.gz"))["state"]
    a = [x for x in ev if x["event"] == "army"]
    meals = [x for x in ev if x["event"] == "meal"]
    books = [x for x in ev if x["event"] == "book"]
    purchases = [x for x in ev if x["event"] == "trade" and x["direction"] == "buy"]
    delays = [r for r in orders if "retry_from" in r]
    combined = [r["market"] for r in orders if r["outcome"] == "bought_then_developed"]
    return dict(
        turns=len(run["worlds"]),
        orders=len(orders),
        paid_orders=sum(x.get("actual_gold", 0) > 0 for x in orders),
        basic_organization=sum(
            x["actor"] is None and "actual_gain" in x for x in orders
        ),
        developed=sum("actual_gain" in x for x in orders),
        added_population=sum(x.get("actual_gain", 0) for x in orders),
        at_risk=sum(x["risk"] for x in orders),
        arithmetic_city_crossovers=len(run["matches"]),
        deferred=sum(x["outcome"] == "deferred" for x in orders),
        completed_retries=len(delays),
        retry_turns=sum(r["turn"] - r["retry_from"] for r in delays),
        unresolved=len(run["remaining_retries"]),
        linked_purchases=len(combined),
        direct_extra_buy_gold=sum(p["gold"] for p in combined),
        direct_extra_buy_books=len(combined),
        development_gold=sum(x.get("actual_gold", 0) for x in orders),
        all_market_gold=sum(x["gold"] for x in purchases),
        all_market_grain=sum(x["grain"] for x in purchases),
        books_used=sum(x["amount"] for x in books),
        trade_books=sum(x["amount"] for x in books if x["kind"] == "trade_grain"),
        city_due=sum(x["required_grain"] for x in meals),
        city_paid=sum(x["paid_grain"] for x in meals),
        city_missing=sum(x["missing_grain"] for x in meals),
        city_shortage_turns=sum(x["missing_grain"] > 0 for x in meals),
        march_due=sum(x["due"] for x in a),
        march_missing=sum(x["missing"] for x in a),
        hunger_losses=sum(x["loss"] for x in a),
        exercised_claims=sum(x["claim"] for x in a),
        unpaid_claims=sum(x["claim"] - x["claim_paid"] for x in a),
        attacks=sum(x["event"] == "book" and x["kind"] == "depart" for x in ev),
        battles=state["battle_counter"],
        end_population=sum(
            c["population"]
            for k, c in state["extension"]["city_development"]["cities"].items()
            if state["cities"][k]["owner"] != "neutral"
        ),
        treasury=sum(
            c["gold"] for c in state["cities"].values() if c["owner"] != "neutral"
        ),
    )


def export(root, out):
    scores = []
    deltas = []
    local = []
    allrisk = []
    screen = []
    mismatches = []
    balances = []
    references = []
    for group in ("screen", "holdout", "fixed"):
        for folder in sorted((root / group).iterdir()):
            ref = read(folder / "normal/run.json")
            other = folder / "reference.json"
            if other.exists():
                known = {r["turn"]: r for r in read(other)}
                assert all(known[r["turn"]] == r for r in ref["worlds"])
                references.append(
                    dict(
                        group=group,
                        case=folder.name,
                        turns=len(ref["worlds"]),
                        source="previous_version",
                    )
                )
            if group != "fixed" and not other.exists():
                assert read(folder / "plain/run.json")["worlds"] == ref["worlds"]
                references.append(
                    dict(
                        group=group,
                        case=folder.name,
                        turns=len(ref["worlds"]),
                        source="same_unobserved_control",
                    )
                )
            normal = campaign(folder / "normal")
            baseline = {
                (r["city"], r["settlement_tick"]): r
                for r in read(folder / "normal/events.json.gz")
                if r["event"] == "meal"
            }
            for mode in ("normal", "defer", "buy"):
                path = folder / mode
                if not path.exists():
                    continue
                run = read(path / "run.json")
                events = read(path / "events.json.gz")
                decisions = read(path / "orders.json.gz")
                key = dict(group=group, case=folder.name, mode=mode)
                result = campaign(path)
                if (
                    mode != "normal"
                    and not result["deferred"]
                    and not result["linked_purchases"]
                ):
                    assert run["worlds"] == ref["worlds"]
                    references.append(
                        dict(
                            key,
                            turns=len(run["worlds"]),
                            source="no_intervention_full_state",
                        )
                    )
                scores.append(dict(key, **result))
                if mode != "normal":
                    deltas.append(
                        dict(key, **{k: result[k] - v for k, v in normal.items()})
                    )
                for r in decisions:
                    if r["risk"] or (group == "fixed" and r["city"] == "cangwu"):
                        allrisk.append(dict(key, order=r))
                if mode == "normal" and group != "fixed":
                    developed_turns = {
                        (q["city"], q["owner"], q["turn"])
                        for q in decisions
                        if q.get("actual_gain", 0) > 0
                    }
                    after_orders = [
                        r
                        for r in events
                        if r["event"] == "meal"
                        and (r["city"], r["owner"], r["event_turn"]) in developed_turns
                    ]
                    screen.append(
                        dict(
                            key,
                            orders=result["developed"],
                            paid=result["paid_orders"],
                            basic=result["basic_organization"],
                            turns=result["turns"],
                            settlements=len(baseline),
                            matched_development_meals=len(after_orders),
                            those_unpaid=sum(
                                bool(r["missing_grain"]) for r in after_orders
                            ),
                            actual_shortages=result["city_shortage_turns"],
                            forecast_risks=result["at_risk"],
                            potentially_causal=len(run["matches"]),
                        )
                    )
                for r in events:
                    if r["event"] != "meal":
                        continue
                    orig = baseline.get((r["city"], r["settlement_tick"]))
                    if group == "fixed" and r["city"] == "cangwu":
                        local.append(
                            dict(
                                key,
                                turn=r["event_turn"],
                                population=r["population"],
                                due=r["required_grain"],
                                paid=r["paid_grain"],
                                missing=r["missing_grain"],
                                stock_before=r["grain_before_settlement"],
                                stock_after=r["grain_after_settlement"],
                            )
                        )
                    if mode != "normal" and (
                        not orig
                        or orig["owner"] != r["owner"]
                        or orig["missing_grain"] != r["missing_grain"]
                    ):
                        mismatches.append(
                            dict(
                                key,
                                city=r["city"],
                                turn=r["event_turn"],
                                owner=r["owner"],
                                baseline_owner=orig["owner"] if orig else None,
                                missing=r["missing_grain"],
                                baseline_missing=orig["missing_grain"]
                                if orig
                                else None,
                            )
                        )
                if group == "fixed":
                    for p in sorted(path.glob("turn-*.json.gz")):
                        s = verified_save_content(read(p))["state"]
                        c = s["cities"]["cangwu"]
                        balances.append(
                            dict(
                                key,
                                turn=s["turn"],
                                grain=c["grain"],
                                gold=c["gold"],
                                market=s["extension"]["grain_market"]["cangwu"][
                                    "stock"
                                ],
                                population=s["extension"]["city_development"]["cities"][
                                    "cangwu"
                                ]["population"],
                            )
                        )
    out.mkdir(parents=True, exist_ok=True)
    for name, data in [
        ("campaigns", scores),
        ("paired-deltas", deltas),
        ("screen", screen),
        ("cangwu-meals", local),
        ("cangwu-balances", balances),
        ("quoted-risk-orders", allrisk),
    ]:
        if data:
            to_csv(out / (name + ".csv"), data)
    if mismatches:
        to_csv(out / "city-comparison.csv", mismatches)
    else:
        (out / "city-comparison.csv").write_text(
            "group,case,mode,city,turn,owner,baseline_owner,missing,baseline_missing\n"
        )
    to_json(out / "world-equivalence.json", references)
    arms = {}
    for m in ("normal", "defer", "buy"):
        d = read(root / "fixed/experiment" / m / "orders.json.gz")
        first = next(q for q in d if (q["city"], q["turn"]) == ("cangwu", 92))
        assert first["world"] == (arms.get("normal") or first)["world"]
        assert first["rng"] == (arms.get("normal") or first)["rng"]
        arms[m] = first
    to_json(out / "cangwu-decision.json", arms)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    export(a.root, a.out)
