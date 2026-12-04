"""Physical, single-opportunity meal counterfactuals; no game rule or save schema changes."""

import argparse
import sys
from contextlib import ExitStack
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from common import ROOT, to_json
from remake import (
    army_relief,
    command_books,
    march_supply,
    transport_candidates,
    transport_demands,
    transport_capacity,
    winter_travel,
)
from remake import transport_coordination as scheduler
from remake.logistics_rules import ceil_div
from v3081_observe import engine
from v3086_results import read
from v308_pairs import write
from v3093_quote import Accounts, escape
from v3094_budget import ledger
from v3096_run import Monitor
from v3097_inputs import world
from v3098_military import install as military
from v30910_history import SPEC, detail


def corridor(s, u):
    return u["mission"]["kind"] == "transfer" and any(
        s.cities[k].owner != u["owner"] for k in u["quote"]["path"][1:-1]
    )


class Replay(Monitor):
    def __init__(self, game, mode, scope):
        super().__init__(game, None, mode, general=self.stage)
        self.scope = scope
        self.days = []
        self.done = set()
        self.seen_node = set()
        self.actor = None

    def eligible(self, s, u):
        if u["owner"] == s.player or u["id"] in self.done:
            return False
        if self.scope is None:
            return not self.done and corridor(s, u)
        return (
            u["owner"] == "liu_zhang"
            and u["mission"]["departure_turn"] == 40
            and u["id"] in self.scope
        )

    def event(self, kind, row):
        if kind in ("road_march_transition", "relief_handoff"):
            self.put(
                "movement" if kind == "road_march_transition" else "handoff",
                **deepcopy(row),
            )
        if (
            self.scope is not None
            and kind == "unit_meal_settled"
            and row["unit_kind"] == "march"
            and row["unit_id"] in (189, 190)
            and row["owner"] == "liu_zhang"
        ):
            self.days.append(detail(self.live, row))
        super().event(kind, row)

    def consider_node(self, state, u, j):
        here = march_supply.current_city(j)
        if (
            not here
            or u is not j
            or u["status"] != "outbound"
            or not self.eligible(state, u)
        ):
            return
        path = j["quote"]["path"]
        i = path.index(here)
        if (
            not i
            or i >= len(path) - 1
            or state.cities[here].owner != u["owner"]
            or state.cities[path[i + 1]].owner == u["owner"]
            or (u["id"], here) in self.seen_node
        ):
            return
        self.seen_node.add((u["id"], here))
        # Price the next owned warehouse (or the posted destination), plus an affordable retreat
        # from there if reception fails. Use today's rights and known weather, never sampled risks.
        end = next(
            (
                n
                for n in range(i + 1, len(path))
                if state.cities[path[n]].owner == u["owner"]
            ),
            len(path) - 1,
        )
        q = self.game._quote(path[i : end + 1], j["quote"]["routes"][i:end])
        days, weight, closed = winter_travel.checkpoint_forecast(self.game, state, q)
        accounts = Accounts(self.game, state, u)
        store = accounts.city(here)
        floor = ledger(self.game, state, state.cities[here])
        free = max(
            0,
            store["stock"]
            - max(floor["required"], store["meal"], store["strategic_label"])
            - store["own_claim"]
            - store["other_staging"]
            - store["other_contracts"],
        )
        back = escape(
            self.game,
            state,
            u,
            accounts,
            path[end],
            here,
            calendar=(state.year, state.month, state.day),
            independent=False,
        )
        b = j["supply"]
        target = (
            ceil_div(
                march_supply.ration_units(state, u["officers"])
                * (weight + back["weight"])
                - b["credit_units"],
                march_supply.book_denominator(b),
            )
            if back and not closed and days is not None
            else 0
        )
        amount = max(
            0,
            min(
                target - b["remaining"],
                free,
                march_supply.LIMIT - b["remaining"],
                march_supply.LIMIT - b["received"],
            ),
        )
        before = b["remaining"]
        evidence = dict(
            unit=u["id"],
            turn=state.turn,
            tick=b["clock_tick"] + 1,
            source=here,
            owner=u["owner"],
            path=q["path"],
            forecast_days=days,
            forecast_weight=weight,
            back=back,
            store=store,
            protected=floor,
            target=target,
            bag=before,
            free=free,
            amount=amount,
        )
        self.quotes.append(evidence)
        if amount:
            city = state.cities[here]
            city.grain -= amount
            march_supply.receive(b, amount, "city", here, state.turn)
            assert (
                city.grain == store["stock"] - amount
                and b["remaining"] == before + amount
            )
            self.done.add(u["id"])
            self.acted.append(
                dict(
                    unit=u["id"],
                    turn=state.turn,
                    tick=b["clock_tick"] + 1,
                    owner=u["owner"],
                    source=here,
                    channel="node",
                    amount=amount,
                    stock_after=city.grain,
                    bag_after=b["remaining"],
                )
            )
            self.put("node_payment", **self.acted[-1])

    def stage(self, monitor, s, owner, phase, side):
        if (
            self.mode != "neighbour"
            or side != "after"
            or phase not in ("urgent", "followup", "elective")
        ):
            return
        units = {
            u["id"]
            for u in s.extension["travel"]["marches"]
            if u["owner"] == owner and self.eligible(s, u)
        }
        if not units:
            return
        army = army_relief.Planner(self.game, s, owner, coordinated=True)
        needs = [
            d
            for d in transport_demands.military(self.game, s, army, None)
            if d.target in units and d.remaining
        ]
        scan = None
        offers = []
        blockers = {}
        if needs:
            plan = scheduler._routing_plan(self.game, s, owner)
            scan = transport_candidates.Pass(
                self.game,
                s,
                owner,
                efficient=True,
                features=s.extension[scheduler.POOL]["features"],
            )
            books = command_books.remaining(s, owner)
            locked = {
                i
                for r in s.extension["ai_strategy"].get(owner, {}).get("orders", ())
                if r["march_id"] is None and r["departure_turn"] >= s.turn
                for i in r["officers"]
            }
            for c in scan._relief(needs, plan, army, None):
                signed = c.offer[0]
                if (
                    len(signed["quote"]["path"]) != 2
                    or c.command_books > books
                    or locked.intersection(c.escorts)
                    or c.conservative_net <= 0
                ):
                    continue
                offers.append(c)
            blockers = {d.key: dict(scan.failures[d.key]) for d in needs}
        if self.scope is not None or offers:
            self.quotes.append(
                dict(
                    turn=s.turn,
                    phase=phase,
                    owner=owner,
                    books=command_books.remaining(s, owner),
                    demands={str(i): vars(army.demands[i]) for i in sorted(units)},
                    windows={
                        str(i): [vars(w) for w in army.windows.get(i, ())]
                        for i in sorted(units)
                    },
                    blockers=blockers,
                    offers=[scheduler._row_view(c) for c in offers],
                )
            )
        if offers:
            c = min(
                offers,
                key=lambda k: (
                    k.conservative_arrival,
                    -k.conservative_net,
                    k.rations,
                    k.source,
                    k.demand.target,
                ),
            )
            if self.pay(s, c, dict(phase=phase, side=side)):
                self.done.add(c.demand.target)
                self.acted[-1]["unit"] = c.demand.target

    def install(self, stack):
        super().install(stack)
        military(self, stack)

        def terminal(kind, row):
            if kind == "terminal":
                self.put("terminal", **deepcopy(row))

        stack.enter_context(transport_capacity.observing(terminal))
        if self.mode != "node":
            return
        advance = march_supply.advance_unit
        day = winter_travel.day

        def process(g, s, u, j, *a, **kw):
            old = self.actor
            self.actor = (s, u, j) if kw.get("unit_kind", "march") == "march" else None
            try:
                return advance(g, s, u, j, *a, **kw)
            finally:
                self.actor = old

        def before_step(s, parts, pos, **kw):
            if (
                self.actor
                and self.actor[0] is s
                and sys._getframe(1).f_code is advance.__code__
                and kw["moving"]
                and not kw["on_leg"]
            ):
                self.consider_node(*self.actor)
            return day(s, parts, pos, **kw)

        stack.enter_context(patch.object(march_supply, "advance_unit", process))
        stack.enter_context(patch.object(winter_travel, "day", before_step))


def run(root, scenario, seed, mode, scope):
    fixed = seed == SPEC["seed"]
    folder = root / (f"fixed-{scope}" if fixed else f"{scenario}-{seed}") / mode
    folder.mkdir(parents=True, exist_ok=True)
    g = engine(scenario)
    if fixed:
        g.load_save(read(root / "history/adjacent/turn-39.json.gz"), 0)
    else:
        assert [scenario, seed] in SPEC["holdouts"]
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
    opening = world(g)
    m = Replay(
        g, mode, ({189, 190} if scope == "both" else {int(scope)}) if fixed else None
    )
    turns = []
    with ExitStack() as stack:
        m.install(stack)
        while (
            g.state.turn <= (80 if fixed else SPEC["turns"])
            and g.state.phase != "finished"
        ):
            if fixed and g.state.turn in (40, 41, 44, 46, 48, 50, 51, 54, 56, 60):
                write(
                    folder / f"turn-{g.state.turn}.json.gz", g.export_save(compact=True)
                )
            g.command("observe_turn", {}, g.revision)
            turns.append(world(g))
    write(folder / "events.json.gz", m.events)
    write(folder / "days.json.gz", m.days)
    write(folder / "offers.json.gz", m.quotes)
    write(folder / "terminal.json.gz", g.export_save(compact=True))
    to_json(
        folder / "run.json",
        dict(
            scenario=scenario,
            seed=seed,
            mode=mode,
            scope=scope,
            opening=opening,
            worlds=turns,
            actions=m.acted,
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("scenario")
    p.add_argument("seed", type=int)
    p.add_argument("mode", choices=("normal", "node", "neighbour"))
    p.add_argument("scope", nargs="?", default="both")
    a = p.parse_args()
    run(a.root, a.scenario, a.seed, a.mode, a.scope)
