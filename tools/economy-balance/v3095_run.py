"""Observe real AI orders and replay the actual city settlement in a headless campaign."""

import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
from common import ROOT, to_json
from remake import (
    city_development as dev,
    city_economy as food,
    command_books,
    facilities,
    logistics_strategy,
)
from remake.campaign import digest
from v3081_observe import engine
from v3086_results import read
from v308_pairs import write
from v3095_policy import Decisions, instrument

SPEC = read(ROOT / "docs/population-meal-check-v3095/protocol.json")


class Audit:
    def __init__(self, game, out, mode, focus, forced, screen):
        self.game, self.out, self.screen = game, out, screen
        self.ai = Decisions(mode, focus, forced)
        self.events = []
        self.matches = []
        self.worlds = []
        self.live = None
        self.actions = {}

    def event(self, kind, r):
        if kind == "city_meal_settled":
            self.events.append(dict(event="meal", **r))
            if not r["missing_grain"]:
                return
            marks = self.actions.get((r["event_turn"], r["city"]), [])
            actual = [x for x in marks if x.get("actual_gain", 0) > 0]
            if not actual:
                return
            city = r["city"]
            pop = r["population"]
            s = self.live
            town = food.town_level(self.game, s, city)
            mil = food.garrison_grain_cost(
                self.game.catalog.data,
                city,
                r["event_year"],
                r["event_month"],
                r["active_garrison"],
                r["reserve_troops"],
            )

            def due(p):
                return food.turn_rations(
                    food.civilian_grain(p, town, state=s) + mil,
                    {11: 1, 21: 2, 1: 3}[r["event_day"]],
                )

            assert due(pop) == r["required_grain"]
            gain = sum(x["actual_gain"] for x in actual)
            prev = due(max(0, pop - gain))
            if prev > r["grain_before_settlement"]:
                return
            identity = all(x["owner"] == r["owner"] for x in actual)
            chain = actual[-1]["population"] + actual[-1]["actual_gain"] == pop and all(
                x["population"] + x["actual_gain"] == y["population"]
                for x, y in zip(actual, actual[1:])
            )
            match = dict(
                city=city,
                turn=r["event_turn"],
                owner=r["owner"],
                tick=r["settlement_tick"],
                population=pop,
                indices=[x["index"] for x in actual],
                charged_population_gain=gain,
                due_without_gain=prev,
                indices_individually_sufficient=[
                    x["index"]
                    for x in actual
                    if due(pop - x["actual_gain"]) <= r["grain_before_settlement"]
                ],
                due=r["required_grain"],
                stock=r["grain_before_settlement"],
                unpaid=r["missing_grain"],
                same_owner=identity,
                continuous_population=chain,
            )
            self.matches.append(match)
            if self.screen:
                assert self.game.state.turn == r["event_turn"]
                cp = self.out / f"before-{r['event_turn']}.json.gz"
                if not cp.exists():
                    write(cp, self.game.export_save(compact=True))
        elif kind == "unit_meal_settled" and r["unit_kind"] == "march":
            f = r.get("refill") or {}
            claimed = min(f.get("requested_refill", 0), f.get("own_reserved_grain", 0))
            self.events.append(
                dict(
                    event="army",
                    turn=r["event_turn"],
                    id=r["unit_id"],
                    loss=r["losses"],
                    missing=r["missing_grain"],
                    due=r["required_grain"],
                    claim=claimed,
                    claim_paid=min(claimed, f.get("actual_received_grain", 0)),
                )
            )
        elif kind == "road_march_transition" and r["action"] in (
            "departed",
            "city_received",
            "retreat_received",
        ):
            self.events.append(
                dict(
                    event="march",
                    turn=r["event_turn"],
                    id=r["unit_id"],
                    action=r["action"],
                    source=r["source"],
                    target=r["original_target"],
                    owner=r["owner"],
                )
            )

    def install(self, hooks):
        hooks.enter_context(patch.object(dev, "auto_turn", instrument(self.ai)))
        orig_done = self.ai.done

        def done(state, key, details):
            orig_done(state, key, details)
            self.actions.setdefault((state.turn, key), []).append(self.ai.last)

        hooks.enter_context(patch.object(self.ai, "done", done))
        settle = food.settle_turn_grain

        def meal(game, state):
            self.live = state
            try:
                return settle(game, state)
            finally:
                self.live = None

        hooks.enter_context(patch.object(food, "settle_turn_grain", meal))
        trade = facilities._settle_grain_trade

        def pay(game, state, city, actor, direction, batches, grain, gold, rate, **kw):
            result = trade(
                game, state, city, actor, direction, batches, grain, gold, rate, **kw
            )
            self.events.append(
                dict(
                    event="trade",
                    turn=state.turn,
                    city=city.id,
                    owner=city.owner,
                    direction=direction,
                    grain=grain,
                    gold=gold,
                    rate=rate,
                )
            )
            return result

        hooks.enter_context(patch.object(facilities, "_settle_grain_trade", pay))
        spend = command_books.spend

        def receipt(state, city, kind, **kw):
            amount = spend(state, city, kind, **kw)
            if amount:
                self.events.append(
                    dict(
                        event="book",
                        turn=state.turn,
                        owner=city.owner,
                        city=city.id,
                        kind=kind,
                        amount=amount,
                    )
                )
            return amount

        hooks.enter_context(patch.object(command_books, "spend", receipt))
        hooks.enter_context(logistics_strategy.observing(self.event))


def run(
    source,
    scenario,
    end,
    mode,
    out,
    *,
    focus=None,
    forced=None,
    screen=False,
    reference=None,
    saves=False,
):
    out.mkdir(parents=True, exist_ok=True)
    game = engine(scenario)
    game.load_save(read(source), 0)
    monitor = Audit(game, out, mode, focus, forced, screen)
    refs = {r["turn"]: r for r in reference or []}
    with ExitStack() as hooks:
        if mode != "plain":
            monitor.install(hooks)
        while game.state.turn <= end and game.state.phase != "finished":
            game.command("observe_turn", {}, game.revision)
            state = game.to_dict()
            step = dict(turn=game.state.turn, world=digest(state), rng=state["rng"])
            if step["turn"] in refs:
                assert step == refs[step["turn"]], step["turn"]
            if saves:
                write(
                    out / f"turn-{game.state.turn}.json.gz",
                    game.export_save(compact=True),
                )
            monitor.worlds.append(step)
    write(out / "events.json.gz", monitor.events)
    write(out / "orders.json.gz", monitor.ai.decisions)
    write(out / "opportunities.json.gz", monitor.ai.opportunities)
    write(out / "terminal.json.gz", game.export_save(compact=True))
    to_json(
        out / "run.json",
        dict(
            mode=mode,
            focus=focus,
            forced=forced,
            worlds=monitor.worlds,
            matches=monitor.matches,
            remaining_retries=[list(k) + [v] for k, v in monitor.ai.retry.items()],
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("group", choices=["fixed", "screen", "holdout"])
    p.add_argument("index", type=int)
    p.add_argument("mode", choices=["normal", "defer", "buy", "plain", "prepare"])
    a = p.parse_args()
    d = a.root
    if a.group == "fixed":
        label = ("experiment", "formal")[a.index]
        path = d / "fixed" / label
        ref = read(path / "reference.json") if a.mode == "normal" else []
        run(
            path / "opening.json.gz",
            "208-10",
            104,
            a.mode,
            path / a.mode,
            focus=("cangwu", 92),
            reference=ref,
            saves=True,
        )
    else:
        scenario, seed = SPEC[a.group][a.index]
        path = d / a.group / f"{scenario}-{seed}"
        path.mkdir(parents=True, exist_ok=True)
        source = path / "opening.json.gz"
        if a.mode == "prepare":
            g = engine(scenario)
            g.command(
                "new",
                dict(
                    read(ROOT / "docs/personnel-competition-v3075/opening.json"),
                    seed=seed,
                ),
                0,
            )
            write(source, g.export_save(compact=True))
        else:
            ref = path / "reference.json"
            run(
                source,
                scenario,
                180,
                a.mode,
                path / a.mode,
                screen=a.mode == "normal",
                reference=read(ref) if a.mode == "normal" and ref.exists() else [],
            )
