"""Verify the optional campaign rules with real payroll, logistics and household orders."""

import json
import sys
import unittest
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "source"))

from remake import civic_affairs as civic
from remake import civil_staff as staff
from remake import (
    command_books,
    court_ai,
    diplomacy,
    family_ai,
    fiscal,
    historical_campaigns,
    logistics,
    mutiny,
    operations,
    payroll,
    realm_support,
    treasures,
)
from remake import households as h
from remake import officer_bonds as bonds
from remake.errors import GameError
from remake.session import CampaignSession


class CivicTrial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        config = json.loads((ROOT / "docs/verification/tax-long/plan.json").read_text())
        rules = json.loads((ROOT / config["rules"]).read_text()) | config["options"]
        cls.options = dict(
            rules,
            taxation=5,
            fiscal_balance=4,
            grain_delivery=2,
            households=True,
            seed=18402,
            faction="observer",
            operational_rules=24,
            realm_support=True,
            winter_supply=True,
            officer_bonds=True,
            civic_affairs=True,
        )
        cls.session = CampaignSession([ROOT / "game/data/campaigns/234-02.json"], record_journal=False)
        cls.session.command("new", cls.options, 0)
        cls.template = cls.session.game.state.fork_for_turn()

    def setUp(self):
        self.g = self.session.game
        self.g.state = self.s = self.template.fork_for_turn()
        self.x = self.s.extension
        self.data = self.x[civic.FIELD]
        self.counts = self.data["counts"]
        self.now = staff.month_index(self.s)
        self.capital = self.s.cities["shujun"]
        self.c = self.s.cities["hanzhong"]
        self.rows = self.x[h.FIELD]["couples"]
        self.s.phase = "ai"

    def test_old_rules_do_not_auto_enable_and_invalid_setup_rolls_back(self):
        old = dict(self.options)
        del old["civic_affairs"]
        self.session.command("new", old, self.session.revision)
        self.assertNotIn(civic.FIELD, self.session.game.state.extension)
        saved = self.session.export_save(compact=True)
        for key in ("winter_supply", "officer_bonds"):
            with self.subTest(key=key), self.assertRaises(GameError):
                self.session.command(
                    "new", {k: v for k, v in self.options.items() if k != key}, self.session.revision
                )
            self.assertEqual(saved, self.session.export_save(compact=True))

    def test_wire_parity_and_isolation(self):
        expected = asdict(self.s)
        expected["officers"] = {str(k): v for k, v in expected["officers"].items()}
        copy = self.g.to_dict()
        self.assertEqual(copy, expected)
        copy["extension"][civic.FIELD]["loans"]["shujun"] = 20
        copy["cities"]["shujun"]["roster"]["officer_ids"].clear()
        self.assertNotIn("shujun", self.data["loans"])
        self.assertTrue(self.capital.roster.officer_ids)

    def test_credit_only_residual_capped_rolls_over_and_repays(self):
        c = self.c
        row = self.x["taxation"]["cities"][c.id]
        due = {c.id: payroll.monthly_due(self.s, c)}
        row["stipend"]["gold"] = 2
        row["settlement"]["covered"] = 15
        c.gold = due[c.id]["gold"] - 25

        def borrow():
            civic.bridge(self.s, {c.id: row}, due)

        borrow()
        self.assertEqual(self.counts["borrowed"], 8)
        borrow()
        self.assertEqual(self.counts["borrowed"], 8)
        c.owner = "wei"
        for _ in range(10):
            c.gold = 0
            borrow()
        debt = self.data["loans"][c.id]
        self.assertLessEqual(debt, 3 * due[c.id]["gold"])
        self.assertEqual(self.counts["borrowed"], debt)
        floor = fiscal.floors(self.s, c, gold=due[c.id]["gold"], due=due[c.id])[0]
        c.gold = floor + debt
        row["hungry"] = True
        borrow()
        self.assertEqual(c.gold, floor + debt)
        row["hungry"] = False
        borrow()
        self.assertEqual(c.gold, floor)
        self.assertEqual(self.counts["repaid"], debt)
        self.assertEqual(self.data["loans"], {})
        civic.validate(self.g, self.s)

    def test_no_credit_without_authority_and_invalid_ledger_rejected(self):
        self.s.player = "shu"
        self.c.gold = 0
        operations.set_rights(self.s, self.c, "city", {"payroll": False})
        civic.bridge(self.s, self.x["taxation"]["cities"], {self.c.id: payroll.monthly_due(self.s, self.c)})
        self.assertFalse(self.data["loans"])
        self.data["loans"][self.c.id] = 1
        with self.assertRaises(ValueError):
            civic.validate(self.g, self.s)

    def test_once_per_month_under_settlement_not_per_city_or_view(self):
        self.x["civil_staff"]["last_payroll_month"] -= 1
        with patch.object(civic, "bridge", wraps=civic.bridge) as bridge:
            staff.settle_payroll(self.g, self.s)
            staff.settle_payroll(self.g, self.s)
            bridge.assert_called_once()
        self.s.day = 21
        with patch.object(court_ai, "_change", wraps=court_ai._change) as review:
            family_ai.review(self.g, self.s)
            family_ai.review(self.g, self.s)
            review.assert_called_once()

    def test_physical_convoy_after_order_no_duplicate_or_immediate_receipt(self):
        s = self.s
        origin = s.cities["fuling"]
        self.x["logistics"]["cities"][origin.id]["policy"]["enabled"] = True
        for city in s.cities.values():
            if city.owner == "shu":
                city.gold, city.grain, city.reserves = 2400, 42000, 8000
        self.c.gold = self.c.grain = 0
        before = command_books.remaining(s, "shu")
        with patch.object(logistics, "dispatch", wraps=logistics.dispatch) as send:
            civic.mobilize(self.g, s)
            civic.mobilize(self.g, s)
            send.assert_called_once()
        (shipment,) = self.x["logistics"]["convoys"]
        self.assertEqual(shipment["journeys"][0]["quote"]["path"], ["fuling", "bajun", "baxi", "hanzhong"])
        self.assertEqual(self.counts["convoys"], 1)
        self.assertEqual(self.c.gold + self.c.grain, 0)
        self.assertEqual(2400 - origin.gold, shipment["cargo"]["gold"])
        self.assertGreater(42000 - origin.grain, shipment["cargo"]["grain"])
        self.assertGreaterEqual(origin.grain, fiscal.floors(s, origin)[1])
        self.assertTrue(shipment["officers"])
        self.assertLess(command_books.remaining(s, "shu"), before)

    def test_threat_and_seats_change_refuge_choice_one_snapshot_per_retreat(self):
        s = self.s
        homes = ["baxi", "jiameng", "wudu"]
        for k in homes:
            s.cities[k].gold = s.cities[k].grain = 0
        stable = s.cities["jiameng"]
        stable.gold = 30000
        stable.grain = 50000
        with patch.object(civic, "refuge_costs", wraps=civic.refuge_costs) as calculate:
            moves = realm_support.retreat(self.g, s, self.c, s.cities["fufeng"])
            ident, first = next(moves)
            self.assertEqual(first.id, "jiameng")
            first.roster.officer_ids.extend(
                [ident] * (self.g.catalog.rules.city_officer_capacity - len(first.roster.officer_ids))
            )
            _, second = next(moves)
            self.assertNotEqual(second.id, first.id)
            calculate.assert_called_once()
        self.assertEqual(self.counts["refugees"], 2)

    def match(self, value, *, secondary=False, foreign=False):
        a = 944
        b = 552 if foreign else 1054
        row = dict(
            parents=[a, b],
            owner="shu",
            start=self.now - 36,
            kind="treaty" if foreign else "internal",
            secondary=secondary,
        )
        if foreign:
            row["partner"] = "wu"
        self.rows.append(row)
        bonds.change(self.s, a, b, value - bonds.score(self.s, a, b), "apart")
        return row

    def change(self):
        return court_ai._change(self.g, self.s, {"shu"}, set())

    def test_new_unions_can_change_immediately_using_paid_orders(self):
        for op, value, secondary in [
            ("separate", 20, False),
            ("repudiate", 12, False),
            ("dismiss", 25, True),
            ("promote", 82, True),
        ]:
            with self.subTest(op=op):
                self.setUp()
                row = self.match(value, secondary=secondary)
                row["start"] = self.now
                gold = self.capital.gold
                books = command_books.remaining(self.s, "shu")
                with patch.object(h, "_household_index", wraps=h._household_index) as scan:
                    self.assertEqual(self.change(), {"shu": op})
                    scan.assert_called_once()
                self.assertEqual(self.counts[op], 1)
                self.assertEqual(gold - self.capital.gold, h.CHANGE_COSTS[op])
                self.assertEqual(books - command_books.remaining(self.s, "shu"), 1)
                if op == "promote":
                    self.assertFalse(row["secondary"])
                    self.assertNotIn("ended", row)
                    continue
                self.assertEqual(row["ended"]["reason"], op)
                self.assertEqual(row["parents"], [944, 1054])
                self.assertFalse(h._active(self.s, row))

    def test_ai_reviews_weddings_once_after_divorce_outside_normal_month(self):
        row = self.match(12)
        row["start"] = self.now
        self.s.day = 21
        original = staff._seed

        def wedding_month(key):
            if key == f"wedding:{self.s.seed}:shu":
                return (self.s.month-7) % 12
            return original(key)

        with (patch.object(staff, "_seed", side_effect=wedding_month),
              patch.object(court_ai.winter_supply, "threatened", return_value=set()),
              patch.object(family_ai, "_reserves", wraps=family_ai._reserves) as reserve):
            family_ai.review(self.g, self.s)
            family_ai.review(self.g, self.s)
        self.assertEqual(row["ended"]["month"], self.now)
        reserve.assert_called_once()
        self.assertIn("shu", reserve.call_args.args[-1])

    def test_court_protects_pregnancy_and_friendly_ties(self):
        row = self.match(10, foreign=True)
        with (
            patch.object(diplomacy, "effective_relation", return_value=0),
            patch.object(historical_campaigns, "allied", return_value=True),
        ):
            self.assertFalse(self.change())
        with patch.object(historical_campaigns, "allied", return_value=False):
            with patch.object(diplomacy, "effective_relation", return_value=30):
                self.assertFalse(self.change())
            with patch.object(diplomacy, "effective_relation", return_value=29):
                row["start"] = self.now
                row["due"] = self.now + 1
                self.assertFalse(self.change())
                del row["due"]
                relation = diplomacy.relation(self.s, "shu", "wu")
                self.assertTrue(self.change())
                self.assertEqual(
                    diplomacy.relation(self.s, "shu", "wu"), max(0, relation - h.DIPLOMATIC_LOSS)
                )
        self.assertEqual(row["ended"]["reason"], "break_treaty")

    def test_friends_offers_respect_costs_and_exhaustion(self):
        for op in ("gift", "visit", "sworn", "mentor"):
            with self.subTest(op=op):
                self.setUp()
                if op == "gift":
                    treasures.credit(self.s, self.c.id, 2)
                    for k in self.c.roster.officer_ids:
                        self.s.officers[k].loyalty = 60
                elif op in ("visit", "sworn"):
                    for a in self.c.roster.officer_ids:
                        for b in self.c.roster.officer_ids:
                            if a != b:
                                bonds.change(self.s, a, b, 100 if op == "sworn" else -60, "apart")
                gold = self.c.gold
                stock = treasures.count(self.s, self.c.id)
                books = command_books.remaining(self.s, "shu")
                danger = set(self.s.cities) - {self.c.id}
                court_ai._friends(self.g, self.s, {"shu"}, danger)
                self.assertEqual(self.counts[op], 1, self.counts)
                self.assertEqual(stock - treasures.count(self.s, self.c.id), int(op == "gift"))
                self.assertEqual(gold - self.c.gold, bonds.COST[op])
                self.assertEqual(books - command_books.remaining(self.s, "shu"), 1)
                self.assertEqual(len(self.x["officer_actions"]), 2)

    def warn(self):
        actor = 12
        self.s.officers[actor].loyalty = 5
        with patch.object(staff, "_seed", return_value=0):
            mutiny.review(self.g, self.s)
            mutiny.review(self.g, self.s)
        self.assertEqual(self.data["warnings"]["shu"]["actor"], actor)
        self.assertEqual(self.counts["warnings"], 1)
        civic.validate(self.g, self.s)
        self.s.month += 1
        return actor

    def test_warning_averted_by_recovery(self):
        actor = self.warn()
        self.s.officers[actor].loyalty = 36
        mutiny.review(self.g, self.s)
        self.assertFalse(self.data["warnings"])
        self.assertEqual(self.counts["averted"], 1)
        self.assertEqual(self.counts["revolts"], 0)
        self.assertIn(actor, self.c.roster.officer_ids)

    def test_danger_depends_on_troops_loyalty_pay_and_lord_bond(self):
        actor = 12
        person = self.s.officers[actor]
        person.loyalty = 25

        def risk():
            return mutiny.risk(self.s, self.c, actor, 944, self.short)

        self.short = {}
        self.assertEqual(risk(), 0)
        self.short = {"12": dict(owner="shu", turns=5)}
        self.assertGreater(risk(), 0)
        person.troops = 99
        self.assertEqual(risk(), 0)
        person.troops = 100
        bonds.change(self.s, actor, 944, 100, "visit")
        self.assertEqual(risk(), 0)

    def test_revolt_suppression_and_defection_no_new_soldiers(self):
        for breakout in (True, False):
            with self.subTest(breakout=breakout):
                self.setUp()
                actor = self.warn()
                person = self.s.officers[actor]
                before = self.c.reserves
                if breakout:
                    person.troops = 80000
                troops = person.troops
                mutiny.review(self.g, self.s)
                mutiny.review(self.g, self.s)
                self.assertNotIn(actor, self.c.roster.officer_ids)
                self.assertEqual(self.counts["revolts"], 1)
                self.assertEqual(self.data["cooldown"]["shu"], self.now + 1)
                self.assertEqual(self.c.reserves + person.troops, before + troops)
                if breakout:
                    self.assertEqual(person.faction_id, "wei")
                    self.assertEqual(sum(actor in c.roster.officer_ids for c in self.s.cities.values()), 1)
                else:
                    self.assertIsNone(person.faction_id)
                    self.assertEqual(self.x["free_locations"][str(actor)], self.c.id)

    def test_pending_warning_survives_real_observer_boundary_and_reload(self):
        self.s.phase = self.template.phase
        actor = 12
        self.s.officers[actor].loyalty = 5
        seed = staff._seed

        def roll(key):
            return 0 if key.startswith("unrest:") else seed(key)

        with patch.object(staff, "_seed", side_effect=roll):
            for i in range(3):
                self.session.command("observe_turn", {}, self.session.revision)
        warning = self.g.state.extension[civic.FIELD]["warnings"]["shu"]
        self.assertEqual(warning["actor"], actor)
        saved = self.session.export_save(compact=True)
        self.session.load_save(saved, self.session.revision)
        self.assertEqual(saved, self.session.export_save(compact=True))
        self.session.game.state.officers[actor].loyalty = 95
        for i in range(3):
            self.session.command("observe_turn", {}, self.session.revision)
        after = self.session.game.state.extension[civic.FIELD]
        self.assertNotIn("shu", after["warnings"])
        self.assertGreaterEqual(after["counts"]["averted"], 1)
        self.assertNotIn("shu", after["cooldown"])
        self.assertEqual(after["unrest"], self.now + 2)

    def test_pool_pairs_follow_live_affinity_in_both_directions(self):
        for pool_male in (True, False):
            male = dict(key=944, city="shujun", female=False, age=30, wife=False, pool_only=pool_male)
            female = dict(male, key=1054, female=True, pool_only=not pool_male)
            active, pool = (female, male) if pool_male else (male, female)

            def choose():
                return family_ai._choice([male, female], 100, {"shujun": 10000}, 944)

            for p in (active, pool):
                p.update(surname=str(p['key']), identity=p['key'], kin=[], parents=[], bond_required=True)
            active['bonds'] = {str(pool['key']): -1}
            self.assertEqual(choose(), (active, None))
            active['bonds'][str(pool['key'])] = 0
            self.assertEqual(choose(), (active, pool))

    def test_isolated_garrison_needs_real_transit_rights(self):
        for passage in (False, True):
            with self.subTest(passage=passage):
                self.setUp()
                origin = self.s.cities["fuling"]
                for c in self.s.cities.values():
                    self.x["logistics"]["cities"][c.id]["policy"]["enabled"] = c == origin
                    if c.owner == "shu":
                        c.gold, c.grain, c.reserves = 2400, 42000, 8000
                for key in self.g._neighbors(self.c.id, self.s):
                    if key in self.s.cities:
                        self.s.cities[key].owner = "wei"
                if passage:
                    self.x[diplomacy.KEY].setdefault("passage", {})["shu|wei"] = self.s.turn + 12
                self.c.gold = self.c.grain = 0
                prior = command_books.remaining(self.s, "shu")
                civic.mobilize(self.g, self.s)
                self.assertEqual(self.counts["convoys"], int(passage))
                self.assertEqual(self.c.gold + self.c.grain, 0)
                if passage:
                    (convoy,) = self.x["logistics"]["convoys"]
                    self.assertIn("baxi", convoy["journeys"][0]["quote"]["path"])
                else:
                    self.assertEqual(prior, command_books.remaining(self.s, "shu"))
                    self.assertEqual(origin.gold, 2400)

    def test_treasury_orders_do_not_repeat_world_scan_and_read_new_stock(self):
        class Holdings(dict):
            scans = 0

            def items(self):
                self.scans += 1
                return super().items()

        owner = self.c.owner
        self.s.cities = Holdings(self.s.cities)
        for c in self.s.cities.values():
            if c.owner == owner:
                c.gold = 0
        before = self.x["treasury"]["ledger"]["sold"]
        sales = treasures.ai_idle_turn(self.g, self.s, owner)
        self.assertGreater(len(sales), 1)
        self.assertEqual(self.s.cities.scans, 1)
        self.assertEqual(sum(row["amount"] for row in sales), self.x["treasury"]["ledger"]["sold"] - before)
        self.assertEqual(
            sum(c.gold for c in self.s.cities.values() if c.owner == owner), sum(row["gold"] for row in sales)
        )

    def test_earlier_council_stages_and_player_save_roundtrip(self):
        for stage in (22, 23, 24):
            with self.subTest(stage=stage):
                self.session.command(
                    "new", dict(self.options, operational_rules=stage, faction="shu"), self.session.revision
                )
                state = self.session.game.state
                self.assertEqual(state.extension["operational_rules"]["stage"], stage)
                self.assertEqual(state.player, "shu")
                self.assertEqual(state.extension[civic.FIELD]["loans"], {})
                saved = self.session.export_save(compact=True)
                self.session.load_save(saved, self.session.revision)
                self.assertEqual(saved, self.session.export_save(compact=True))
