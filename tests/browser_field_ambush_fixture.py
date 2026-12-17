"""Controlled 234-02 grid saves. Only setup positions, learned tiers and allocations are staged."""

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "source"))
from remake import battle_grid, domestic, events
from remake.campaign import Campaign, Catalog, digest
from remake.officers import transfer_officers
from browser_soldier_fixture import _positions

ATTACKER, DEFENDER = 439, 343


def prepared(*, enabled=True, strength=700):
    game = Campaign(Catalog(ROOT / "game/data/campaigns/234-02.json"))
    options = {"field_ambush_rules_version": 310} if enabled else {}
    game.command("new", dict(faction="shu", seed=31, **options), 0)
    s = game.state
    origin, target = s.cities["hanzhong"], s.cities["fufeng"]
    # Bring a second qualified real strategist to the controlled opposing roster.
    transfer_officers(s.cities["yiyang"].roster, target.roster, [DEFENDER])
    # Fufeng now has ten stronger defenders. Exchange two existing
    # detachments so that the strategist takes a real deployment slot.
    strategist = s.officers[DEFENDER]
    strongest = max((s.officers[i] for i in target.roster.officer_ids), key=lambda o: o.troops)
    strategist.troops, strongest.troops = strongest.troops, strategist.troops
    for officer, city, amount in (
        (ATTACKER, origin, strength),
        (DEFENDER, target, strategist.troops),
    ):
        o = s.officers[officer]
        city.reserves += o.troops - amount
        assert city.reserves >= 0
        o.troops = amount
        o.experience, o.tier = 10000, 6
    domestic.synchronize(game, s)
    ids = [ATTACKER] + [
        i for i in origin.roster.officer_ids if i != ATTACKER and s.officers[i].troops
    ][:6]
    game._start_expanded_battle(s, origin, target, ids)
    battle = s.battle
    assert DEFENDER in {u["id"] for u in battle["defenders"]}
    grid = battle_grid._field(battle)["classes"]
    woods = [(x, y) for y, row in enumerate(grid) for x, t in enumerate(row) if t == 0]
    first = next(
        p
        for p in woods
        if 2 < p[0] < 20
        and 2 < p[1] < 16
        and any(
            (p[0] + dx, p[1] + dy) in woods
            for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]
        )
    )
    second = next(
        p for p in woods if max(abs(p[0] - first[0]), abs(p[1] - first[1])) >= 8
    )
    _positions(game, {ATTACKER: first, DEFENDER: second})
    s.extension["events"] = events.empty()
    game.validate(s)
    return game


def cast(game):
    b = game.state.battle
    return game.command(
        "tactic",
        dict(battle_id=b["id"], actor=ATTACKER, target=DEFENDER, tactic=11),
        game.revision,
    )


def export(out):
    out.mkdir(parents=True, exist_ok=True)
    meta = []
    for name, enabled in [("legacy", False), ("experimental", True)]:
        game = prepared(enabled=enabled)
        before = game.export_save()
        (out / f"{name}.json").write_text(
            json.dumps(before, ensure_ascii=False, separators=(",", ":"))
        )
        cast(game)
        result = game.export_save()
        (out / f"{name}-active.json").write_text(
            json.dumps(result, ensure_ascii=False, separators=(",", ":"))
        )
        meta.append(
            dict(
                name=name,
                actor=ATTACKER,
                target=DEFENDER,
                input=digest(before["state"]),
                cast=digest(result["state"]),
            )
        )
    # One public wait after the legacy active slot is compared with the old engine itself.
    g = prepared(enabled=False)
    cast(g)

    def scenario(name, game, kind, payload, *, actor=ATTACKER):
        before = game.export_save()
        game.command(kind, payload, game.revision)
        after = game.export_save()
        (out / f"{name}.json").write_text(
            json.dumps(before, ensure_ascii=False, separators=(",", ":"))
        )
        meta.append(
            dict(
                name=name,
                actor=actor,
                target=DEFENDER,
                input=digest(before["state"]),
                cast=digest(after["state"]),
                command=kind,
                payload=payload,
                rng=after["state"]["rng"],
            )
        )

    scenario("legacy-wait", g, "battle_wait", dict(battle_id=g.state.battle["id"]))
    g = prepared()
    cast(g)
    b = g.state.battle
    g._end_tactical_side(g.state)
    g._perform_battle_action(
        g.state,
        dict(kind="tactic", tactic=11, actor=DEFENDER, target=ATTACKER),
        "defenders",
        "attackers",
        finish=False,
        counter=True,
    )
    # Only end-side commands advance/expire the two paid records.
    g._end_tactical_side(g.state)
    for _ in range(3):
        b = g.state.battle
        b["extended"]["tactical"]["points"]["defenders"] = 0
        g.command("battle_wait", dict(battle_id=b["id"]), g.revision)
    b = g.state.battle
    slots = b["extended"]["field_ambushes"]
    assert len(slots) == 2 and all(r["remaining"] == 1 for r in slots.values())
    b["extended"]["tactical"]["points"]["defenders"] = 0
    scenario("expiry", g, "battle_wait", dict(battle_id=b["id"]))
    g = prepared()
    cast(g)
    b = g.state.battle
    field = battle_grid._field(b)["classes"]
    spot = b["extended"]["field_ambushes"]["attackers"]
    x, y = spot["x"], spot["y"]
    end = next(
        (cx, cy)
        for cx, cy in [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
        if field[cy][cx] == 0
    )
    # Hand the opposing seat to the test player at a reached grid boundary.
    # Reposition the setter far from its paid cell to distinguish a mobile source.
    far = next(
        (cx, cy)
        for cy, row in enumerate(field)
        for cx, v in enumerate(row)
        if v == 0 and max(abs(cx - x), abs(cy - y)) > 6
    )
    g.state.player = b["defender"]
    _positions(g, {ATTACKER: far, DEFENDER: (x, y)})
    for side in battle_grid.SIDES:
        for unit in b[side]:
            key = str(unit["id"])
            if tuple(b["extended"]["tactical"]["positions"][key].values()) == end:
                unoccupied = {
                    (v["x"], v["y"])
                    for v in b["extended"]["tactical"]["positions"].values()
                }
                free = next(
                    (cx, cy)
                    for cy, row in enumerate(field)
                    for cx, v in enumerate(row)
                    if v == 2 and (cx, cy) not in unoccupied
                )
                _positions(g, {unit["id"]: free})
    g._end_tactical_side(g.state)
    scenario(
        "trigger",
        g,
        "battle_move",
        dict(battle_id=b["id"], actor=DEFENDER, x=end[0], y=end[1]),
        actor=DEFENDER,
    )
    (out / "samples.json").write_text(json.dumps(meta, indent=2) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    export(p.parse_args().out)
