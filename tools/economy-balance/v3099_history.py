"""Authenticate both V3098 paths and record ordered decisions and actual RNG calls around the purchase."""

import argparse, hashlib, sys
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from common import ROOT, to_json
from remake import command_books
from remake.campaign import SeedRng, digest
from v3081_observe import engine
from v3086_results import read
from v308_pairs import write
from v3097_inputs import world
from v3098_run import Front

SPEC = read(ROOT / "docs/wudu-grain-v3099/protocol.json")
BASE = "raw/227-02-938101"


def city_view(game, s, key):
    c = s.cities[key]
    moving = game._march_ids(s)
    return dict(
        city=key,
        owner=c.owner,
        gold=c.gold,
        grain=c.grain,
        books=command_books.remaining(s, c.owner),
        roster=[
            dict(
                id=i,
                name=game.person_name(s, i),
                troops=s.officers[i].troops,
                acted=s.extension["officer_actions"].get(str(i)) == s.turn,
                moving=i in moving,
            )
            for i in c.roster.officer_ids
        ],
        rng=[s.rng.state, s.rng.draws],
    )


def props(frame):
    result = {}
    for depth in range(5):
        if frame is None:
            break
        args = frame.f_locals
        if frame.f_globals.get("__name__", "").startswith("remake."):
            for key in (
                "source",
                "target",
                "city",
                "ident",
                "target_id",
                "actor",
                "officer",
                "actor_id",
                "officer_id",
                "op",
                "method",
                "field",
                "direction",
                "grain",
                "gold",
                "batches",
                "mode",
            ):
                v = args.get(key)
                if hasattr(v, "runtime_id"):
                    v = v.runtime_id
                elif hasattr(v, "roster"):
                    v = v.id
                if type(v) in (str, int):
                    result.setdefault(key, v)
            choice = args.get("choice")
            if isinstance(choice, dict):
                for key in ("id", "actor", "method", "city"):
                    v = choice.get(key)
                    if type(v) in (str, int):
                        result.setdefault("choice_" + key, v)
        frame = frame.f_back
    return result


def history(parent, root, arm):
    d = parent / BASE / arm
    folder = root / "history" / arm
    folder.mkdir(parents=True, exist_ok=True)
    sums = dict(
        l.split("  ", 1)[::-1] for l in (parent / "SHA256SUMS").read_text().splitlines()
    )
    for file in ("opening.json.gz", "run.json", "events.json.gz"):
        assert (
            hashlib.sha256((d / file).read_bytes()).hexdigest()
            == sums[f"{BASE}/{arm}/{file}"]
        )
    ref = read(d / "run.json")
    g = engine("227-02")
    g.load_save(read(d / "opening.json.gz"), 0)
    tape = []
    draws = []
    boundaries = []
    worlds = []
    m = Front(g, "local" if arm == "local-front" else "control", False, 1, True)

    def record(s, kind, choice, *, injected=False):
        if 27 <= s.turn <= 39:
            tape.append(
                dict(
                    turn=s.turn,
                    kind=kind,
                    choice=choice,
                    injected=injected,
                    wudu=city_view(g, s, "wudu"),
                )
            )

    spending = command_books.spend

    def spend(s, city, kind, **kw):
        frame = sys._getframe(1)
        while not frame.f_globals.get("__name__", "").startswith("remake."):
            frame = frame.f_back
        q = props(frame)
        record(
            s,
            "book",
            dict(
                order=kind,
                at=city.id,
                owner=city.owner,
                caller=frame.f_code.co_name,
                params=q,
            ),
            injected=inside[0],
        )
        return spending(s, city, kind, **kw)

    draw = SeedRng.next

    def random(rng):
        s = m.live
        frame = sys._getframe(1)
        before = (rng.state, rng.draws)
        value = draw(rng)
        if s and s.rng is rng and 27 <= s.turn <= 39:
            draws.append(
                dict(
                    turn=s.turn,
                    caller=frame.f_globals["__name__"] + "." + frame.f_code.co_name,
                    params=props(frame),
                    before=before,
                    after=(rng.state, rng.draws),
                )
            )
        return value

    original = m.pay
    inside = [False]

    def payment(s, c, at):
        boundaries.append(
            dict(
                kind="extra_before",
                turn=s.turn,
                world=digest(g.to_dict(s)),
                who=city_view(g, s, "wudu"),
            )
        )
        inside[0] = True
        try:
            return original(s, c, at)
        finally:
            inside[0] = False
            boundaries.append(
                dict(
                    kind="extra_after",
                    turn=s.turn,
                    world=digest(g.to_dict(s)),
                    who=city_view(g, s, "wudu"),
                )
            )

    oldphase = m.general

    def phase(monitor, s, owner, stage, side):
        if (s.turn, owner, stage, side) == (27, "wei", "urgent", "after"):
            boundaries.append(
                dict(
                    kind="same_boundary",
                    turn=s.turn,
                    world=digest(g.to_dict(s)),
                    who=city_view(g, s, "wudu"),
                    tape_offset=len(tape),
                    rng_offset=len(draws),
                )
            )
        return oldphase(monitor, s, owner, stage, side)

    m.general = phase
    m.pay = payment
    with ExitStack() as st:
        st.enter_context(patch.object(command_books, "spend", spend))
        st.enter_context(patch.object(SeedRng, "next", random))
        m.install(st)
        for turn in range(1, 61):
            if turn in (26, 27, 28, 38, 39, 40, 44, 46, 47, 49, 53, 56, 57):
                write(folder / f"turn-{turn}.json.gz", g.export_save(compact=True))
            g.command("observe_turn", {}, g.revision)
            current = world(g)
            assert current == ref["worlds"][turn - 1], (arm, turn)
            worlds.append(current)
    write(folder / "actions.json.gz", tape)
    write(folder / "rng.json.gz", draws)
    write(folder / "events.json.gz", m.events)
    to_json(
        folder / "run.json",
        dict(arm=arm, worlds=worlds, boundaries=boundaries, interventions=m.acted),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("parent", type=Path)
    p.add_argument("root", type=Path)
    p.add_argument("arm", choices=SPEC["arms"])
    a = p.parse_args()
    history(a.parent, a.root, a.arm)
