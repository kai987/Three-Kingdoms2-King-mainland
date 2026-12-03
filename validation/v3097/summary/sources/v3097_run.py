"""Isolate each additional order at the actual scheduler boundary and follow its physical receipts."""

import argparse
from contextlib import ExitStack
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from common import ROOT, to_json
from remake import city_economy, domestic, logistics, transport_capacity
from remake import transport_coordination as scheduler
from remake.campaign import digest
from remake.escort_planning import assigned_to_war
from v3081_observe import engine
from v3086_results import read
from v308_pairs import write
from v3096_review import neighbour_review
from v3096_run import Monitor
from v3097_inputs import SPEC, world

BY_TURN = {r["turn"]: r for r in SPEC["orders"]}
TRACED = {"hanzhong", "baxi", "bajun", "fuling", "liucheng"}


def roster(game, state, candidate):
    city = state.cities[candidate.source]
    absent = city_economy.absent_troops(game, state)
    appointments = domestic.appointments(state, city.owner)
    held = {
        appointments.get("civil"),
        appointments.get("military"),
        state.extension["leaders"].get(city.owner),
    }
    for order in state.extension["ai_strategy"].get(city.owner, {}).get("orders", []):
        if order["march_id"] is None and order["departure_turn"] >= state.turn:
            held.update(order["officers"])
    eligible = logistics._eligible(
        game, state, city, absent=absent, automatic=True, capacity_checks=True
    )
    threatened = scheduler._routing_plan(game, state, city.owner).budgets[city.id][
        "threatened"
    ]
    staff = state.extension["civil_staff"]["people"]
    duties = domestic.officers_reserved_for_duty(state, city.owner)
    war = assigned_to_war(state, city)
    records = []
    for ident in city.roster.officer_ids:
        person = state.officers[ident]
        restrictions = {
            "away": ident in absent,
            "dead_or_other_owner": not person.alive or person.faction_id != city.owner,
            "unhealthy": person.health <= 0,
            "reserved_leader_post_or_sortie": ident in held,
            "appointed_duty": ident in duties,
            "military_assignment": ident in war,
            "acted": state.extension["officer_actions"].get(str(ident)) == state.turn,
            "return_cooldown": state.extension["logistics"]["receipts"].get(
                str(ident), 0
            )
            > state.turn,
            "inactive_clerk": not staff.get(ident, {}).get("working", True),
            "garrison_floor": not logistics.escort_defence(
                game,
                state,
                city,
                [ident],
                threatened=threatened,
                absent=absent,
                capacity_checks=True,
            ),
        }
        reasons = [k for k, blocked in restrictions.items() if blocked]
        legal = (
            ident in eligible
            and ident not in held
            and not restrictions["garrison_floor"]
        )
        assert legal == (not reasons), (ident, reasons)
        records.append(
            dict(officer=ident, troops=person.troops, legal=legal, reasons=reasons)
        )
    selected = candidate.escorts[0]
    assert any(r["officer"] == selected and r["legal"] for r in records)
    # The production donor selector minimizes assigned troops over legal escorts at this source.
    assert state.officers[selected].troops == min(
        r["troops"] for r in records if r["legal"]
    )
    return records


class EscortMonitor(Monitor):
    def __init__(self, game, fixed, mode):
        super().__init__(game, None, mode, general=self.decision)
        self.fixed = fixed
        self.watched = set()
        self.track_wallet = fixed
        self.traced = TRACED if fixed else set()

    def decision(self, monitor, state, owner, phase, side):
        if self.fixed:
            if (
                owner != "shu"
                or state.turn not in BY_TURN
                or (phase, side) != ("urgent", "after")
            ):
                return
            self.put(
                "boundary",
                turn=state.turn,
                world=digest(self.game.to_dict(state)),
                rng=[state.rng.state, state.rng.draws],
            )
        if self.fixed or self.mode == "neighbour":
            neighbour_review(self, state, owner, phase, side)

    def pay(self, state, candidate, at):
        case = BY_TURN.get(state.turn) if self.fixed else None
        if self.fixed and (candidate.source, candidate.target) != (
            case["source"],
            case["target"],
        ):
            self.put(
                "different_offer",
                turn=state.turn,
                source=candidate.source,
                target=candidate.target,
            )
            return False
        people = roster(self.game, state, candidate)
        self.put(
            "escort_offer",
            turn=state.turn,
            owner=candidate.demand.owner,
            source=candidate.source,
            target=candidate.target,
            bag=candidate.rations,
            load=candidate.load,
            deadline=candidate.demand.deadline,
            selected=candidate.escorts[0],
            roster=people,
        )
        if self.fixed:
            action = self.mode[0 if state.turn == 152 else 1]
            if action != "1":
                # Lighter-only cannot commit unless a strictly lighter eligible person exists.
                # roster() checks the production minimum and records every rejected person.
                return False
        number = state.extension["logistics"]["next_id"]
        self.watched.add(number)
        success = super().pay(state, candidate, at)
        if not success:
            self.watched.discard(number)
        return success

    def event(self, kind, row):
        if (
            kind == "unit_meal_settled"
            and row["unit_kind"] == "convoy"
            and row["unit_id"] in self.watched
        ):
            self.put("escort_meal", **deepcopy(row))
        super().event(kind, row)

    def install(self, stack):
        super().install(stack)
        base = logistics._event

        def receipt(game, state, kind, row, **kwargs):
            result = base(game, state, kind, row, **kwargs)
            if row["id"] in self.watched:
                self.put(
                    "manifest",
                    turn=state.turn,
                    action=kind,
                    id=row["id"],
                    officers={
                        str(i): state.officers[i].troops for i in row["officers"]
                    },
                    at_city=row["target"],
                    cargo=deepcopy(row["cargo"]),
                    delivered=deepcopy(row["delivered"]),
                    journeys=deepcopy(row["journeys"]),
                    ledger=deepcopy(row["cargo_ledger"]),
                    stationed=[
                        i
                        for i in row["officers"]
                        if i in state.cities[row["source"]].roster.officer_ids
                    ],
                    active=row in state.extension["logistics"]["convoys"],
                    reusable={
                        str(i): state.extension["logistics"]["receipts"].get(str(i))
                        for i in row["officers"]
                    },
                )
            return result

        stack.enter_context(patch.object(logistics, "_event", receipt))

        def capacity(kind, row):
            if kind == "terminal":
                self.put("terminal", **deepcopy(row))

        stack.enter_context(transport_capacity.observing(capacity))


def replay(root, scenario, seed, mode):
    fixed = seed == SPEC["fixed"][1] and scenario == SPEC["fixed"][0]
    folder = root / ("fixed" if fixed else f"{scenario}-{seed}")
    out = folder / mode
    out.mkdir(parents=True, exist_ok=True)
    game = engine(scenario)
    if fixed:
        game.load_save(read(folder / "turn-152.json.gz"), 0)
    else:
        config = read(ROOT / "docs/personnel-competition-v3075/opening.json")
        game.command("new", dict(config, seed=seed), 0)
        opening = game.export_save(compact=True)
        write(out / "opening.json.gz", opening)
        game.load_save(opening, game.revision)
    history = []
    m = EscortMonitor(game, fixed, mode)
    with ExitStack() as stack:
        m.install(stack)
        while game.state.turn <= SPEC["turns"] and game.state.phase != "finished":
            game.command("observe_turn", {}, game.revision)
            history.append(world(game))
            if fixed and game.state.turn in (
                153,
                155,
                157,
                158,
                160,
                161,
                162,
                163,
                180,
            ):
                write(
                    out / f"turn-{game.state.turn}.json.gz",
                    game.export_save(compact=True),
                )
    write(out / "events.json.gz", m.events)
    to_json(
        out / "run.json",
        dict(
            worlds=history,
            interventions=m.acted,
            mode=mode,
            seed=seed,
            scenario=scenario,
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("scenario")
    p.add_argument("seed", type=int)
    p.add_argument(
        "mode", choices=("00", "10", "01", "11", "L0", "1L", "normal", "neighbour")
    )
    a = p.parse_args()
    replay(a.root, a.scenario, a.seed, a.mode)
