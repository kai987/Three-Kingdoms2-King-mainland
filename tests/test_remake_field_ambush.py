"""Opt-in two-sided grid ambushes through real battle commands and save envelopes."""

from copy import deepcopy
import unittest

from browser_field_ambush_fixture import ATTACKER, DEFENDER, cast, prepared
from browser_soldier_fixture import _positions
from remake import (
    battle_allegiance,
    battle_experience_v1,
    battle_grid,
    field_ambush,
    treasures,
)
from remake.campaign import Campaign
from remake.campaign_expansion import TACTICS
from remake.errors import GameError


def soldier(b, side, ident):
    return next(u for u in b[side] if u["id"] == ident)


def clone(g, compact=False):
    result = Campaign(g.catalog)
    result.load_save(g.export_save(compact=compact), 0)
    return result


def defend(g):
    b = g.state.battle
    g._end_tactical_side(g.state)
    decision = dict(kind="tactic", actor=DEFENDER, target=ATTACKER, tactic=11)
    assert g._perform_battle_action(
        g.state, decision, "defenders", "attackers", finish=False, counter=True
    )
    return b


class FieldAmbushTests(unittest.TestCase):
    def test_paid_command_and_denials(self):
        for n in [99, 100, 101, 700]:
            with self.subTest(n=n):
                g = prepared(strength=n)
                before = g.export_save()
                rev = g.revision
                for _ in range(2):
                    g.view()
                self.assertEqual(before, g.export_save())
                if n == 99:
                    with self.assertRaises(GameError):
                        cast(g)
                    self.assertEqual(before, g.export_save())
                    continue
                cast(g)
                b = g.state.battle
                self.assertEqual(
                    b["extended"][field_ambush.SLOTS]["attackers"]["remaining"], 5
                )
                self.assertEqual(soldier(b, "attackers", ATTACKER)["troops"], n - 100)
                self.assertEqual(g.to_dict()["rng"], before["state"]["rng"])
                self.assertEqual(
                    b["extended"]["tactical"]["points"]["attackers"],
                    before["state"]["battle"]["extended"]["tactical"]["points"][
                        "attackers"
                    ]
                    - battle_grid.TACTIC_COSTS[11],
                )
                self.assertEqual(clone(g, True).to_dict(), g.to_dict())
                after = g.export_save()
                with self.assertRaises(GameError):
                    cast(g)
                with self.assertRaises(GameError):
                    g.command(
                        "tactic",
                        dict(
                            battle_id=b["id"],
                            actor=ATTACKER,
                            target=DEFENDER,
                            tactic=11,
                        ),
                        rev,
                    )
                self.assertEqual(after, g.export_save())
                expenses = [
                    e
                    for e in b["extended"][battle_experience_v1.FIELD]["events"]
                    if e.get("cause") == "ambush_deployment"
                ]
                self.assertEqual(
                    [(e["amount"], e["target"]) for e in expenses], [(100, ATTACKER)]
                )

    def test_two_sides_fixed_forest_and_single_hit_even_after_reload(self):
        g = prepared()
        cast(g)
        b = defend(g)
        slots = b["extended"][field_ambush.SLOTS]
        self.assertEqual(set(slots), set(battle_grid.SIDES))
        trap = slots["attackers"].copy()
        self.assertEqual(slots["defenders"]["actor"], DEFENDER)
        d = soldier(b, "defenders", DEFENDER)
        self.assertEqual(d["troops"], d["start"] - 100)
        forest = battle_grid._field(b)["classes"]
        center = (trap["x"], trap["y"])
        far = next(
            (x, y)
            for y, row in enumerate(forest)
            for x, v in enumerate(row)
            if v == 0 and max(abs(x - center[0]), abs(y - center[1])) > 5
        )
        near = next(
            (x, y)
            for y, row in enumerate(forest)
            for x, v in enumerate(row)
            if v == 0 and max(abs(x - center[0]), abs(y - center[1])) == 2
        )
        outside = next(
            (x, y)
            for y, row in enumerate(forest)
            for x, v in enumerate(row)
            if v == 0 and max(abs(x - center[0]), abs(y - center[1])) == 3
        )
        off = next(
            (x, y)
            for y, row in enumerate(forest)
            for x, v in enumerate(row)
            if v != 0 and max(abs(x - center[0]), abs(y - center[1])) <= 2
        )
        _positions(g, {ATTACKER: far})
        before = d["troops"]
        for point in (far, outside, off):
            _positions(g, {DEFENDER: point})
            g._trigger_ambush(g.state, d, "defenders")
            self.assertEqual(d["troops"], before)
        _positions(g, {DEFENDER: near})
        other = clone(g, True)
        for game in (g, other):
            victim = soldier(game.state.battle, "defenders", DEFENDER)
            for _ in range(2):
                game._trigger_ambush(game.state, victim, "defenders")
            self.assertEqual(
                victim["troops"],
                before - 2 * game.state.officers[ATTACKER].profile.intellect,
            )
            self.assertEqual(
                set(game.state.battle["extended"][field_ambush.SLOTS]), {"defenders"}
            )
        self.assertEqual(g.to_dict(), other.to_dict())

    def test_zero_soldier_setter_and_move_across_forest(self):
        g = prepared(strength=100)
        cast(g)
        b = g.state.battle
        trap = b["extended"][field_ambush.SLOTS]["attackers"]
        # Original officer slot is retained at 0, while the army still fields other units.
        g._end_tactical_side(g.state)
        origin = (trap["x"], trap["y"])
        target = soldier(b, "defenders", DEFENDER)
        point = next(
            (x, y)
            for y, row in enumerate(battle_grid._field(b)["classes"])
            for x, v in enumerate(row)
            if v == 0 and max(abs(x - origin[0]), abs(y - origin[1])) == 1
        )
        p = (point[0] + 1, point[1])
        if p == origin:
            p = (point[0] - 1, point[1])
        _positions(g, {DEFENDER: p})
        prior = target["troops"]
        g._execute_battle_move(g.state, target, *point, "defenders", "attackers")
        self.assertLess(target["troops"], prior)
        self.assertNotIn("attackers", b["extended"][field_ambush.SLOTS])
        self.assertEqual(clone(g).to_dict(), g.to_dict())

    def test_intermediate_cell_fires_once_when_command_finishes_outside_radius(self):
        game = prepared()
        cast(game)
        state, battle = game.state, game.state.battle
        game._end_tactical_side(state)
        actor = soldier(battle, "defenders", DEFENDER)
        trap = battle["extended"][field_ambush.SLOTS]["attackers"]
        grid = battle_grid._field(battle)["classes"]

        def covered(point):
            x, y = point["x"], point["y"]
            return grid[y][x] == 0 and max(abs(x - trap["x"]), abs(y - trap["y"])) <= 2

        # Pick an affordable real command that crosses a trigger cell, yet ends outside it.
        _positions(game, {DEFENDER: (trap["x"] + 1, trap["y"])})
        _, distances, _ = battle_grid._paths(state, battle, DEFENDER)
        chosen = None
        for (x, y), cost in sorted(distances.items(), key=lambda r: r[1]):
            if cost > battle["extended"]["tactical"]["points"]["defenders"]:
                break
            if not cost or max(abs(x - trap["x"]), abs(y - trap["y"])) <= 2:
                continue
            quote = battle_grid.move_quote(game, state, battle, actor, x, y)
            if any(covered(p) for p in quote["path"][1:-1]):
                chosen = quote
                break
        self.assertIsNotNone(chosen)
        before = actor["troops"]
        game._execute_battle_move(
            state, actor, **chosen["to"], own="defenders", foe="attackers"
        )
        self.assertEqual(
            battle["extended"]["tactical"]["positions"][str(DEFENDER)], chosen["to"]
        )
        self.assertEqual(
            actor["troops"], before - 2 * state.officers[ATTACKER].profile.intellect
        )
        self.assertNotIn("attackers", battle["extended"][field_ambush.SLOTS])

    def test_interrupted_placement_cannot_overdraw_or_claim_an_existing_payment(self):
        game = prepared(strength=260)
        b = defend(game)
        game._end_tactical_side(game.state)
        trap = b["extended"][field_ambush.SLOTS]["defenders"]
        _positions(
            game,
            {ATTACKER: (trap["x"], trap["y"]), DEFENDER: (trap["x"] + 1, trap["y"])},
        )
        cast(game)
        b = game.state.battle
        unit = soldier(b, "attackers", ATTACKER)
        self.assertTrue(0 < unit["troops"] < 100)
        self.assertEqual(
            unit["troops"], 260 - 2 * game.state.officers[DEFENDER].profile.intellect
        )
        self.assertEqual(b["extended"][field_ambush.SLOTS], {})
        self.assertTrue(any("設伏未成" in r for r in b["log"]))
        self.assertEqual(clone(game).to_dict(), game.to_dict())

    def test_expiry_once_per_complete_day_and_readback(self):
        g = prepared()
        cast(g)
        b = defend(g)
        for scan in range(1, 6):
            if scan > 1:
                g._end_tactical_side(g.state)
                self.assertEqual(
                    b["extended"][field_ambush.SLOTS]["attackers"]["remaining"],
                    6 - scan,
                )
            treasures.synchronize(g, g.state)
            pre = clone(g, compact=bool(scan % 2))
            for game in (g, pre):
                game._end_tactical_side(game.state)
            self.assertEqual(g.to_dict(), pre.to_dict())
            self.assertEqual(b["round"], 1 + scan)
            for row in b["extended"][field_ambush.SLOTS].values():
                self.assertEqual(row["remaining"], 5 - scan)
        self.assertEqual(b["extended"][field_ambush.SLOTS], {})
        self.assertEqual(sum("伏兵到期" in s for s in b["log"]), 2)
        self.assertEqual(soldier(b, "attackers", ATTACKER)["troops"], 600)

    def test_ai_actually_selects_and_pays_the_same_forest_price(self):
        from campaign_fixtures import stage_battle_troops
        from remake import tactical_ai

        game = prepared()
        cast(game)
        s, b = game.state, game.state.battle
        game._end_tactical_side(s)
        actor = soldier(b, "defenders", DEFENDER)
        stage_battle_troops(b, actor, 700)

        def decide():
            return tactical_ai.choose_action(
                s,
                b,
                "defenders",
                "attackers",
                game.catalog.map_cities[b["target"]]["terrain"],
                TACTICS,
                game=game,
                allowed_actors={DEFENDER},
            )

        prior = deepcopy(s.rng)
        choice = decide()
        self.assertEqual(choice["tactic"], 11)
        self.assertEqual(actor["troops"], 700)
        self.assertTrue(
            game._perform_battle_action(
                s, choice, "defenders", "attackers", finish=False, counter=True
            )
        )
        self.assertEqual(actor["troops"], 600)
        self.assertEqual(set(b["extended"][field_ambush.SLOTS]), set(battle_grid.SIDES))
        self.assertNotEqual(decide()["tactic"], 11)
        self.assertEqual(s.rng, prior)

    def test_settlement_never_refunds_or_repeats_the_expense(self):
        for n in (100, 101, 700):
            with self.subTest(n=n):
                g = prepared(strength=n)
                lost = g.state.soldiers["lost"]
                cast(g)
                self.assertEqual(soldier(g.state.battle, "attackers", ATTACKER)["troops"], n - 100)
                cmd = dict(battle_id=g.state.battle["id"])
                g.command("retreat", cmd, g.revision)
                other = clone(g, True)
                for game in (g, other):
                    game.command("settle", cmd, game.revision)
                    before = game.export_save()
                    # Retreat can reassign the survivors to the garrison.
                    self.assertEqual(game.state.soldiers["lost"] - lost, 100)
                    self.assertIn(ATTACKER, game.state.cities["hanzhong"].roster.officer_ids)
                    game.command("settle", cmd, game.revision)
                    self.assertEqual(before, game.export_save())
                self.assertEqual(g.to_dict(), other.to_dict())

    def test_conversion_clears_only_converted_record(self):
        g = prepared()
        cast(g)
        b = defend(g)
        a = soldier(b, "attackers", ATTACKER)
        d = soldier(b, "defenders", DEFENDER)
        battle_allegiance.convert(g, g.state, b, a, d, "attackers", "defenders")
        self.assertEqual(set(b["extended"][field_ambush.SLOTS]), {"attackers"})
        # convert() is called below Campaign.command's reconciliation step.
        # A defending governor may have left the city's roster in this action.
        treasures.synchronize(g, g.state)
        self.assertNotEqual(g.state.extension['treasury']['cities'][b['target']]['governor'], d['id'])
        self.assertEqual(clone(g).to_dict(), g.to_dict())

    def test_invalid_slots_and_disabled_legacy(self):
        g = prepared()
        cast(g)
        b = g.state.battle
        for patch in (
            {"placed": 0},
            {"remaining": 1},
            {"remaining": True},
            {"x": -1},
            {"actor": DEFENDER},
        ):
            state = deepcopy(g.state)
            state.battle["extended"][field_ambush.SLOTS]["attackers"].update(patch)
            with self.assertRaises(ValueError):
                g.validate(state)
        self.assertEqual(b["extended"]["ambush"], None)
        for invalid in (True, 1, 311):
            with self.assertRaises(GameError):
                g.command(
                    "new",
                    dict(faction="shu", seed=31, field_ambush_rules_version=invalid),
                    g.revision,
                )
        g = prepared(enabled=False)
        cast(g)
        b = g.state.battle
        self.assertNotIn(field_ambush.FIELD, g.state.extension)
        self.assertNotIn(field_ambush.SLOTS, b["extended"])
        self.assertEqual(soldier(b, "attackers", ATTACKER)["troops"], 700)
        self.assertEqual(b["extended"]["ambush"], {"actor": ATTACKER})
        for compact in (True, False):
            self.assertEqual(clone(g, compact).to_dict(), g.to_dict())
