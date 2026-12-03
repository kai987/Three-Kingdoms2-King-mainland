"""Exercise paid physical reserve options only inside the replay, at real outward departures."""

import sys
from copy import deepcopy
from unittest.mock import patch

from remake import (
    logistics_strategy,
    march_supply,
    route_observation,
    staging_supply,
    winter_travel,
)
from remake.campaign import digest
from v3093_quote import placement, quote


class Watch:
    def __init__(self, game, mode, case=None, *, price=quote):
        self.price = price
        self.game, self.mode, self.case = game, mode, case
        self.actor = None
        self.row = None
        self.battle = None
        self.events = []
        self.orders = []
        self.book = {}
        self.seen = set()

    def event(self, kind, v):
        if kind == "staging_node":
            self.events.append(dict(event="staging", **deepcopy(v)))
        elif kind == "city_meal_settled":
            self.events.append(dict(event="city", **v))
        elif kind == "road_battle_route_settled":
            pool = self.battle["extended"]["supply"]
            side = pool["sides"]["attackers"]
            self.events.append(
                dict(
                    event="battle",
                    attacker=self.battle["attacker"],
                    attack_pool=deepcopy(side),
                    battle_schema=pool["schema"],
                    **deepcopy(v),
                )
            )
        elif kind == "road_march_transition":
            u = self.row
            if self.case and u["id"] != self.case["id"] and not v.get("battle_id"):
                return
            self.events.append(
                dict(
                    event="move",
                    eta=u["arrival_turn"],
                    mission=u["mission"].copy(),
                    **deepcopy(v),
                )
            )
        elif kind == "unit_meal_settled" and v["unit_kind"] == "march":
            s, u, j = self.actor
            if self.case and u["id"] != self.case["id"]:
                return
            # A reserve is fungible. For attribution, ordinary food is used first.
            # The bag and both real receipts remain the engine's single physical account.
            lot = self.book.get(u["id"])
            if lot and v["remaining_rations"] < lot["tag"]:
                lot["tag"] = v["remaining_rations"]
            self.events.append(
                dict(
                    event="meal",
                    arrival_node=march_supply.current_city(j),
                    journey_start=j["departure_turn"],
                    **deepcopy(v),
                )
            )

    def consider(self, state, u, j, kind, ordinary_weight):
        bag = j["supply"]
        here = march_supply.current_city(j)
        if not here:
            return
        role_pivot = placement(state, u, here)
        if not role_pivot:
            return
        role, pivot_index = role_pivot
        if role == "rear":
            return
        key = (u["id"], here, bag["route_days"])
        if key in self.seen:
            return
        self.seen.add(key)
        lot = self.book.get(u["id"])
        restore = bool(
            lot
            and self.mode == "protected-early"
            and role == "last"
            and here == lot["next"]
            and lot["tag"] > 0
        )
        if lot and not restore:
            return
        if (
            not self.case
            and self.mode != "normal"
            and not restore
            and role != ("early" if self.mode == "protected-early" else self.mode)
        ):
            return
        before = digest(self.game.to_dict(state)) if self.case else None
        offer = self.price(self.game, state, u, here, role, pivot_index, ordinary_weight)
        if before is not None:
            assert digest(self.game.to_dict(state)) == before
        offer.update(
            world=before,
            moving=kind,
            mode=self.mode,
            mission=u["mission"].copy(),
            source=u["source"],
            path=list(j["quote"]["path"]),
        )
        pay = 0
        if kind and offer.get("current") and offer.get("forecast"):
            if restore:
                # Another army's promise may not finance the missed ordinary issue.
                shortage = max(0, offer["ordinary"] + lot["tag"] - bag["remaining"])
                pay = min(
                    shortage,
                    lot["tag"],
                    offer["capacity"],
                    offer["store"]["above_promises"]
                    + offer["store"]["normal_entitlement"],
                )
            elif (
                self.mode == role or self.mode == "protected-early" and role == "early"
            ):
                pay = offer["amount"]
        offer.update(paid=pay, restoration=restore)
        if pay or self.case:
            offer["staging_claims"] = [
                {
                    k: r[k]
                    for k in (
                        "army",
                        "turn",
                        "city",
                        "route_day",
                        "reserved",
                        "expires",
                    )
                }
                for r in staging_supply.active(state)
                if r["city"] == here
            ]
        self.orders.append(offer)
        if pay <= 0:
            return
        city = state.cities[here]
        if restore:
            used = min(pay, offer["store"]["normal_entitlement"])
            if used:
                staging_supply.settle(
                    state, u, here, used, offer["tick"], keep_undrawn=True
                )
        city.grain -= pay
        march_supply.receive(bag, pay, "city", here, state.turn)
        assert (
            city.grain == offer["store"]["stock"] - pay
            and bag["remaining"] == offer["bag"] + pay
        )
        if not restore:
            self.book[u["id"]] = dict(
                tag=pay, next=j["quote"]["path"][j["quote"]["path"].index(here) + 1]
            )
        self.events.append(
            dict(
                event="grant",
                id=u["id"],
                tick=offer["tick"],
                turn=state.turn,
                city=here,
                paid=pay,
                restore=restore,
                ordinary=offer["ordinary"],
                stock_before=offer["store"]["stock"],
                stock_after=city.grain,
                bag_before=offer["bag"],
                bag_after=bag["remaining"],
            )
        )

    def install(self, stack):
        advance = march_supply.advance_unit
        original_day = winter_travel.day
        original_move = route_observation.march
        original_battle = route_observation.battle_settlement

        def settle_battle(state, battle, report):
            old, self.battle = self.battle, battle
            try:
                return original_battle(state, battle, report)
            finally:
                self.battle = old

        def process(game, s, u, j, *a, **kw):
            if kw.get("unit_kind", "march") != "march":
                return advance(game, s, u, j, *a, **kw)
            old, self.actor = self.actor, (s, u, j)
            try:
                return advance(game, s, u, j, *a, **kw)
            finally:
                self.actor = old

        def day(s, parts, pos, **kw):
            # This is the real movement service after ordinary city collection and
            # before work, daily ration settlement, casualties or future RNG draws.
            if (
                self.actor
                and sys._getframe(1).f_code is advance.__code__
                and not kw["on_leg"]
            ):
                state, u, j = self.actor
                if (
                    s is state
                    and j is u
                    and u["status"] == "outbound"
                    and u["kind"] in ("attack", "transfer")
                    and u["owner"] != s.player
                    and (not self.case or u["id"] == self.case["id"])
                ):
                    self.consider(
                        s, u, j, kw["moving"], sys._getframe(1).f_locals["budget"]
                    )
            return original_day(s, parts, pos, **kw)

        def move(s, u, *args, **kw):
            old, self.row = self.row, u
            try:
                return original_move(s, u, *args, **kw)
            finally:
                self.row = old

        stack.enter_context(logistics_strategy.observing(self.event))
        stack.enter_context(patch.object(route_observation, "march", move))
        stack.enter_context(
            patch.object(route_observation, "battle_settlement", settle_battle)
        )
        stack.enter_context(patch.object(march_supply, "advance_unit", process))
        stack.enter_context(patch.object(winter_travel, "day", day))
