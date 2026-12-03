"""Audit the two recruitment rolls and every real commodity receipt around Yulin's unpaid meals."""

import argparse, sys
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
from common import to_json
from remake import (
    city_economy,
    domestic,
    logistics,
    transport_capacity,
)
from remake import transport_coordination as scheduler
from v3081_observe import engine
from v3086_results import read
from v3097_inputs import world
from v3098_forecast import project


def audit(folder, output):
    g = engine("227-02")
    g.load_save(read(folder / "turn-151.json.gz"), 0)
    reference = {r["turn"]: r for r in read(folder / "run.json")["worlds"]}
    facts = []

    def note(event, s, **values):
        facts.append(dict(event=event, turn=s.turn, **values))

    def allocation(state, phase):
        plan = scheduler._routing_plan(g, state, state.cities["yulin"].owner)
        for key in ("cangwu", "hepu"):
            city = state.cities[key]
            if key not in plan.budgets:
                continue
            policy = state.extension["logistics"]["cities"][key]["policy"]
            options = logistics._eligible(
                g, state, city, automatic=True, capacity_checks=True
            )
            b = plan.budgets[key]
            note(
                "neighbour",
                state,
                phase=phase,
                city=key,
                grain=city.grain,
                gold=city.gold,
                troops=b["active"],
                committed=b["reserved_grain"],
                floor=b["minimum_export_floor"],
                policy=policy.copy(),
                slot_block=transport_capacity.dispatch_blocker(state, city),
                eligible=list(options),
                roster=[
                    dict(
                        officer=i,
                        troops=state.officers[i].troops,
                        eligible=i in options,
                        acted=state.extension["officer_actions"].get(str(i))
                        == state.turn,
                        cooldown=state.extension["logistics"]["receipts"].get(str(i)),
                        duty=i
                        in domestic.officers_reserved_for_duty(state, city.owner),
                    )
                    for i in city.roster.officer_ids
                ],
            )

    attempt = g._attempt_defection

    def defect(state, city, actor, ident):
        if city.id != "yulin" or state.turn not in (156, 157):
            return attempt(state, city, actor, ident)
        plan = scheduler._routing_plan(g, state, city.owner)
        origin = next(c for c in state.cities.values() if ident in c.roster.officer_ids)
        target = state.officers[ident]
        chance = max(
            5,
            min(
                75,
                50
                + (actor.profile.virtue - target.loyalty) // 2
                + (actor.profile.intellect - target.profile.intellect) // 4,
            ),
        )
        orders = [
            dict(
                owner=owner,
                **{
                    k: r.get(k)
                    for k in (
                        "source",
                        "target",
                        "officers",
                        "departure_turn",
                        "march_id",
                    )
                }
            )
            for owner, data in state.extension["ai_strategy"].items()
            for r in data.get("orders", ())
            if ident in r["officers"]
        ]
        pre = project(state, plan, "yulin")
        note(
            "before_roll",
            state,
            origin=origin.id,
            officer=ident,
            actor=actor.runtime_id,
            chance=chance,
            troops=target.troops,
            from_owner=origin.owner,
            stationed=plan.budgets["yulin"]["active"],
            grain=city.grain,
            gold=city.gold,
            forecasts=pre,
            existing_orders=orders,
            actor_name=g.person_name(state, actor.runtime_id),
            in_transit=ident in g._march_ids(state),
            rng_draws=state.rng.draws,
        )
        out = attempt(state, city, actor, ident)
        note(
            "after_roll",
            state,
            officer=ident,
            name=g.person_name(state, ident),
            enrolled=ident in city.roster.officer_ids,
            stationed=city_economy.stationed_troops(g, state, cities={"yulin": city})[
                "yulin"
            ],
            troops=target.troops,
            owner=target.faction_id,
            gold=city.gold,
            rng_draws=state.rng.draws,
        )
        return out

    original = logistics._event

    def event(game, state, kind, row, **kw):
        actual = original(game, state, kind, row, **kw)
        if (
            row["original_target"] == "yulin"
            and row["target_march"] is None
            and kind
            in ("transport_departed", "transport_arrived", "transport_returned")
        ):
            frame = sys._getframe(1)
            chain = []
            while frame and len(chain) < 12:
                chain.append(frame.f_code.co_name)
                frame = frame.f_back
            note(
                "shipment",
                state,
                kind=kind,
                id=row["id"],
                owner=row["owner"],
                source=row["source"],
                here=row["target"],
                target=row["original_target"],
                strategic=row.get("strategic"),
                regional=bool(row.get("regional")),
                chain=chain,
                planned_departure=row["journeys"][0]["departure_turn"],
                officers=list(row["officers"]),
                issued=row["initial_cargo"]["grain"],
                escort_loaded=row["journeys"][0]["supply"]["loaded"],
                delivered=row["delivered"]["grain"],
                actual_cargo=logistics.grain_receipt(row),
                escort_remaining=row["journeys"][-1]["supply"]["remaining"],
            )
        return actual

    original_run = scheduler.run

    def phase(game, state, owner, stage):
        result = original_run(game, state, owner, stage)
        if stage == "urgent" and owner == state.cities["yulin"].owner:
            allocation(state, stage)
        return result

    with ExitStack() as st:
        st.enter_context(patch.object(g, "_attempt_defection", defect))
        st.enter_context(patch.object(logistics, "_event", event))
        st.enter_context(patch.object(scheduler, "run", phase))
        while g.state.turn <= 180:
            g.command("observe_turn", {}, g.revision)
            assert world(g) == reference[g.state.turn]
    to_json(output, facts)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("control", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    audit(a.control, a.output)
