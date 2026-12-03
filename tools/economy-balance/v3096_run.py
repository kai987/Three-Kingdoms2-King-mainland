"""Account at live city decisions, the real warehouse and actual overdue meals."""

import argparse, sys
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
from common import ROOT, to_json
from remake import (
    command_books,
    facilities,
    logistics,
    logistics_strategy,
    payroll,
    transport_coordination as scheduler,
)
from remake.campaign import City, digest
from v3081_observe import engine
from v3086_results import read
from v308_pairs import write
from v3096_inputs import SPEC
from v3096_offers import inspect_city


class Monitor:
    def __init__(self, game, case, mode, trigger=None, general=None):
        self.game = game
        self.case = case
        self.mode = mode
        self.trigger = trigger
        self.general = general
        self.live = None
        self.seen = set()
        self.quotes = []
        self.events = []
        self.acted = []
        self.cities = {case["city"]} if case else set()
        self.traced = set(self.cities)
        self.track_wallet = bool(case)

    def put(self, event_name, **row):
        self.events.append(dict(event=event_name, **row))

    def event(self, kind, r):
        if kind == "city_meal_settled":
            self.put("meal", **r)
        elif kind == "unit_meal_settled":
            f = r.get("refill") or {}
            req = min(f.get("requested_refill", 0), f.get("own_reserved_grain", 0))
            self.put(
                "ration",
                unit=r["unit_kind"],
                turn=r["event_turn"],
                owner=r["owner"],
                required=r["required_grain"],
                missing=r["missing_grain"],
                loss=r["losses"],
                claim=req,
                claim_paid=min(req, f.get("actual_received_grain", 0)),
            )
        elif kind == "road_march_transition" and r["action"] in (
            "departed",
            "city_received",
            "retreat_received",
        ):
            self.put(
                "march",
                turn=r["event_turn"],
                owner=r["owner"],
                unit=r["unit_id"],
                action=r["action"],
                source=r["source"],
                target=r["original_target"],
                bag=r["bag"],
                people=r["people"],
            )

    def scheduling(self, kind, r):
        if self.case and any(
            r.get(k) in self.traced
            for k in ("target", "source")
            if isinstance(r.get(k), str)
        ):
            if kind in (
                "candidate",
                "dispatch",
                "dispatch_failed",
                "receipt",
                "demand",
            ):
                self.put("scheduler", kind=kind, **r)

    def inspect(self, s, owner, phase, side):
        if self.case:
            key = self.case["city"]
            if s.turn > self.case["miss"] or s.cities[key].owner != owner:
                return
            targets = [key]
        elif self.general:
            return self.general(self, s, owner, phase, side)
        else:
            return
        for key in targets:
            info, options = inspect_city(self.game, s, key)
            info.update(
                phase=phase,
                side=side,
                world=digest(self.game.to_dict(s)),
                rng=[s.rng.state, s.rng.draws],
            )
            self.quotes.append(info)
            self.traced.update(info["source_cities"])
            from v3096_review import funds, next_gap

            plan = scheduler._routing_plan(self.game, s, owner)
            first = (
                info["gaps"][0][1]
                if info["gaps"]
                else info["next_meal_including_due_wages"]
            )
            proof, cash = funds(
                self.game, s, plan, s.cities[key], first, deadline=info["deadline"]
            )
            info["cashflow"] = proof
            info["immediate_core_gap"] = next_gap(s, plan, key)
            if self.acted or self.mode == "normal":
                continue
            if self.trigger and (s.turn, phase, side) != self.trigger:
                continue
            if not info["need_visible"]:
                continue
            candidate = next((c for c in options if c.channel == self.mode), None)
            if self.mode == "cashflow":
                candidate = cash
            elif self.mode == "cash_only":
                _, candidate = funds(
                    self.game,
                    s,
                    plan,
                    s.cities[key],
                    first,
                    deadline=info["deadline"],
                    cash_only=True,
                )
            elif self.mode == "last_meal":
                if (
                    (phase, side) != ("urgent", "after")
                    or not info["immediate_core_gap"]
                    or info["market_reason"] != "protected_treasury"
                ):
                    continue
                _, candidate = funds(
                    self.game, s, plan, s.cities[key], info["immediate_core_gap"]
                )
            if candidate:
                self.pay(s, candidate, info)

    def pay(self, s, c, at):
        source = s.cities[c.source]
        gold = source.gold
        stock = source.grain
        before = command_books.remaining(s, c.demand.owner)
        ok, _, reason = scheduler._commit(self.game, s, c)
        row = dict(
            turn=s.turn,
            phase=at["phase"],
            side=at["side"],
            source=c.source,
            target=c.target,
            owner=c.demand.owner,
            channel=c.channel,
            load=c.load,
            quoted_net=c.conservative_net,
            quoted_rations=c.rations,
            quoted_eta=c.conservative_arrival,
            deadline=c.demand.deadline,
            escorts=c.escorts,
            success=ok,
            reason=reason,
            books=before - command_books.remaining(s, c.demand.owner),
            source_grain_delta=source.grain - stock,
            gold_spent=gold - source.gold,
            world=at.get("world"),
        )
        if ok:
            assert row["books"] == c.command_books
            if c.channel == "local":
                assert (
                    row["source_grain_delta"] == c.load and row["gold_spent"] == c.gold
                )
            else:
                assert row["source_grain_delta"] == -c.load - c.rations
                row["convoy"] = s.extension["logistics"]["next_id"] - 1
            self.acted.append(row)
        self.put("intervention", **row)
        return ok

    def install(self, stack):
        observe = self.game._observe_turn

        def active(s, p):
            self.live = s
            return observe(
                s, p
            )  # The same command also settles payroll after observe_turn returns.

        stack.enter_context(patch.object(self.game, "_observe_turn", active))
        original = scheduler.run

        def scheduling(game, s, owner, phase):
            k = (s.turn, owner, phase)
            if k in self.seen:
                return original(game, s, owner, phase)
            self.seen.add(k)
            self.inspect(s, owner, phase, "before")
            result = original(game, s, owner, phase)
            self.inspect(s, owner, phase, "after")
            return result

        if self.case or self.general:
            stack.enter_context(patch.object(scheduler, "run", scheduling))
        if self.case:
            stack.enter_context(scheduler.observing(self.scheduling))
        stack.enter_context(logistics_strategy.observing(self.event))
        spend = command_books.spend

        def book(s, city, op, **kw):
            n = spend(s, city, op, **kw)
            if n:
                self.put(
                    "book",
                    turn=s.turn,
                    city=city.id,
                    owner=city.owner,
                    kind=op,
                    count=n,
                )
            return n

        stack.enter_context(patch.object(command_books, "spend", book))
        trade = facilities._settle_grain_trade

        def market(game, s, c, officer, direction, batches, grain, gold, rate, **kw):
            result = trade(
                game, s, c, officer, direction, batches, grain, gold, rate, **kw
            )
            self.put(
                "trade",
                turn=s.turn,
                city=c.id,
                owner=c.owner,
                direction=direction,
                grain=grain,
                gold=gold,
                rate=rate,
                officer=officer,
            )
            return result

        stack.enter_context(patch.object(facilities, "_settle_grain_trade", market))
        dock = logistics._event

        def shipment(game, s, kind, row, **kw):
            res = dock(game, s, kind, row, **kw)
            if kind in (
                "transport_departed",
                "transport_arrived",
                "transport_returned",
            ):
                values = kw.get("amounts") or row["cargo"]
                self.put(
                    "convoy",
                    turn=s.turn,
                    tick=(s.turn - 1) * 10,
                    action=kind,
                    reason=kw.get("reason"),
                    id=row["id"],
                    source=row["source"],
                    target=row["target"],
                    target_march=row["target_march"],
                    owner=row["owner"],
                    escorts=row["officers"].copy(),
                    grain=values["grain"],
                    status=row["status"],
                )
            return res

        stack.enter_context(patch.object(logistics, "_event", shipment))
        pay_city = payroll.pay_city

        def salaries(state, city, previous, shortfalls):
            receipts = pay_city(state, city, previous, shortfalls)
            if receipts:
                self.put(
                    "payroll",
                    turn=state.turn,
                    city=city.id,
                    owner=city.owner,
                    **{
                        k: sum(r[k] for r in receipts.values())
                        for k in ("gold", "gold_paid", "grain", "grain_paid")
                    },
                )
            return receipts

        stack.enter_context(patch.object(payroll, "pay_city", salaries))
        if self.track_wallet:
            assign = City.__setattr__

            def wallet(city, field, value):
                s = self.live
                key = getattr(city, "id", None)
                if (
                    field in ("grain", "gold")
                    and key in self.traced
                    and s
                    and s.cities.get(key) is city
                    and getattr(city, field) != value
                ):
                    fr = sys._getframe(1)
                    local = fr.f_locals
                    extras = {}
                    if fr.f_code.co_name == "_queue_march":
                        extras = dict(
                            kind=local["kind"],
                            target=local["target"].id,
                            officers=list(local["ids"]),
                        )
                    if fr.f_code.co_name == "_settle_grain_trade":
                        extras = dict(
                            direction=local["direction"],
                            grain=local["grain"],
                            gold=local["gold"],
                        )
                    self.put(
                        "wallet",
                        turn=s.turn,
                        day=s.day,
                        city=key,
                        owner=city.owner,
                        field=field,
                        before=getattr(city, field),
                        after=value,
                        service=fr.f_globals["__name__"] + "." + fr.f_code.co_name,
                        details=extras,
                    )
                return assign(city, field, value)

            stack.enter_context(patch.object(City, "__setattr__", wallet))


def simulate(
    source,
    scenario,
    out,
    end,
    mode,
    case=None,
    reference=(),
    trigger=None,
    general=None,
):
    out.mkdir(exist_ok=True, parents=True)
    g = engine(scenario)
    g.load_save(read(source), 0)
    m = Monitor(g, case, mode, trigger, general)
    worlds = []
    refs = {r["turn"]: r for r in reference}
    with ExitStack() as stack:
        if mode != "plain":
            m.install(stack)
        while g.state.turn <= end and g.state.phase != "finished":
            g.command("observe_turn", {}, g.revision)
            state = g.to_dict()
            r = dict(turn=state["turn"], world=digest(state), rng=state["rng"])
            if r["turn"] in refs and not m.acted:
                assert r == refs[r["turn"]], (case, mode, r["turn"])
            worlds.append(r)
            if case:
                write(out / f"turn-{g.state.turn}.json.gz", g.export_save(compact=True))
    write(out / "events.json.gz", m.events)
    write(out / "offers.json.gz", m.quotes)
    write(out / "terminal.json.gz", g.export_save(compact=True))
    to_json(
        out / "run.json",
        dict(
            mode=mode, worlds=worlds, interventions=m.acted, case=case, trigger=trigger
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("group", choices=["fixed", "holdout"])
    p.add_argument("name")
    p.add_argument(
        "mode",
        choices=[
            "normal",
            "local",
            "ordinary",
            "plain",
            "prepare",
            "review",
            "shadow",
            "neighbour",
            "cashflow",
            "last_meal",
            "cash_only",
        ],
    )
    p.add_argument("--at", nargs=3)
    p.add_argument("--label")
    a = p.parse_args()
    if a.group == "fixed":
        case = next(c for c in SPEC["fixed"] if c["name"] == a.name)
        d = a.root / "fixed" / a.name
        trigger = (int(a.at[0]), *a.at[1:]) if a.at else None
        simulate(
            d / "opening.json.gz",
            case["scenario"],
            d / (a.label or a.mode),
            case["end"],
            a.mode,
            case,
            read(d / "reference.json"),
            trigger,
        )
    else:
        seed = SPEC["holdout"][int(a.name)]
        d = a.root / "holdout" / (seed["scenario"] + "-" + str(seed["seed"]))
        d.mkdir(exist_ok=True, parents=True)
        if a.mode == "prepare":
            g = engine(seed["scenario"])
            g.command(
                "new",
                dict(
                    read(ROOT / "docs/personnel-competition-v3075/opening.json"),
                    seed=seed["seed"],
                ),
                0,
            )
            write(d / "opening.json.gz", g.export_save(compact=True))
        else:
            if a.mode in ("review", "shadow"):
                from v3096_review import review
            elif a.mode == "neighbour":
                from v3096_review import neighbour_review as review
            else:
                review = None
            simulate(
                d / "opening.json.gz",
                seed["scenario"],
                d / a.mode,
                SPEC["turns"],
                a.mode,
                general=review,
            )
