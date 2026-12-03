"""Replay the first purchase from the saved common boundary and follow real personnel choices on both sides."""

import argparse
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
from common import to_json
from remake import city_development, command_books, grain_relief
from remake import transport_coordination as scheduler
from remake.campaign import digest
from v3081_observe import engine
from v3086_results import read
from v3096_offers import inspect_city
from v3096_run import Monitor
from v3097_inputs import world
from v3098_forecast import project
from v3099_history import city_view


def inspect(root, arm):
    d = root / "history" / arm
    history = read(d / "run.json")
    g = engine("227-02")
    g.load_save(read(d / "turn-27.json.gz"), 0)
    facts = []
    signed = history["boundaries"][0]

    def note(kind, s, **r):
        facts.append(dict(kind=kind, turn=s.turn, **r))

    def assess(s):
        plan = scheduler._routing_plan(g, s, "wei")
        f = plan.cities["wudu"]
        return dict(
            meals=project(s, plan, "wudu"),
            zero=f.zero_in,
            can_develop=city_development.quote(
                g, s, "wudu", 343, "develop_land", "wei"
            ),
            who=city_view(g, s, "wudu"),
        )

    def phase(m, s, owner, phase, side):
        if (s.turn, owner, phase, side) != (27, "wei", "urgent", "after"):
            return
        before = assess(s)
        at = digest(g.to_dict(s))
        assert at == signed["world"]
        if arm == "local-front":
            gaps = [(r["ahead"], r["missing"]) for r in before["meals"] if r["missing"]]
            info, options = inspect_city(g, s, "wudu", meal_gaps=gaps)
            c = next(c for c in options if c.channel == "local")
            assert (c.load, c.gold, c.escorts) == (534, 4, (343,))
            m.pay(s, c, dict(phase=phase, side=side, world=at))
        note("purchase_boundary", s, world=at, before=before, after=assess(s))

    m = Monitor(g, None, arm, general=phase)
    investment = grain_relief.invest

    def invest(game, s, owner, outlook):
        if s.turn == 27 and owner == "wei":
            note(
                "grain_investment",
                s,
                city_in_later_set="wudu" in outlook[1],
                **assess(s)
            )
        return investment(game, s, owner, outlook)

    develop = city_development.execute

    def development(game, s, payload, owner):
        if payload["city"] != "wudu" or s.turn != 27:
            return develop(game, s, payload, owner)
        prior = city_view(game, s, "wudu")
        outcome = develop(game, s, payload, owner)
        note(
            "development",
            s,
            order=payload,
            before=prior,
            after=city_view(game, s, "wudu"),
            receipt=outcome,
        )
        return outcome

    attempt = g._attempt_defection

    def flag(s, c, actor, i):
        o = s.officers[i]
        origin = next(z for z in s.cities.values() if i in z.roster.officer_ids)
        if not ({"wudu", "yinping"} & {origin.id, c.id}):
            return attempt(s, c, actor, i)
        chance = max(
            5,
            min(
                75,
                50
                + (actor.profile.virtue - o.loyalty) // 2
                + (actor.profile.intellect - o.profile.intellect) // 4,
            ),
        )
        pre = dict(
            actor=actor.runtime_id,
            actor_name=g.person_name(s, actor.runtime_id),
            officer=i,
            name=g.person_name(s, i),
            origin=origin.id,
            target=c.id,
            force=o.troops,
            owner=c.owner,
            previous=o.faction_id,
            chance=chance,
            before_rng=[s.rng.state, s.rng.draws],
            gold=c.gold,
            books=command_books.remaining(s, c.owner),
        )
        result = attempt(s, c, actor, i)
        # Read the already settled roll; no preview or extra random draw.
        assert s.rng.draws == pre["before_rng"][1] + 1
        note(
            "political_attempt",
            s,
            **pre,
            after_rng=[s.rng.state, s.rng.draws],
            roll=s.rng.state % 100,
            success=o.faction_id == c.owner
        )
        return result

    with ExitStack() as st:
        m.install(st)
        st.enter_context(patch.object(grain_relief, "invest", invest))
        st.enter_context(patch.object(city_development, "execute", development))
        st.enter_context(patch.object(g, "_attempt_defection", flag))
        while g.state.turn <= 56:
            g.command("observe_turn", {}, g.revision)
            assert world(g) == history["worlds"][g.state.turn - 2]
    to_json(d / "decisions.json", facts)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("arm", choices=("control", "local-front"))
    a = p.parse_args()
    inspect(a.root, a.arm)
