"""Pair city meal decisions after actual gains/losses of troops through a political transfer."""

import argparse
from contextlib import ExitStack
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from common import ROOT, to_json
from remake import command_books, domestic, transport_capacity
from remake import transport_coordination as scheduler
from remake.campaign import digest
from remake.transport_allocation import order
from v3081_observe import engine
from v3086_results import read
from v308_pairs import write
from v3096_offers import connected, inspect_city
from v3096_run import Monitor
from v3097_inputs import world
from v3098_adjacent import additional
from v3098_forecast import project
from v3098_military import install as watch_military
from v3099_history import SPEC


def ration_plan(game, s, key):
    owner = s.cities[key].owner
    if owner == "neutral":
        return [], None
    plan = scheduler._routing_plan(game, s, owner)
    return project(s, plan, key), plan


def state_facts(game, s, key):
    forecast, plan = ration_plan(game, s, key)
    if not plan:
        return None
    c = s.cities[key]
    b = plan.budgets[key]
    return dict(
        city=key,
        owner=c.owner,
        stock=c.grain,
        gold=c.gold,
        active=b["active"],
        books=command_books.remaining(s, c.owner),
        committed=b["reserved_grain"],
        wages=b["wage_grain"],
        front=b["front"],
        meals=forecast,
        incoming=plan.cities[key].convoy_receipts,
    )


def no_longer_needed(s, candidate, loss, rows, plan):
    """A removed meal forecast is not grounds to recall food or skip military/payroll protection."""
    d = candidate.demand
    if (
        d.kind != "city"
        or d.gold
        or candidate.channel not in ("local", "ordinary", "granary", "regional")
    ):
        return "other_purpose"
    if d.created > loss["turn"] or d.original_deadline not in loss["removed"]:
        return "no_matching_old_meal"
    if any(r["missing"] or r["wage_paid"] < r["wages"] for r in rows):
        return "outstanding_meal_or_payroll"
    if plan.commitments.amount(d.target, "grain") > s.cities[d.target].grain:
        return "unfunded_commitment"
    return "obsolete_unpaid_order"


class Study(Monitor):
    def __init__(self, g, mode, fixed, key):
        super().__init__(g, None, mode, general=self.stage)
        self.fixed = fixed
        self.key = key
        self.gains = {}
        self.losses = {}
        self.current = None
        self.omission = None
        self.track_wallet = True
        self.traced = ({key} | connected(g, g.state, key)) if fixed else set()

    def event(self, kind, r):
        if kind == "road_march_transition":
            self.put("movement", **deepcopy(r))
        super().event(kind, r)

    def stage(self, m, s, owner, phase, side):
        active = (phase, side) == ("urgent", "after")
        if self.fixed:
            keys = [self.key] if s.cities[self.key].owner == owner else []
        elif active and not self.acted:
            keys = sorted(
                k
                for (o, k), t in self.gains.items()
                if o == owner and s.cities[k].owner == o and s.turn - t < SPEC["watch"]
            )
        else:
            keys = []
        for k in keys:
            self.offer(s, k, phase, side, active)

    def offer(self, s, key, phase, side, active):
        c = s.cities[key]
        owner = c.owner
        eligible = (owner, key) in self.gains and s.turn - self.gains[
            owner, key
        ] < SPEC["watch"]
        if not self.fixed and (not eligible or self.acted or self.mode == "loss"):
            return
        rows, plan = ration_plan(self.game, s, key)
        gaps = [(r["ahead"], r["missing"]) for r in rows if r["missing"]]
        if not self.fixed and not gaps:
            return
        proof, prices = inspect_city(self.game, s, key, plan=plan, meal_gaps=gaps)
        books = proof["books"] - proof["committed_sortie_books"]
        granaries, blocks = (
            additional(self.game, s, plan, key, gaps, books) if gaps else ([], {})
        )
        prices = sorted(prices + granaries, key=lambda q: order(q, efficient=True))
        war = {
            i
            for row in s.extension["ai_strategy"].get(owner, {}).get("orders", ())
            if row["march_id"] is None and row["departure_turn"] >= s.turn
            for i in row["officers"]
        }
        prices = [
            q
            for q in prices
            if not war.intersection(q.escorts) and q.command_books <= books
        ]
        proof.update(
            phase=phase,
            side=side,
            turn=s.turn,
            eligible=eligible,
            front=plan.budgets[key]["front"],
            timeline=rows,
            granary_blockers=blocks,
            protected_officers=sorted(war, key=str),
            available_options=[
                dict(
                    channel=q.channel,
                    source=q.source,
                    load=q.load,
                    net=q.conservative_net,
                    eta=q.conservative_arrival,
                    deadline=q.demand.deadline,
                    escorts=q.escorts,
                    rations=q.rations,
                    gold=q.gold,
                )
                for q in prices
            ],
        )
        # Store full state witnesses only where the paired action can actually be taken, or at the historical join.
        if eligible and active and prices or phase == "personnel":
            proof["world"] = digest(self.game.to_dict(s))
            proof["rng"] = [s.rng.state, s.rng.draws]
        self.quotes.append(proof)
        channels = ("ordinary", "granary") if self.mode == "adjacent" else (self.mode,)
        winner = next((q for q in prices if q.channel in channels), None)
        if (
            eligible
            and active
            and gaps
            and winner
            and not self.acted
            and (self.fixed or plan.budgets[key]["front"])
        ):
            self.traced.update((key, winner.source))
            self.pay(s, winner, proof)

    def install(self, stack):
        super().install(stack)
        watch_military(self, stack)
        attempt = self.game._attempt_defection

        def defect(s, c, actor, i):
            officer = s.officers[i]
            troops = officer.troops
            origin = next(
                city for city in s.cities.values() if i in city.roster.officer_ids
            )
            old = origin.owner
            watch = troops > 0 and (not self.fixed or self.key in (c.id, origin.id))
            prior = state_facts(self.game, s, origin.id) if watch else None
            before = s.rng.draws
            result = attempt(s, c, actor, i)
            if watch and officer.faction_id == c.owner and old != c.owner:
                receiving = state_facts(self.game, s, c.id)
                departing = state_facts(self.game, s, origin.id)
                current = (
                    {r["meal_turn"]: r["missing"] for r in departing["meals"]}
                    if departing
                    else {}
                )
                removed = [
                    r["meal_turn"] * 10
                    for r in prior["meals"]
                    if r["missing"] > 0 and current.get(r["meal_turn"]) == 0
                ]
                self.losses[old, origin.id] = dict(turn=s.turn, removed=removed)
                self.put(
                    "transfer",
                    turn=s.turn,
                    officer=i,
                    name=self.game.person_name(s, i),
                    actor=actor.runtime_id,
                    troops=troops,
                    source=origin.id,
                    target=c.id,
                    old_owner=old,
                    owner=c.owner,
                    draws=s.rng.draws - before,
                    prior=prior,
                    after_loss=departing,
                    after_gain=receiving,
                    removed=removed,
                )
                if not self.fixed or (
                    c.id == self.key and i == SPEC["fixed"][3] and s.turn == 39
                ):
                    self.gains[c.owner, c.id] = s.turn
                    self.current = c.id
            return result

        stack.enter_context(patch.object(self.game, "_attempt_defection", defect))
        original = domestic._personnel

        def personnel(game, s, c, choice=None):
            self.current = None
            result = original(game, s, c, choice)
            key, self.current = self.current, None
            if key == c.id and (self.fixed or self.mode != "loss" and not self.acted):
                self.offer(s, key, "personnel", "after", True)
            return result

        stack.enter_context(patch.object(domestic, "_personnel", personnel))
        selection = scheduler.select

        def choose(rows, books, **kwargs):
            q = selection(rows, books, **kwargs)
            s = self.live
            if q is None or s is None:
                return q
            ident = (q.demand.owner, q.target)
            loss = self.losses.get(ident)
            if (
                not loss
                or s.turn - loss["turn"] >= SPEC["watch"]
                or q.target not in s.cities
            ):
                return q
            if q.demand.kind != "city":
                self.put(
                    "loss_other_purpose",
                    turn=s.turn,
                    city=q.target,
                    purpose=q.demand.kind,
                )
                return q
            values, plan = ration_plan(self.game, s, q.target)
            if not plan:
                return q
            reason = no_longer_needed(s, q, loss, values, plan)
            sig = [q.demand.episode, q.demand.original_deadline, loss["turn"]]
            omit = (
                self.mode == "loss"
                and reason == "obsolete_unpaid_order"
                and self.omission in (None, sig)
            )
            self.put(
                "loss_quote",
                turn=s.turn,
                city=q.target,
                source=q.source,
                owner=q.demand.owner,
                channel=q.channel,
                episode=q.demand.episode,
                deadline=q.demand.original_deadline,
                loss=loss,
                load=q.load,
                reason=reason,
                omit=omit,
            )
            if not omit:
                return q
            self.omission = sig
            return selection(
                [x for x in rows if x.demand.episode != q.demand.episode],
                books,
                **kwargs,
            )

        stack.enter_context(patch.object(scheduler, "select", choose))

        def terminal(kind, r):
            if kind == "terminal":
                self.put("terminal", **deepcopy(r))

        stack.enter_context(transport_capacity.observing(terminal))


def run(root, scenario, seed, mode, lane, start=39):
    fixed = (scenario, seed) == tuple(SPEC["fixed"][:2])
    folder = root / (f"fixed-{lane}" if fixed else f"{scenario}-{seed}") / mode
    if start != 39:
        assert fixed and start == 40 and lane == "local-front"
        folder = folder.with_name(mode + "-reload")
    folder.mkdir(exist_ok=True, parents=True)
    g = engine(scenario)
    if fixed:
        g.load_save(read(root / "history" / lane / f"turn-{start}.json.gz"), 0)
    else:
        g.command(
            "new",
            dict(
                read(ROOT / "docs/personnel-competition-v3075/opening.json"), seed=seed
            ),
            0,
        )
        save = g.export_save(compact=True)
        write(folder / "opening.json.gz", save)
        g.load_save(save, g.revision)
    m = Study(g, mode, fixed, "wudu")
    opening = world(g)
    history = []
    if start == 40:
        ident = SPEC["fixed"][3]
        assert (
            ident in g.state.cities[m.key].roster.officer_ids
            and g.state.officers[ident].faction_id == "wei"
        )
        m.gains["wei", m.key] = 39
    with ExitStack() as stack:
        m.install(stack)
        while (
            g.state.turn <= (60 if fixed else SPEC["turns"])
            and g.state.phase != "finished"
        ):
            if fixed and (
                g.state.turn
                in (
                    39,
                    40,
                    41,
                    44,
                    45,
                    46,
                    47,
                    48,
                    49,
                    50,
                    51,
                    52,
                    53,
                    54,
                    55,
                    56,
                    57,
                    58,
                )
                or m.acted
                and g.state.turn == m.acted[0]["turn"] + 1
            ):
                write(
                    folder / f"turn-{g.state.turn}.json.gz", g.export_save(compact=True)
                )
            g.command("observe_turn", {}, g.revision)
            history.append(world(g))
    write(folder / "events.json.gz", m.events)
    write(folder / "offers.json.gz", m.quotes)
    write(folder / "terminal.json.gz", g.export_save(compact=True))
    to_json(
        folder / "run.json",
        dict(
            mode=mode,
            scenario=scenario,
            seed=seed,
            opening=opening,
            worlds=history,
            actions=m.acted,
            omission=m.omission,
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("scenario")
    p.add_argument("seed", type=int)
    p.add_argument("mode", choices=("control", "local", "adjacent", "loss"))
    p.add_argument("--lane", default="local-front", choices=SPEC["arms"])
    p.add_argument("--start", type=int, choices=(39, 40), default=39)
    a = p.parse_args()
    run(a.root, a.scenario, a.seed, a.mode, a.lane, a.start)
