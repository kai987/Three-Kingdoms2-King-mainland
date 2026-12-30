"""Observe actual troop accessions; replay a single affordable market or adjacent transport decision."""

import argparse
from contextlib import ExitStack
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from common import ROOT, to_json
from remake import domestic, transport_capacity
from remake import transport_coordination as scheduler
from remake.campaign import digest
from v3081_observe import engine
from v3086_results import read
from v308_pairs import write
from v3096_offers import connected, inspect_city
from v3096_run import Monitor
from v3097_inputs import world
from v3098_forecast import project
from v3098_inputs import SPEC
import v3098_military
from v3098_adjacent import additional
from remake.transport_allocation import order


class Front(Monitor):
    def __init__(self, game, mode, fixed, earliest, frontline=False):
        super().__init__(game, None, mode, general=self.at_phase)
        self.fixed = fixed
        self.earliest = earliest
        self.frontline = frontline
        self.last_meal = {}
        self.concentrated = {}
        self.join = None
        self.track_wallet = True
        self.traced = (
            ({"yulin"} | connected(game, game.state, "yulin")) if fixed else set()
        )

    def event(self, kind, row):
        if kind == "city_meal_settled":
            key = row["owner"], row["city"]
            prev = self.last_meal.get(key)
            if (
                prev
                and prev[0] == row["event_turn"] - 1
                and row["active_garrison"] - prev[1] >= SPEC["concentration_increase"]
            ):
                self.concentrated[key] = row["event_turn"]
            self.last_meal[key] = row["event_turn"], row["active_garrison"]
        if kind == "road_march_transition":
            self.put("movement", **deepcopy(row))
        super().event(kind, row)

    def at_phase(self, monitor, state, owner, phase, side):
        active = (phase, side) == ("urgent", "after")
        if self.fixed:
            if owner != state.cities["yulin"].owner:
                return
            keys = ["yulin"]
        elif active and not self.acted:
            keys = sorted(
                k
                for (o, k), t in self.concentrated.items()
                if o == owner
                and state.cities[k].owner == o
                and state.turn - t < SPEC["watch_turns"]
            )
        else:
            return
        if keys:
            plan = scheduler._routing_plan(self.game, state, owner)
            for key in keys:
                self.quote(state, plan, key, phase, side, active)

    def quote(self, state, plan, key, phase, side, active):
        rows = project(state, plan, key)
        gaps = [(r["ahead"], r["missing"]) for r in rows if r["missing"]]
        b = plan.budgets[key]
        selected = (
            plan.owner,
            key,
        ) in self.concentrated and state.turn - self.concentrated[
            plan.owner, key
        ] < SPEC[
            "watch_turns"
        ]
        if not self.fixed and (not gaps or not selected or self.acted):
            return
        info, options = inspect_city(self.game, state, key, plan=plan, meal_gaps=gaps)
        if self.mode == "adjacent" and active and selected:
            more, blocked = additional(
                self.game,
                state,
                plan,
                key,
                gaps,
                info["books"] - info["committed_sortie_books"],
            )
            info["nearby_granary"] = [
                dict(
                    source=c.source,
                    load=c.load,
                    net=c.conservative_net,
                    bag=c.rations,
                    eta=c.conservative_arrival,
                    deadline=c.demand.deadline,
                )
                for c in more
            ]
            info["granary_blockers"] = blocked
            options = sorted(options + more, key=lambda c: order(c, efficient=True))
        info.update(
            phase=phase,
            side=side,
            timeline=rows,
            monitored=selected,
            considered=active,
            front=b["front"],
            occupied_by=None,
        )
        # Historical windows retain competing stages, including decisions before either recruit joined.
        if self.fixed or options:
            info["world"] = digest(self.game.to_dict(state))
            info["rng"] = [state.rng.state, state.rng.draws]
            self.quotes.append(info)
        if not (
            selected
            and active
            and (not self.frontline or b["front"])
            and gaps
            and self.earliest <= state.turn <= SPEC["turns"]
            and not self.acted
        ):
            return
        allowed = ("ordinary", "granary") if self.mode == "adjacent" else (self.mode,)
        c = next(
            (candidate for candidate in options if candidate.channel in allowed), None
        )
        if c:
            self.traced.update([c.source, c.target])
            self.pay(state, c, info)

    def install(self, stack):
        super().install(stack)
        v3098_military.install(self, stack)
        defect = self.game._attempt_defection

        def attempt(s, city, actor, ident):
            origin = next(c for c in s.cities.values() if ident in c.roster.officer_ids)
            officer = s.officers[ident]
            previous = officer.faction_id
            troops = officer.troops
            before = s.rng.draws
            result = defect(s, city, actor, ident)
            success = officer.faction_id == city.owner and previous != city.owner
            if success or (self.fixed and city.id == "yulin"):
                self.put(
                    "persuasion",
                    turn=s.turn,
                    origin=origin.id,
                    city=city.id,
                    owner=city.owner,
                    actor=actor.runtime_id,
                    previous=previous,
                    officer=ident,
                    name=self.game.person_name(s, ident),
                    troops=troops,
                    success=success,
                    stationed=ident in city.roster.officer_ids,
                    rng_draws=s.rng.draws - before,
                )
            if success and troops >= SPEC["concentration_increase"]:
                self.concentrated[city.owner, city.id] = s.turn
                self.join = city.id
            return result

        stack.enter_context(patch.object(self.game, "_attempt_defection", attempt))
        service = domestic._personnel

        def personnel(game, state, city, choice=None):
            self.join = None
            result = service(game, state, city, choice)
            key, self.join = self.join, None
            if key == city.id and (
                self.fixed and key == "yulin" or not self.fixed and not self.acted
            ):
                self.quote(
                    state,
                    scheduler._routing_plan(game, state, city.owner),
                    key,
                    "personnel",
                    "after",
                    True,
                )
            return result

        stack.enter_context(patch.object(domestic, "_personnel", personnel))

        def capacity(kind, row):
            if kind == "terminal":
                self.put("terminal", **deepcopy(row))

        stack.enter_context(transport_capacity.observing(capacity))
        arrival = domestic.on_arrival

        def arrived(game, s, ids, city_id):
            result = arrival(game, s, ids, city_id)
            self.put(
                "received_people",
                turn=s.turn,
                city=city_id,
                owner=s.cities[city_id].owner,
                people={str(i): s.officers[i].troops for i in ids},
            )
            return result

        stack.enter_context(patch.object(domestic, "on_arrival", arrived))


def run(root, scenario, seed, mode, lane, earliest, frontline=False):
    fixed = (scenario, seed) == (SPEC["scenario"], SPEC["seed"])
    location = root / ("fixed-" + lane if fixed else f"{scenario}-{seed}")
    dest = location / (mode if earliest == 1 else f"{mode}-{earliest}")
    if frontline:
        dest = dest.with_name(dest.name + "-front")
    dest.mkdir(parents=True, exist_ok=True)
    game = engine(scenario)
    if fixed:
        source = root / "prefix" / lane / "turn-151.json.gz"
        game.load_save(read(source), 0)
    else:
        config = read(ROOT / "docs/personnel-competition-v3075/opening.json")
        game.command("new", dict(config, seed=seed), 0)
        save = game.export_save(compact=True)
        write(dest / "opening.json.gz", save)
        game.load_save(save, game.revision)
    previous = world(game)
    monitor = Front(game, mode, fixed, earliest, frontline)
    history = []
    with ExitStack() as stack:
        monitor.install(stack)
        while game.state.turn <= SPEC["turns"] and game.state.phase != "finished":
            if fixed and (
                game.state.turn
                in (
                    151,
                    155,
                    156,
                    157,
                    158,
                    166,
                    170,
                    173,
                    174,
                    175,
                    176,
                    177,
                    178,
                    179,
                    180,
                )
                or monitor.acted
                and game.state.turn == monitor.acted[0]["turn"] + 1
            ):
                write(
                    dest / f"turn-{game.state.turn}.json.gz",
                    game.export_save(compact=True),
                )
            game.command("observe_turn", {}, game.revision)
            history.append(world(game))
    write(dest / "events.json.gz", monitor.events)
    write(dest / "offers.json.gz", monitor.quotes)
    write(dest / "terminal.json.gz", game.export_save(compact=True))
    to_json(
        dest / "run.json",
        dict(
            scenario=scenario,
            seed=seed,
            mode=mode,
            lane=lane,
            opening=previous,
            worlds=history,
            interventions=monitor.acted,
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("scenario")
    p.add_argument("seed", type=int)
    p.add_argument("mode", choices=("control", "local", "ordinary", "adjacent"))
    p.add_argument("--lane", choices=("neighbour", "normal"), default="neighbour")
    p.add_argument("--earliest", type=int, default=1)
    p.add_argument("--front-only", action="store_true")
    a = p.parse_args()
    run(a.root, a.scenario, a.seed, a.mode, a.lane, a.earliest, a.front_only)
