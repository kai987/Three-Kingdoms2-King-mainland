"""Reconcile fungible reserve using ordinary-grain-first attribution and actual settlement receipts."""

from collections import Counter, defaultdict
from remake import battle_supply, march_supply


def residence(lot, tick, tag):
    # Strategic grain-days accrue on the opening balance of each subsequent day.
    # Battle days are separately recorded from the actual battle journal.
    if tick > lot["last_tick"]:
        lot["march_grain_days"] += tag * (tick - lot["last_tick"])
        lot["last_tick"] = tick


def trace_unit(lot, ident, tag, stream, until, *, successor=False):
    begin = lot["last_tick"]
    for r in stream:
        if r["event"] == "meal":
            t = r["tick"]
            if t <= begin:
                continue
            residence(lot, t, tag)
            drop = max(0, tag - r["remaining_rations"])
            tag -= drop
            lot["flows"]["meal_" + r["unit_status"]] += drop
        elif r["event"] == "move":
            t = max(r["clock"], r["tick"])
            if t < begin:
                continue
            act = r["action"]
            if act == "return_successor":
                residence(lot, t, tag)
                assert tag <= r["bag"]
                lot["turned"] = True
            elif act == "entered_battle":
                residence(lot, t, tag)
                assert tag <= r["bag"]
                lot["outcome"] = "battle"
                return tag, r["battle_id"]
            elif act in (
                "city_received",
                "retreat_received",
                "crew_left",
                "origin_lost",
                "faction_surrendered",
                "settlement_founded",
                "no_settlement_members",
                "weather_army_lost",
                "no_attack_members",
            ):
                residence(lot, t, tag)
                stored = min(tag, r["stored_grain"])
                lost = min(tag - stored, r["discarded_grain"])
                received = act in (
                    "city_received",
                    "retreat_received",
                    "settlement_founded",
                )
                category = "closure"
                if received:
                    category = "home" if lot["turned"] or successor else "destination"
                lot["flows"][category + "_warehouse"] += stored
                if stored:
                    lot["cities"][str(r["city"])] += stored
                lot["flows"]["discarded_grain"] += lost
                lot["flows"]["no_identified_receipt"] += tag - stored - lost
                lot["last_event"] = act
                lot["outcome"] = act
                if received:
                    lot["outcome"] = (
                        "returned"
                        if lot["turned"] or successor
                        else "arrived_without_turnback"
                    )
                return 0, None
    residence(lot, until, tag)
    lot["flows"]["open_march"] += tag
    lot["outcome"] = "open_march"
    return 0, None


def reconcile(events, end):
    unit_events = defaultdict(list)
    battles = {}
    successors = defaultdict(list)
    for r in events:
        if r["event"] in ("move", "meal", "grant"):
            ident = r.get("unit_id", r.get("id"))
            unit_events[ident].append(r)
        if r["event"] == "battle":
            battles[r["battle_id"]] = r
        if r["event"] == "move" and r["action"] == "battle_return_departed":
            successors[r["battle_id"], r["owner"]].append(r)

    lots = []
    pooled = defaultdict(list)
    for ident, stream in unit_events.items():
        for i, g in enumerate(stream):
            if g["event"] != "grant" or g["restore"]:
                continue
            lot = dict(
                id=ident,
                origin=g["city"],
                start=g["tick"],
                original=g["paid"],
                last_tick=g["tick"] - 1,
                march_grain_days=0,
                battle_grain_days=0,
                turned=False,
                battle_withdrawal=False,
                outcome=None,
                last_event=None,
                flows=Counter(),
                cities=Counter(),
            )
            tag, bat = trace_unit(lot, ident, g["paid"], stream[i + 1 :], end)
            if bat and tag:
                pooled[bat].append([lot, tag])
            lots.append(lot)
    for bat, parts in pooled.items():
        b = battles.get(bat)
        if b is None or "attack_pool" not in b:
            for lot, n in parts:
                lot["flows"]["open_or_unobserved_battle"] += n
            continue
        pool = b["attack_pool"]
        balance = pool["loaded"]
        credit = pool["initial_credit"]
        factor = (
            march_supply.rules.RATION_SCALE
            if b["battle_schema"] == battle_supply.EXACT_SCHEMA
            else 1
        )
        divisor = march_supply.denominator() * factor
        parts.sort(key=lambda p: (p[0]["start"], p[0]["id"]))

        def consume(amt, category, city=None, dest_stream=None):
            nonlocal balance
            assert 0 <= amt <= balance
            balance -= amt
            excess = max(0, sum(p[1] for p in parts) - balance)
            tagged_exit = 0
            previous = dict(march_grain_days=0, flows=Counter(), cities=Counter())
            for part in parts:
                lot, n = part
                used = min(n, excess)
                if used:
                    part[1] -= used
                    excess -= used
                    if dest_stream is not None:
                        successor, records = dest_stream
                        lot["battle_withdrawal"] = True
                        share = dict(
                            last_tick=successor["tick"],
                            march_grain_days=0,
                            turned=True,
                            flows=Counter(),
                            cities=Counter(),
                        )
                        # Shares in a common successor bag use nested balances. Only the
                        # additional, disjoint part of each traced amount belongs to this lot.
                        tagged_exit += used
                        extra, other = trace_unit(
                            share,
                            successor["unit_id"],
                            tagged_exit,
                            records,
                            end,
                            successor=True,
                        )
                        if other:
                            share["flows"]["second_battle_pool"] += extra
                        lot["march_grain_days"] += (
                            share["march_grain_days"] - previous["march_grain_days"]
                        )
                        for key in ("flows", "cities"):
                            increment = share[key].copy()
                            increment.subtract(previous[key])
                            assert all(value >= 0 for value in increment.values())
                            lot[key].update(increment)
                        previous = share
                    else:
                        lot["flows"][category] += used
                        if city:
                            lot["cities"][city] += used

        assert sum(p[1] for p in parts) <= balance
        for j in pool["journal"]:
            if j["kind"] == "meal":
                for lot, n in parts:
                    lot["battle_grain_days"] += n
                consume(j["used"], "battle_meals")
                credit = max(0, credit + j["used"] * divisor - j["units"] * factor)
            elif j["kind"] == "fire":
                consume(j["grain"], "battle_fire")
            else:
                whole, credit = divmod(credit + j.get("credit", 0), divisor)
                balance += j["grain"] + whole
        released = [r for r in b["settlement"] if r["side"] == "attackers"]
        assert sum(r["grain"] for r in released) == balance, (bat, released, balance)
        for r in released:
            consume(
                r["stored"],
                "battle_warehouse",
                city=str(r["city"]) if r["stored"] else None,
            )
            consume(r["lost"], "battle_discarded")
            transit = r.get("in_transit", 0)
            if transit:
                owner = r.get("owner", b["attacker"])
                exits = successors[bat, owner]
                if sum(x["bag"] for x in exits) == transit:
                    for x in exits:
                        consume(
                            x["bag"],
                            "battle_to_march",
                            dest_stream=(x, unit_events[x["unit_id"]]),
                        )
                else:
                    consume(transit, "unmatched_battle_withdrawal")
        assert balance == 0
    for lot in lots:
        assert sum(lot["flows"].values()) == lot["original"], lot
        lot["flows"] = dict(lot["flows"])
        lot["cities"] = dict(lot["cities"])
    return lots
