"""Observe approved city transfers and battlefield reinforcement receipts, including open orders."""

from unittest.mock import patch
from remake import battle_reinforcements as battle


def install(monitor, stack):
    queue = monitor.game._queue_march

    def march(state, source, target, ids, kind, *args, **kwargs):
        result = queue(state, source, target, ids, kind, *args, **kwargs)
        if kind == "transfer":
            travel = state.extension["travel"]
            row = next(
                r for r in reversed(travel["marches"]) if r["id"] == travel["counter"]
            )
            monitor.put(
                "transfer_order",
                turn=state.turn,
                ident=row["id"],
                owner=row["owner"],
                source=source.id,
                target=target.id,
                eta=row["arrival_turn"],
                troops=dict(row["departure_troops"]),
                bag=row["supply"]["remaining"],
            )
        return result

    stack.enter_context(patch.object(monitor.game, "_queue_march", march))
    issue = battle._order

    def order(game, state, fight, city, side, leg, officers, **kw):
        result = issue(game, state, fight, city, side, leg, officers, **kw)
        row = battle._pending(fight)[-1]
        monitor.put(
            "battle_reinforcement",
            action="departed",
            fight=fight["id"],
            turn=state.turn,
            sent_day=row["departed"],
            expected_day=row["departed"] + row["days"],
            round=fight["round"],
            city=city.id,
            target=fight["target"],
            owner=city.owner,
            people=list(officers),
            soldiers=sum(state.officers[i].troops for i in officers),
        )
        return result

    stack.enter_context(patch.object(battle, "_order", order))
    receive = battle.arrive

    def arrive(game, state, fight):
        pending = list(battle._pending(fight))
        result = receive(game, state, fight)
        for row in pending:
            if row not in battle._pending(fight):
                ids = row["officers"]
                assert all(str(i) in battle.joined(fight) for i in ids)
                monitor.put(
                    "battle_reinforcement",
                    action="received",
                    fight=fight["id"],
                    turn=state.turn,
                    sent_day=row["departed"],
                    expected_day=row["departed"] + row["days"],
                    round=fight["round"],
                    city=row["source"],
                    target=fight["target"],
                    owner=row["owner"],
                    people=list(ids),
                    soldiers=sum(state.officers[i].troops for i in ids),
                )
        return result

    stack.enter_context(patch.object(battle, "arrive", arrive))
