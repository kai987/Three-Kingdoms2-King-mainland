"""Committed diplomacy through normal campaign commands and saved state."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'source'))
from remake import battle_grid, command_books, diplomacy, domestic, historical_campaigns, logistics, observer, treasures
from remake.campaign import Campaign, Catalog, digest
from remake.errors import GameError
from campaign_fixtures import controlled_catalog, confirm_default_placement
from test_remake_battle_objectives import place as place_battle_unit


def diplomacy_catalog(*, with_convoy=False, configure=None):
    data = deepcopy(controlled_catalog().data)
    data['id'] = 'controlled-diplomacy'
    data['rules']['ai_max_attacks_per_turn'] = 1
    data['active_cities'] += ['yingchuan', 'runan']
    data['initial_owners'].update(nanjun='wu', jiangxia='shu', yingchuan='shu', runan='shu')
    for faction in data['factions']:
        if faction['id'] in {'shu', 'wu'}:
            faction['city'] = 'jiangxia' if faction['id'] == 'shu' else 'nanjun'
    officers = data['initial_officers']
    officers[1]['city'] = 'jiangxia'
    officers[5].update(city='nanjun', troops=6000)
    if with_convoy:
        data['active_cities'].append('yuzhang')
        data['initial_owners'].update(nanjun='wei', yuzhang='wu')
        next(f for f in data['factions'] if f['id'] == 'wu')['city'] = 'yuzhang'
        officers[5]['city'] = 'yuzhang'
    for row in officers:
        data['appearance_locations'][row['person_id']] = row['city']
    for city in data['active_cities']:
        data['initial_city_resources'][city] = dict(gold=2000, grain=6000, reserves=1200)
        data['city_income'][city] = dict(gold=0, grain=0, reserves=0)
    if with_convoy:
        data['initial_city_resources']['runan']['reserves'] = 2200
    for a, b in [('nanjun', 'nanyang'), ('jiangxia', 'yingchuan'), ('yingchuan', 'runan')]:
        data['links'].append([a, b])
        data['travel_routes'].append(dict(id=f'diplomacy:{a}:{b}', **{'from':a,'to':b},
            mode='land', terrain='plain', distance_km=30, land_km=30, sea_km=0, days=1))
    if configure is not None:
        configure(data)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/'diplomacy.json'
        path.write_text(json.dumps(data, ensure_ascii=False))
        return Catalog(path)


class DiplomacyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = diplomacy_catalog()

    def start(self, faction='shu'):
        game = Campaign(self.catalog)
        game.command('new', dict(faction=faction, seed=2026), 0)
        return game

    def order(self, game, action, target='wei', city='xiangyang', envoy=None, **extra):
        if envoy is None:
            envoy = next(i for i in game.state.cities[city].roster.officer_ids
                         if game.state.extension['officer_actions'].get(str(i)) != game.state.turn)
        return game.command('diplomacy', dict(action=action, city=city, envoy=envoy, target=target, **extra),
                            game.revision)

    def target(self, game, faction):
        return next(row for row in game.view()['catalog']['diplomacy']['targets'] if row['id'] == faction)

    def test_goodwill_transfers_each_gift_and_rejects_invalid_amount_atomically(self):
        self.assertEqual([diplomacy.stage(score) for score in (100, 65, 50, 35, 20, 0)],
                         ['intimate', 'friendly', 'normal', 'discord', 'hostile', 'hateful'])
        for resource, amount in [('gold', 1800), ('grain', 5800), ('treasure', 2)]:
            with self.subTest(resource=resource):
                game = self.start()
                if resource == 'treasure':
                    self.assertGreaterEqual(treasures.count(game.state, 'xiangyang'), amount)
                    stock = lambda city: treasures.count(game.state, city)
                else:
                    stock = lambda city: getattr(game.state.cities[city], resource)
                before = {city:stock(city) for city in game.state.cities}
                saved = game.export_save()
                orders = command_books.remaining(game.state, 'shu')
                with self.assertRaises(GameError):
                    self.order(game, 'goodwill', resource=resource, amount=200001)
                self.assertEqual(game.export_save(), saved)
                self.order(game, 'goodwill', resource=resource, amount=amount)
                self.assertEqual(stock('xiangyang'), before['xiangyang']-amount)
                self.assertEqual(stock('nanyang'), before['nanyang']+amount)
                self.assertEqual(sum(stock(city) for city in before), sum(before.values()))
                self.assertEqual(command_books.remaining(game.state, 'shu'), orders-1)
                score = diplomacy.relation(game.state, 'shu', 'wei')
                self.assertGreater(score, 50)
                self.assertEqual(score, diplomacy.relation(game.state, 'wei', 'shu'))
                self.assertEqual(self.target(game, 'wei')['score'], score)
                self.assertEqual(game.state.rng.draws, saved['state']['rng']['draws'])

    def test_treaty_protects_attacks_allows_transit_and_expires_after_72_turns(self):
        game = self.start()
        self.assertIsNone(game._travel_path(game.state, 'xiangyang', 'jiangxia', 'shu', 'land'))
        self.order(game, 'alliance', target='wu', duration=72)
        self.assertTrue(historical_campaigns.allied(game.state, 'wu', 'shu'))
        self.assertEqual(self.target(game, 'wu')['alliance'], {'historical':False, 'turns':72})
        save = game.export_save()
        loaded = Campaign(game.catalog)
        loaded.load_save(save, 0)
        self.assertEqual(loaded.export_save(), save)
        game = loaded
        quote = game._travel_path(game.state, 'xiangyang', 'jiangxia', 'shu', 'land')
        self.assertEqual(quote['path'], ['xiangyang', 'nanjun', 'jiangxia'])
        ids = game.state.cities['xiangyang'].roster.officer_ids
        available = [i for i in ids if game.state.extension['officer_actions'].get(str(i)) != game.state.turn]
        with self.assertRaisesRegex(GameError, '同盟'):
            game.command('depart', dict(source='xiangyang', target='nanjun', officers=available[:1]),
                         game.revision)
        self.assertEqual(game.export_save(), save)
        game.command('transfer', dict(source='xiangyang', target='jiangxia', officers=available[:1],
                                     route_mode='land'), game.revision)
        game._complete_turn(game.state)
        game.command('arrivals', {}, game.revision)
        self.assertIn(available[0], game.state.cities['jiangxia'].roster.officer_ids)
        self.assertEqual(game.state.cities['nanjun'].owner, 'wu')
        for _ in range(70):
            game._complete_turn(game.state)
        self.assertEqual(game.state.turn, 72)
        self.assertTrue(historical_campaigns.allied(game.state, 'shu', 'wu'))
        game.command('end_turn', {}, game.revision)
        game.command('ai', dict(turn=game.state.turn), game.revision)
        self.assertEqual(game.state.turn, 73)
        self.assertFalse(historical_campaigns.allied(game.state, 'shu', 'wu'))
        self.assertIsNone(game._travel_path(game.state, 'xiangyang', 'jiangxia', 'shu', 'land'))
        game.validate(game.state)

    def test_battle_settlement_captures_and_diplomacy_returns_an_officer(self):
        game = self.start()
        self.order(game, 'goodwill', city='jiangxia', resource='gold', amount=1800)
        source, target = (game.state.cities[key] for key in ('nanyang', 'xiangyang'))
        prisoner = target.roster.officer_ids[0]
        game._start_expanded_battle(game.state, source, target, source.roster.officer_ids[:1],
                                    manual_deployment=True)
        confirm_default_placement(game)
        battle = game.state.battle
        camp_x, camp_y = battle_grid._field(battle)['camp']
        # Control the late tactical positions, then let the real AI capture
        # the unoccupied fortress after the defending player's command.
        camp = {'x':camp_x,'y':camp_y}
        positions = battle['extended']['tactical']['positions']
        for unit in battle['defenders']:
            if positions[str(unit['id'])] == camp:
                place_battle_unit(game, unit, (0, 18))
        place_battle_unit(game, battle['attackers'][0], (camp_x-1, camp_y))
        game.command('battle_wait', dict(battle_id=battle['id']), game.revision)
        self.assertEqual(game.state.battle['outcome'], 'victory')
        self.assertIn('occupation', game.state.battle['extended'])
        game.command('settle', dict(battle_id=battle['id']), game.revision)
        self.assertEqual(game.state.cities['xiangyang'].owner, 'wei')
        officer = game.state.officers[prisoner]
        self.assertEqual((officer.faction_id, officer.troops), (None, 0))
        captive = game.state.extension['diplomacy']['prisoners'][str(prisoner)]
        self.assertEqual((captive['origin'], captive['captor'], captive['city']), ('shu', 'wei', 'xiangyang'))
        self.assertNotIn(str(prisoner), game.state.extension['free_locations'])
        self.assertEqual(next(row for row in game.view()['catalog']['library'] if row['id']==prisoner)['prisoner'], captive)
        game._complete_turn(game.state)
        self.assertIn(prisoner, [row['id'] for row in self.target(game, 'wei')['captives']])
        preview = diplomacy.view(game,game.state)
        envoy = next(c for c in preview['cities'] if c['id']=='jiangxia')['envoys'][0]
        score = diplomacy.relation(game.state, 'shu','wei')
        self.assertEqual(envoy['chances'][str(score)]['return_captives'],100)
        self.order(game, 'return_captives', city='jiangxia', prisoner=prisoner)
        self.assertIn(prisoner, game.state.cities['jiangxia'].roster.officer_ids)
        self.assertEqual(game.state.officers[prisoner].faction_id, 'shu')
        self.assertNotIn(str(prisoner), game.state.extension['diplomacy']['prisoners'])
        self.assertNotIn('prisoner', next(row for row in game.view()['catalog']['library'] if row['id']==prisoner))
        game.validate(game.state)

    def test_attack_request_dispatches_a_real_allied_march(self):
        game = self.start()
        self.order(game, 'goodwill', target='wu', resource='gold', amount=1800)
        self.order(game, 'alliance', target='wu', duration=12)
        self.assertIn('nanyang', self.target(game, 'wu')['attack_cities'])
        self.order(game, 'request_attack', target='wu', attack_city='nanyang')
        self.assertEqual(diplomacy.requested_target(game.state, 'wu'), 'nanyang')
        self.assertEqual(game.state.extension['travel']['marches'], [])
        game.command('end_turn', {}, game.revision)
        game.command('ai', dict(turn=game.state.turn), game.revision)
        march, = [row for row in game.state.extension['travel']['marches']
                  if row['owner']=='wu' and row['kind']=='attack' and row['target']=='nanyang']
        self.assertEqual(march['source'], 'nanjun')
        self.assertGreater(march['arrival_turn'], march['departure_turn'])
        self.assertIsNone(diplomacy.requested_target(game.state, 'wu'))
        game.validate(game.state)

    def test_eligible_surrender_order_against_liu_bei_records_refusal(self):
        catalog = Catalog(ROOT/'game/data/campaigns/200-01.json')
        for seat in ('wei', 'observer'):
            with self.subTest(seat=seat):
                game = Campaign(catalog)
                game.command('new', dict(faction=seat, seed=2026), 0)
                state = game.state
                sender, receiver = 'wei', 'shu'
                self.assertEqual(diplomacy.relation(state, sender, receiver), 0)
                self.assertFalse(next(row for row in diplomacy.command_options(game, state, sender)['targets']
                                      if row['id'] == receiver)['actions']['surrender'])
                diplomacy._change_relation(state, sender, receiver, 20)
                self.assertTrue(next(row for row in diplomacy.command_options(game, state, sender)['targets']
                                     if row['id'] == receiver)['actions']['surrender'])
                stock = {key:(city.owner, city.gold, city.grain, city.reserves, list(city.roster.officer_ids))
                         for key, city in state.cities.items()}
                soldiers, rng = state.soldiers.copy(), state.rng.draws
                available = command_books.remaining(state, sender)
                actor = state.extension['leaders'][sender]
                payload = dict(action='surrender', envoy=actor, city='yingchuan', target=receiver)
                if seat == 'wei':
                    self.assertEqual(self.target(game, receiver)['rates']['surrender'],0)
                    self.assertEqual(state.rng.draws,rng)
                    game.command('diplomacy', payload, game.revision)
                    state = game.state
                else:
                    state.phase = 'ai'
                    diplomacy.execute(game, state, payload, sender)
                event, = [row for row in state.extension['events']['items'] if row['kind']=='diplomacy_result']
                self.assertFalse(event['details']['success'])
                self.assertEqual(event['details']['score'], 10)
                self.assertEqual(event['factions'], [sender, receiver])
                self.assertEqual(command_books.remaining(state, sender), available - 1)
                self.assertEqual(state.soldiers, soldiers)
                self.assertEqual(state.rng.draws, rng)
                self.assertEqual(stock, {
                    key:(city.owner, city.gold, city.grain, city.reserves, list(city.roster.officer_ids))
                    for key, city in state.cities.items()})
                self.assertNotIn(receiver, state.extension['ended_factions'])

    def test_surrender_policy_follows_the_current_ruler(self):
        from types import SimpleNamespace
        from remake import succession

        catalog = Catalog(ROOT/'game/data/campaigns/200-01.json')
        expected = {
            'wei': (('曹操', '曹丕', '曹叡', '曹芳', '曹髦', '曹奂'), ('夏侯惇',)),
            'shu': (('刘备',), ('刘禅',)),
            'wu': (('孙坚', '孙策', '孙权', '孙亮', '孙休'), ('孙皓',)),
        }
        people = {row['name']:row['person_id'] for row in catalog.data['people']}
        for faction, groups in expected.items():
            for protects, names in zip((True, False), groups):
                for name in names:
                    with self.subTest(faction=faction, ruler=name):
                        ruler = SimpleNamespace(alive=True, faction_id=faction, person_id=people[name])
                        state = SimpleNamespace(officers={1:ruler}, extension={'leaders': {faction:1}})
                        self.assertEqual(succession.refuses_diplomatic_surrender(state, faction), protects)

    def test_surrender_preserves_city_resources_and_soldiers(self):
        game = self.start()
        def stocks():
            return {key:(city.gold,city.grain,city.reserves,treasures.count(game.state,key))
                    for key,city in game.state.cities.items()}
        initial_stocks = stocks()
        initial_soldiers = deepcopy(game.state.soldiers)
        garrison = list(game.state.cities['nanyang'].roster.officer_ids)
        self.assertTrue(self.target(game, 'wei')['actions']['surrender'])
        self.order(game, 'surrender')
        self.assertEqual(game.state.cities['nanyang'].owner, 'shu')
        self.assertEqual(game.state.cities['nanyang'].roster.officer_ids, garrison)
        self.assertTrue(all(game.state.officers[i].faction_id=='shu' for i in garrison))
        self.assertIn('wei', game.state.extension['ended_factions'])
        self.assertEqual(stocks(), initial_stocks)
        self.assertEqual(game.state.soldiers, initial_soldiers)

    def test_surrender_accounts_for_march_rations_and_convoy_cargo(self):
        game = Campaign(diplomacy_catalog(with_convoy=True))
        game.command('new', dict(faction='shu', seed=2026), 0)
        self.order(game, 'goodwill', city='jiangxia', resource='gold', amount=1800)

        def stocks():
            return {key: (city.gold, city.grain, city.reserves, treasures.count(game.state, key))
                    for key, city in game.state.cities.items()}

        initial_stocks = stocks()
        initial_soldiers = deepcopy(game.state.soldiers)
        state = game.state
        capital, origin, target = (state.cities[key] for key in ('nanyang', 'nanjun', 'xiangyang'))
        attacker = capital.roster.officer_ids[0]
        escort = origin.roster.officer_ids[0]
        game._queue_march(state, capital, target, [attacker], 'attack', mode='land')
        domestic.set_policy(game, state, dict(faction='wei', civil=None, military=None), 'wei')
        logistics.set_policy(game, state, dict(city=origin.id, policy=dict(reserve_officers=0)), 'wei')
        convoy = logistics.dispatch(game, state, dict(source=origin.id, target=capital.id,
            officers=[escort], cargo=dict(gold=100, grain=200, reserves=300, treasure=1), route_mode='land'), 'wei')
        self.assertGreater(state.extension['travel']['marches'][0]['supply']['remaining'], 0)
        self.assertGreater(convoy['journeys'][0]['supply']['remaining'], 0)
        self.assertEqual(convoy['cargo'], dict(gold=100, grain=200, reserves=300, treasure=1))
        treasures.synchronize(game, state)
        game.validate(state)
        self.assertTrue(self.target(game, 'wei')['actions']['surrender'])

        self.order(game, 'surrender')
        state = game.state
        self.assertEqual(stocks(), initial_stocks)
        self.assertEqual(state.soldiers, initial_soldiers)
        self.assertEqual(state.extension['travel']['marches'], [])
        self.assertEqual(state.extension['logistics']['convoys'], [])
        for ident, city in ((attacker, 'nanyang'), (escort, 'nanjun')):
            self.assertEqual(state.officers[ident].faction_id, 'shu')
            self.assertIn(ident, state.cities[city].roster.officer_ids)
        game.validate(state)

    def test_existing_save_without_diplomacy_remains_usable(self):
        game = self.start()
        save = game.export_save()
        save.pop('checksum')
        save['state']['extension'].pop('diplomacy', None)
        save['checksum'] = digest(save)
        restored = Campaign(game.catalog)
        restored.load_save(save, 0)
        self.assertEqual(restored.export_save(), save)
        self.assertEqual(self.target(restored, 'wei')['stage'], 'normal')
        self.order(restored, 'alliance', duration=3)
        self.assertTrue(historical_campaigns.allied(restored.state, 'shu', 'wei'))



class ExchangeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = diplomacy_catalog()

    start = DiplomacyTests.start
    order = DiplomacyTests.order

    @staticmethod
    def side(**fields):
        return dict(dict(cities=[], officer=None, prisoner=None, gold=0, grain=0, treasure=0), **fields)

    def deal(self, game, *, give=None, take=None, **kw):
        data = dict(target='wu', partner_city='nanjun', pact='none', attack_city='', risk=False,
                    secondary=False, spouses=[], give=give or self.side(), take=take or self.side())
        return self.order(game, 'bargain', **dict(data, **kw))

    def reject(self, game, **kw):
        before = (game.revision, game.export_save())
        with self.assertRaises(GameError):
            self.deal(game, **kw)
        self.assertEqual(before, (game.revision, game.export_save()))

    def test_multiple_cities_including_seat_move_people_not_stocks_once(self):
        from remake import diplomatic_terms
        g = self.start()
        before = g.export_save()
        with patch.object(diplomatic_terms,'strengths',wraps=diplomatic_terms.strengths) as scan:
            quote = diplomacy.view(g, g.state)['exchange']
            self.assertEqual(scan.call_count, 1)
        self.assertEqual(before, g.export_save())
        self.assertNotEqual(quote['owners']['shu']['cities']['runan']['points'],
                            quote['owners']['shu']['cities']['yingchuan']['points'])
        leader = g.state.extension['leaders']['shu']
        old = g.state
        self.deal(g, give=self.side(cities=['jiangxia','yingchuan','runan']),
                  take=self.side(gold=600, grain=1000, treasure=1, officer=255))
        s = g.state
        self.assertEqual([c.id for c in s.cities.values() if c.owner == 'shu'], ['xiangyang'])
        self.assertIn(leader, s.cities['xiangyang'].roster.officer_ids)
        self.assertEqual(s.cities['jiangxia'].gold, old.cities['jiangxia'].gold)
        self.assertEqual(s.cities['xiangyang'].gold, old.cities['xiangyang'].gold+600)
        self.assertEqual(s.cities['nanjun'].grain, old.cities['nanjun'].grain-1000)
        self.assertEqual(treasures.count(s,'nanjun'),treasures.count(old,'nanjun')-1)
        self.assertEqual(treasures.count(s,'xiangyang'),treasures.count(old,'xiangyang')+1)
        self.assertEqual(s.officers[255].faction_id, 'shu')
        self.assertEqual(s.officers[255].troops, 0)
        self.assertEqual(s.cities['nanjun'].reserves,old.cities['nanjun'].reserves+old.officers[255].troops)
        self.assertEqual(command_books.remaining(s,'shu'),command_books.remaining(old,'shu')-1)
        updated = diplomacy.view(g, s)['exchange']['owners']
        self.assertNotIn(255, [o['id'] for o in updated['shu']['officers']])
        self.assertIn('jiangxia',updated['wu']['cities'])
        self.reject(g,give=self.side(cities=['xiangyang']))
        saved = g.export_save()
        g.load_save(saved,g.revision)
        self.assertEqual(saved,g.export_save())

    def test_bad_bid_cannot_bypass_selection_or_duplicate_stock(self):
        g = self.start()
        for side in (dict(cities=['nanyang']),dict(cities=['runan','runan']),dict(cities='runan'),
                     dict(cities=['nanjun']),dict(officer=146),dict(officer=255),dict(officer=True),
                     dict(cities=['runan'],treasure=99),dict(cities=['runan'],gold=-20),
                     dict(cities=['runan'],grain=1),dict(points=999),dict(gold=100)):
            self.reject(g,envoy=146,give=self.side(**side))
        self.reject(g,take=self.side(cities=['nanjun']),give=self.side(cities=['runan','yingchuan']))
        self.reject(g,take=self.side(cities=['nanyang']),give=self.side(cities=['runan','yingchuan']))
        self.reject(g,take=self.side(gold=100),give=self.side(cities=['runan'],gold=120))
        self.reject(g,give=self.side(cities=['runan']),partner_city='nanyang')
        self.reject(g,give=self.side(cities=['runan']),pact='expedition',attack_city='nanyang')

    def test_pool_uses_retained_cities_only_and_never_draws_from_partner(self):
        g = self.start()
        give = self.side(cities=['runan'], gold=6000)
        self.reject(g, give=give)
        self.reject(g, give=dict(give, pool=1))
        self.reject(g, give=dict(give, pool=True, gold=6020))
        self.reject(g, give=dict(give, pool=True), take=self.side(pool=True))
        old = g.state
        self.deal(g, give=dict(give, pool=True), take=self.side(officer=255))
        self.assertEqual(g.state.cities['runan'].gold, old.cities['runan'].gold)
        self.assertEqual(g.state.cities['nanjun'].gold, old.cities['nanjun'].gold+6000)
        self.assertEqual(sum(c.gold for c in g.state.cities.values() if c.owner=='shu'), 0)
        for key, city in g.state.cities.items():
            self.assertEqual(city.grain, old.cities[key].grain)
            self.assertEqual(treasures.count(g.state, key), treasures.count(old, key))

    def test_agreement_requires_consent_for_risk_and_never_pays_on_refusal(self):
        from remake import diplomatic_terms
        g = self.start()
        self.assertEqual([diplomatic_terms.chance(n,n-19) for n in (0,10,15,19,20)], [0,0,50,90,100])
        data = dict(give=self.side(gold=400),pact='alliance')
        self.reject(g,**data)
        old = g.state
        with patch.object(type(old.rng),'next',return_value=99) as draw:
            self.deal(g,**data,risk=True)
            self.assertEqual(draw.call_count,1)
        self.assertFalse(diplomacy.allied(g.state,'shu','wu'))
        self.assertEqual(g.state.cities['xiangyang'].gold,old.cities['xiangyang'].gold)
        self.assertEqual(command_books.remaining(g.state,'shu'),command_books.remaining(old,'shu')-1)
        self.deal(g,give=self.side(cities=['runan']),pact='alliance')
        self.assertTrue(diplomacy.allied(g.state,'shu','wu'))

    def test_paid_ally_must_depart_or_roll_back_even_after_transfer(self):
        from remake.strategic_ai import StrategicAI
        terms = dict(give=self.side(officer=146),envoy=999,pact='expedition',attack_city='nanyang')
        # Use two non-donors as the earlier envoys.
        g = self.start()
        self.order(g,'goodwill',target='wu',envoy=439,resource='gold',amount=1800)
        self.order(g,'alliance',target='wu',city='jiangxia',duration=12)
        with patch.object(StrategicAI,'attack_option',return_value=None):
            self.reject(g,**terms)
        old = g.state
        self.deal(g,**terms)
        self.assertEqual(g.state.officers[146].faction_id,'wu')
        self.assertEqual(g.state.cities['xiangyang'].reserves,old.cities['xiangyang'].reserves+old.officers[146].troops)
        march, = g.state.extension['travel']['marches']
        self.assertEqual((march['owner'],march['target'],march['kind']),('wu','nanyang','attack'))
        self.assertEqual(command_books.remaining(g.state,'wu'),command_books.remaining(old,'wu')-1)
        g.validate(g.state)


class ObserverDiplomacyTests(unittest.TestCase):
    @staticmethod
    def no_departures(data):
        data['rules']['ai_max_attacks_per_turn'] = 0

    def start(self, *, configure=None, faction=observer.SEAT):
        game = Campaign(diplomacy_catalog(configure=configure))
        game.command('new', dict(faction=faction, seed=2026), 0)
        return game

    def events(self, game, action=None, factions=None):
        return [row for row in game.state.extension['events']['items']
                if row['kind'] == 'diplomacy_result'
                and (action is None or row['details']['action'] == action)
                and (factions is None or set(row['factions']) == set(factions))]

    def advance(self, game):
        turn = game.state.turn
        snapshot = {}
        complete_turn = game._complete_turn

        def complete_with_receipts(state):
            snapshot.update(
                orders=deepcopy(state.extension['command_books']['factions']),
                officer_actions=dict(state.extension['officer_actions']))
            complete_turn(state)

        # Read the existing receipt immediately before the normal turn refresh.
        with patch.object(game, '_complete_turn', side_effect=complete_with_receipts):
            game.command('observe_turn', {}, game.revision)
        self.assertEqual(game.state.turn, turn + 1)
        self.assertEqual(game.state.completed_ai_turns[-1], turn)
        self.assertIn(game.state.phase, ('city', 'finished'))
        self.assertIsNone(game.state.battle)
        events = [row for row in self.events(game) if row['turn'] == turn]
        self.assertTrue(all(row['audience'] == 'world' for row in events))
        self.assertEqual(len(events), len({row['factions'][0] for row in events}))
        for event in events:
            owner, _ = event['factions']
            self.assertIn(dict(city=event['city_ids'][0], kind='diplomacy', cost=1),
                          snapshot['orders'][owner]['orders'])
            envoy = next(i for i, o in game.state.officers.items() if o.person_id == event['person_ids'][0])
            self.assertEqual(snapshot['officer_actions'][str(envoy)], turn)
        return snapshot

    def reach_surrender_pressure(self, game):
        for _ in range(3):
            if game.state.player == observer.SEAT:
                self.advance(game)
            else:
                game.command('end_turn', {}, game.revision)
                game.command('ai', dict(turn=game.state.turn), game.revision)
        self.assertEqual(game.state.cities['nanyang'].owner, 'wei')
        diplomatic = diplomacy._pool(game.state)
        diplomatic['treaties'].pop('shu|wei', None)
        diplomatic['relations']['shu|wei'] = 38
        # Fix the diplomatic preconditions regardless of earlier AI spending.
        state = game.state
        pressure = 3 * diplomacy.faction_power(state, diplomacy._holdings(state, 'wei'))
        power = diplomacy.faction_power(state, diplomacy._holdings(state, 'shu'))
        domestic.add_reserves(game, state, state.cities['yingchuan'], max(0, pressure - power),
                              recruited=True)

    def test_observer_replays_goodwill_and_a_finite_defensive_alliance(self):
        def configure(data):
            self.no_departures(data)
            for row in data['initial_officers']:
                if row['person_id'] == 'san14-candidate-0147':
                    row['troops'] = 8000
            # Both neighbors can benefit from coordination without meeting the
            # shared surrender ratio against a one-city faction.
            for city in ('nanyang', 'nanjun'):
                data['initial_city_resources'][city]['reserves'] = 6000
        game = self.start(configure=configure)
        self.assertEqual(diplomacy.alliances(game.state), [])
        saved = game.export_save()
        restored = Campaign(game.catalog)
        restored.load_save(saved, 0)
        for _ in range(3):
            self.advance(game)
            restored.command('observe_turn', {}, restored.revision)
            self.assertEqual(restored.export_save(), game.export_save())
            if self.events(game, 'alliance'):
                break
        alliance = self.events(game, 'alliance')[0]
        pair = alliance['factions']
        goodwill = self.events(game, 'goodwill', pair)
        self.assertTrue(goodwill)
        self.assertGreater(goodwill[0]['details']['score'], 50)
        self.assertLess(goodwill[0]['id'], alliance['id'])
        self.assertTrue(alliance['details']['success'])
        duration = alliance['details']['duration']
        self.assertGreaterEqual(duration, 1)
        self.assertLessEqual(duration, diplomacy.MAX_TURNS)
        self.assertEqual(diplomacy.expiry(game.state, *pair), alliance['turn'] + duration)

    def test_observer_ai_returns_a_captive_using_shared_officer_and_order_receipts(self):
        game = self.start(configure=self.no_departures)
        city = game.state.cities['xiangyang']
        prisoner = next(i for i in city.roster.officer_ids if i != game.state.extension['leaders']['shu'])
        officer = game.state.officers[prisoner]
        city.reserves += officer.troops
        city.roster.officer_ids.remove(prisoner)
        officer.troops = 0
        officer.faction_id = None
        self.assertTrue(diplomacy.capture(game.state, officer, city='nanyang', captor='wei', origin='shu'))
        domestic.synchronize(game, game.state)
        treasures.synchronize(game, game.state)
        game.validate(game.state)
        self.advance(game)
        returned, = self.events(game, 'return_captives', ('shu', 'wei'))
        self.assertEqual(returned['factions'], ['shu', 'wei'])
        self.assertTrue(returned['details']['success'])
        self.assertEqual(returned['person_ids'][-1], officer.person_id)
        self.assertNotIn(str(prisoner), game.state.extension['diplomacy']['prisoners'])
        self.assertEqual(game.state.officers[prisoner].faction_id, 'shu')
        self.assertTrue(any(c.owner == 'shu' and prisoner in c.roster.officer_ids
                            for c in game.state.cities.values()))

    def test_observer_ai_asks_an_ally_to_launch_a_real_attack(self):
        def configure(data):
            data['initial_city_resources']['nanyang']['reserves'] = 4000
        game = self.start(configure=configure)
        # Stage a previously signed pact so the real AI turn makes the request.
        diplomatic = diplomacy._pool(game.state)
        diplomatic['relations']['shu|wu'] = diplomacy.FRIENDLY
        diplomatic['treaties']['shu|wu'] = game.state.turn + 12
        game.validate(game.state)
        self.advance(game)
        request, = self.events(game, 'request_attack', ('shu', 'wu'))
        self.assertEqual(request['factions'], ['shu', 'wu'])
        self.assertEqual(request['city_ids'][-1], 'nanyang')
        self.assertTrue(request['details']['success'])
        departure, = [row for row in game.state.extension['ai_reports']
                      if row['faction'] == 'wu' and row['city'] == 'nanjun'
                      and row['target'] == 'nanyang' and row['action'] == 'attack']
        self.assertEqual(departure['turn'], request['turn'])
        events = game.state.extension['events']['items']
        battles = [row for row in events
                   if row['kind'] == 'battle_started' and row['city_ids'] == ['nanjun', 'nanyang']]
        # Wu can lead the siege or join Shu on the field when both
        # factions answer the same threat in the same turn.
        coalitions = [row['details']['coalition'] for row in events
                      if row['kind'] == 'battle_result' and row['factions'] == ['shu', 'wei']
                      and row['city_ids'][-1] == 'nanyang' and row['details'].get('coalition')]
        self.assertTrue(any(row['factions'] == ['wu', 'wei'] for row in battles) or any(
            {row['captor'], row['ally']} == {'shu', 'wu'} and all(row['troops']) for row in coalitions))
        self.assertIsNone(diplomacy.requested_target(game.state, 'wu'))

    def test_observer_ai_accepts_surrender_and_human_keeps_its_own_orders(self):
        observed = self.start(configure=self.no_departures)
        self.reach_surrender_pressure(observed)
        city = observed.state.cities['nanyang']
        roster = city.roster.officer_ids.copy()
        state_type = type(observed.state)
        with patch.object(state_type, 'fork_for_turn', autospec=True,
                          side_effect=state_type.fork_for_turn) as forks:
            self.advance(observed)
        self.assertEqual(forks.call_count, 2)  # observer command and one speculative surrender
        event, = self.events(observed, 'surrender', ('shu', 'wei'))
        self.assertEqual(event['factions'], ['shu', 'wei'])
        self.assertTrue(event['details']['success'])
        self.assertEqual(observed.state.cities['nanyang'].owner, 'shu')
        self.assertTrue(all(observed.state.officers[i].faction_id == 'shu' for i in roster))
        self.assertIn('wei', observed.state.extension['ended_factions'])

        game = self.start(configure=self.no_departures, faction='shu')
        self.reach_surrender_pressure(game)
        saved, revision = game.export_save(), game.revision
        with self.assertRaises(GameError):
            game.command('observe_turn', {}, revision)
        self.assertEqual(game.export_save(), saved)
        game.command('end_turn', {}, revision)
        game.command('ai', dict(turn=game.state.turn), game.revision)
        self.assertFalse(any(row['factions'][0] == 'shu' for row in self.events(game, 'surrender')))
        self.assertEqual(game.state.cities['nanyang'].owner, 'wei')

    def test_observer_rejects_manual_diplomacy_and_ai_respects_exhausted_books(self):
        game = self.start(configure=self.no_departures)
        self.reach_surrender_pressure(game)
        city = game.state.cities['xiangyang']
        payload = dict(action='surrender', city=city.id, envoy=city.roster.officer_ids[0], target='wei')
        saved, revision = game.export_save(), game.revision
        with self.assertRaises(GameError):
            game.command('diplomacy', payload, revision)
        self.assertEqual(game.revision, revision)
        self.assertEqual(game.export_save(), saved)
        while command_books.can_spend(game.state, 'shu', 'diplomacy'):
            command_books.spend(game.state, city, 'allocate')
        self.advance(game)
        self.assertFalse(any(row['factions'][0] == 'shu' for row in self.events(game, 'surrender')))
        self.assertEqual(game.state.cities['nanyang'].owner, 'wei')

    def test_observer_keeps_resources_and_orders_when_surrender_cannot_refund_grain(self):
        def configure(data):
            self.no_departures(data)
            route = next(row for row in data['travel_routes']
                         if (row['from'], row['to']) == ('nanyang', 'xiangyang'))
            route.update(distance_km=600, land_km=600, days=20)
        game = self.start(configure=configure)
        self.reach_surrender_pressure(game)
        state = game.state
        source = state.cities['nanyang']
        game._queue_march(state, source, state.cities['xiangyang'],
                          source.roster.officer_ids[:1], 'attack', 'land')
        source.grain = 100000000
        march, = state.extension['travel']['marches']
        self.assertGreater(march['arrival_turn'], state.turn + 1)
        treasures.synchronize(game, state)
        game.validate(state)
        execute = diplomacy.execute
        rejected = []

        def check_rejection(campaign, candidate, payload, owner, *, qualified_attack=False):
            if payload['action'] != 'surrender' or owner != 'shu':
                return execute(campaign, candidate, payload, owner, qualified_attack=qualified_attack)
            before = campaign.to_dict(candidate)
            try:
                return execute(campaign, candidate, payload, owner, qualified_attack=qualified_attack)
            except GameError as error:
                self.assertIn('沒有空間收回隨軍糧', str(error))
                self.assertEqual(campaign.to_dict(candidate), before)
                rejected.append(payload)
                raise

        with patch.object(diplomacy, 'execute', side_effect=check_rejection):
            snapshot = self.advance(game)
        attempt, = rejected
        self.assertEqual(attempt['target'], 'wei')
        self.assertFalse(self.events(game, 'surrender', ('shu', 'wei')))
        self.assertNotIn('diplomacy', [row['kind'] for row in snapshot['orders']['shu']['orders']])
        self.assertEqual(game.state.cities['nanyang'].owner, 'wei')
        surviving, = game.state.extension['travel']['marches']
        self.assertEqual(surviving['id'], march['id'])
        self.assertEqual(surviving['officers'], march['officers'])
        self.assertGreater(surviving['supply']['remaining'], 0)


class CurrentDiplomacyTests(unittest.TestCase):
    def start(self):
        game = Campaign(diplomacy_catalog())
        game.command('new', dict(faction='shu', seed=2026), 0)
        diplomacy._pool(game.state)['version'] = diplomacy.CURRENT
        return game

    def order(self, game, action, target='wei', city='xiangyang', **extra):
        actor = game.state.cities[city].roster.officer_ids[0]
        return game.command('diplomacy', dict(action=action, city=city, envoy=actor, target=target, **extra),
                            game.revision)

    def test_sources_display_real_stock_and_keep_gift_caps(self):
        game = self.start()
        state = game.state
        first = diplomacy.view(game, state)['cities'][0]
        city = state.cities[first['id']]
        city.gold = 5321
        city.grain = 30001
        with patch.object(treasures, 'count', return_value=12):
            row = diplomacy.view(game, state)['cities'][0]
        self.assertEqual(row['available'], dict(gold=5321, grain=30001, treasure=12))
        self.assertEqual(row['limits']['gold'], 5000)
        self.assertEqual(row['limits']['treasure'], 9)
        city.gold = 0
        self.assertEqual(diplomacy.view(game, state)['cities'][0]['available']['gold'], 0)
        self.assertNotIn('available', diplomacy.command_options(game, state, state.player)['cities'][0])

    def test_read_only_rates_refresh_within_turn(self):
        from unittest.mock import patch
        from remake import grain_relief
        game = self.start()
        state = game.state
        diplomacy.reconcile_treaty(state,'shu','wu',duration=20)
        diplomacy._change_relation(state,'shu','wu',30)
        state.cities['nanjun'].grain=0
        before = deepcopy(state.extension), state.rng.draws
        with patch.object(grain_relief,'aid_cities',return_value={
                k:dict(id=k,amount=n) for k,n in [('xiangyang',100),('jiangxia',300)]}), \
             patch.object(grain_relief,'allied_stocks',return_value=[(200,state.cities['nanjun'])]) as stocks, \
             patch.object(diplomacy,'_attack_requests',wraps=diplomacy._attack_requests) as plans:
            def read():
                board = diplomacy.view(game,state)
                return next(t for t in board['targets'] if t['id']=='wu')['rates']
            forecast = read()
            self.assertEqual(forecast['request_grain'],{'xiangyang':100,'jiangxia':0})
            self.assertEqual(forecast['request_attack']['nanyang'],0)
            self.assertEqual((sum(c.args[2]=='wu' for c in stocks.call_args_list),plans.call_count),(1,1))
            self.assertEqual((state.extension,state.rng.draws),before)
            stocks.return_value=[]
            diplomacy._change_relation(state,'shu','wu',20)
            changed = read()
            self.assertEqual(changed['request_grain']['xiangyang'],0)
            self.assertEqual(changed['request_attack']['nanyang'],100)
            self.assertEqual((sum(c.args[2]=='wu' for c in stocks.call_args_list),plans.call_count),(2,2))

    def test_paid_truce_blocks_attack_but_does_not_grant_transit(self):
        from remake import march_preview, strategic_ai
        game = self.start()
        diplomacy._change_relation(game.state, 'shu', 'wu', -50)
        before = game.state.cities['xiangyang'].gold
        self.order(game, 'truce', target='wu')
        state = game.state
        self.assertEqual(state.cities['xiangyang'].gold, before-300)
        self.assertEqual(state.cities['nanjun'].gold, 2300)
        self.assertFalse(historical_campaigns.transit_allowed(state, 'shu', 'wu'))
        self.assertFalse(strategic_ai.leading_attack_allowed(state, 'wu', 'shu'))
        self.assertEqual(march_preview.preview(game, state, 'xiangyang','nanjun', game.revision)['status'],
                         'non_aggression')
        with self.assertRaisesRegex(GameError, '停戰'):
            game.command('depart', dict(source='xiangyang', target='nanjun',
                         officers=state.cities['xiangyang'].roster.officer_ids[:1]), game.revision)
        saved = game.export_save()
        loaded = Campaign(game.catalog)
        loaded.load_save(saved, 0)
        self.assertEqual(loaded.export_save(), saved)
        for _ in range(6):
            loaded._complete_turn(loaded.state)
            diplomacy.synchronize(loaded, loaded.state)
        self.assertFalse(historical_campaigns.attack_blocked(loaded.state, 'shu','wu'))
        self.assertEqual(diplomacy.relation(loaded.state, 'shu', 'wu'), 10)

    def test_passage_not_alliance_path_refresh_and_malformed_expiry(self):
        from remake import march_core
        game = self.start()
        diplomacy._change_relation(game.state, 'shu', 'wu', 10)
        def quote():
            return game._travel_path(game.state, 'xiangyang', 'jiangxia', 'shu', 'land')
        self.assertIsNone(quote())
        self.order(game, 'passage', target='wu')
        self.assertFalse(historical_campaigns.attack_blocked(game.state, 'shu', 'wu'))
        for engine in ('python', 'rust') if march_core.backend_status()['engine']=='rust' else ('python',):
            with march_core.using_backend(engine):
                self.assertEqual(quote()['path'], ['xiangyang','nanjun','jiangxia'])
        dates = diplomacy._pool(game.state)['passage']
        for bad in (True, game.state.turn, game.state.turn+13):
            with patch.dict(dates, {'shu|wu':bad}), self.assertRaises(ValueError):
                diplomacy.validate(game, game.state)
        game.state.turn += 12
        diplomacy.synchronize(game, game.state)
        self.assertFalse(dates)
        self.assertIsNone(quote())

    def test_renounce_costs_trust_but_expiration_does_not(self):
        game = self.start()
        diplomacy.reconcile_treaty(game.state, 'shu', 'wu', duration=2)
        self.order(game, 'renounce', target='wu')
        self.assertFalse(historical_campaigns.allied(game.state, 'shu', 'wu'))
        self.assertEqual(diplomacy.relation(game.state, 'wu', 'shu'), 10)
        self.assertEqual(diplomacy.relation(game.state, 'wei', 'shu'), 45)
        self.assertEqual(diplomacy.relation(game.state, 'wei', 'wu'), 50)
        diplomacy.reconcile_treaty(game.state, 'shu', 'wu', duration=1)
        game.state.turn += 1
        diplomacy.synchronize(game, game.state)
        self.assertEqual(diplomacy.relation(game.state, 'shu', 'wu'), 50)

    def test_one_month_scan_for_three_turns_no_read_side_effects(self):
        from remake import dynamic_diplomacy as dynamics
        game = self.start()
        with patch.object(dynamics, 'borders', wraps=dynamics.borders) as borders:
            for _ in range(3):
                game._complete_turn(game.state)
                diplomacy.synchronize(game, game.state)
            self.assertEqual(borders.call_count, 1)
            self.assertEqual(diplomacy.relation(game.state, 'shu', 'wu'), 51)
            before = game.export_save()
            game.view()
            game.view()
            self.assertEqual(game.export_save(), before)
            self.assertEqual(borders.call_count, 1)

    def test_pressure_shared_rival_trading_partner_and_active_war(self):
        from remake import dynamic_diplomacy as dynamics
        game = self.start()
        state = game.state
        for city in state.cities.values():
            if city.owner == 'shu':
                city.owner = 'wei'
        state.cities['xiangyang'].owner = 'shu'
        state.cities['extra'] = deepcopy(state.cities['nanyang'])
        state.cities['extra'].id = 'extra'
        contacts = {'wei':{'shu','wu'},'wu':{'wei','shu'},'shu':{'wei','wu'}}
        with patch.object(dynamics, 'borders', return_value=contacts):
            dynamics.record_trade(state, 'wei','shu')
            self.assertGreater(dynamics.attack_cost(state, 'wei', 'shu'),
                               dynamics.attack_cost(state, 'wei', 'wu'))
            dynamics.month_end(game, state)
            self.assertEqual(diplomacy.relation(state, 'wu','wei'), 48)
            self.assertEqual(diplomacy.relation(state, 'shu','wei'), 52)
            self.assertEqual(diplomacy.relation(state, 'shu','wu'), 52)
            with patch.object(diplomacy, 'active_conflicts', return_value=(set(),{('wei','wu')})):
                dynamics.month_end(game, state)
                self.assertEqual(diplomacy.relation(state, 'wu','wei'), 48)

    def test_current_thresholds_and_gift_terms(self):
        from remake import grain_units
        state = self.start().state
        scores = (0, 1, 29, 30, 49, 50, 69, 70, 99, 100, 200)
        self.assertEqual([diplomacy.stage(n, state) for n in scores], [
            'hateful', 'hostile', 'hostile', 'discord', 'discord', 'normal',
            'normal', 'friendly', 'friendly', 'intimate', 'intimate'])
        self.assertEqual(diplomacy.maximum(state), 200)
        def cost(own, rival):
            return diplomacy.gift_factor(state, 'shu', 'wei', 0, strengths={'shu':own, 'wei':rival})
        self.assertEqual([cost(1000, amount) for amount in (500, 1000, 1100, 2001, 3001)], [2, 2, 3, 4, 5])
        self.assertEqual(diplomacy.gift_chance(state, 29, 61, 20, 60), 68)
        self.assertEqual(diplomacy.gift_chance(state, 30, 61, 20, 60), 69)
        self.assertEqual(diplomacy.gift_factor(state, 'shu', 'wei', 29), 2)
        with grain_units.using(state):
            for resource, amount, gain in [('gold', 100, 5), ('grain', 1000, 5), ('treasure', 1, 9)]:
                self.assertEqual(diplomacy.gift_gain(resource, amount, 90, 90, state=state), gain)
            self.assertEqual(diplomacy.gift_gain('gold', 200, 90, 90, state=state, multiplier=2), 5)
            self.assertEqual(diplomacy.gift_gain('gold', 500, 90, 90, state=state, multiplier=5, hostile=True), 4)
            self.assertEqual(diplomacy.gift_gain('treasure', 9, 90, 90, state=state), 50)

    def test_two_envoys_hold_their_cargo_and_unlock_on_the_actual_arrivals(self):
        from remake import diplomacy_envoys
        game = self.start()
        state = game.state
        capital = state.cities['nanyang']
        before = treasures.count(state, capital.id)
        departure = state.turn
        quote = next(row for row in diplomacy.view(game, state)['targets'] if row['id'] == 'wei')['goodwill_routes']
        self.assertEqual(set(quote), {'xiangyang', 'jiangxia'})
        self.assertNotEqual(quote['xiangyang']['days'], quote['jiangxia']['days'])
        profile = {}
        for city, resource, amount in [('xiangyang', 'treasure', 1), ('jiangxia', 'gold', 100)]:
            envoy = game.state.cities[city].roster.officer_ids[0]
            officer = game.state.officers[envoy]
            profile[city] = officer
            self.order(game, 'goodwill', city=city, resource=resource, amount=amount)
            self.assertIn(envoy, game._march_ids(game.state))
        self.assertEqual(diplomacy.relation(game.state, 'shu', 'wei'), 50)
        missions = game.state.extension['diplomacy']['envoys']
        self.assertEqual(len(missions), 2)
        self.assertEqual(diplomacy_envoys.treasure_cargo(game.state), 1)
        self.assertEqual(treasures.count(game.state, capital.id), before)
        self.assertEqual(len([row for row in game.state.extension['events']['items']
                              if row['kind']=='diplomacy_result']), 0)
        for row in missions.values():
            self.assertEqual(row['days'], quote[row['source']]['days'])
            self.assertEqual(row['arrival_turn'], departure + (row['days'] + 9) // 10)
        original = game.export_save(compact=True)
        original_revision = game.revision
        with self.assertRaises(GameError):
            game.command('diplomacy', dict(action='goodwill', city='xiangyang', target='wei',
                envoy=profile['xiangyang'].runtime_id, resource='gold', amount=100), original_revision)
        self.assertEqual(game.export_save(compact=True), original)
        for compact in (False, True):
            save = game.export_save(compact=compact)
            restored = Campaign(game.catalog)
            restored.load_save(save, 0)
            self.assertEqual(restored.export_save(compact=compact), save)
        game = restored
        final_turn = max(row['arrival_turn'] for row in missions.values())
        while game.state.turn < final_turn:
            game._complete_turn(game.state)
            self.assertEqual(diplomacy_envoys.busy(game.state), {row['envoy'] for row in missions.values()
                                                                if row['arrival_turn'] > game.state.turn})
            game.validate(game.state)
        events = [row for row in game.state.extension['events']['items'] if row['kind']=='diplomacy_result']
        self.assertEqual(len(events), 2)
        self.assertEqual([row['turn'] for row in events], sorted(r['arrival_turn'] for r in missions.values()))
        gains = sum(base+(o.profile.virtue+o.profile.intellect)//60+o.profile.politics//40 for base,o in
                    [(6,profile['xiangyang']),(2,profile['jiangxia'])])
        self.assertEqual(diplomacy.relation(game.state, 'shu', 'wei'), 50+gains)
        self.assertEqual(treasures.count(game.state, capital.id), before+1)
        diplomacy_envoys.settle(game, game.state, advance=True)
        self.assertEqual(diplomacy.relation(game.state, 'shu', 'wei'), 50+gains)

    def test_goodwill_refusal_returns_the_reserved_gift(self):
        from remake import diplomacy_envoys
        from unittest.mock import patch
        game = self.start()
        state = game.state
        diplomacy._change_relation(state, 'shu', 'wei', -30)
        city = state.cities['xiangyang']
        origin = treasures.count(state, city.id)
        self.assertGreaterEqual(origin, 2)
        before = game.export_save()
        with self.assertRaises(GameError):
            self.order(game, 'goodwill', resource='treasure', amount=1)
        self.assertEqual(game.export_save(), before)
        self.order(game, 'goodwill', resource='treasure', amount=2)
        arrival, = (row['arrival_turn'] for row in game.state.extension['diplomacy']['envoys'].values())
        with patch.object(diplomacy, 'gift_chance', return_value=0):
            while game.state.turn < arrival:
                game._complete_turn(game.state)
        self.assertEqual(treasures.count(game.state, city.id), origin)
        self.assertEqual(diplomacy.relation(game.state, 'shu', 'wei'), 20)
        result, = [row for row in game.state.extension['events']['items'] if row['kind']=='diplomacy_result']
        self.assertFalse(result['details']['success'])
        self.assertFalse(diplomacy_envoys.busy(game.state))
        game.validate(game.state)

    def test_simultaneous_envoys_resolve_in_the_same_order_after_json_round_trip(self):
        game = self.start()
        diplomacy._change_relation(game.state, 'shu', 'wei', -21)
        city = game.state.cities['xiangyang']
        envoys = sorted(city.roster.officer_ids[:2], reverse=True)
        for envoy in envoys:
            game.command('diplomacy', dict(action='goodwill', city=city.id, target='wei',
                         envoy=envoy, resource='gold', amount=200), game.revision)
        arrival, = {row['arrival_turn'] for row in game.state.extension['diplomacy']['envoys'].values()}
        restored = Campaign(game.catalog)
        restored.load_save(json.loads(json.dumps(game.export_save(), sort_keys=True)), 0)

        def settle(campaign):
            while campaign.state.turn < arrival:
                campaign._complete_turn(campaign.state)
            return [row for row in campaign.state.extension['events']['items']
                    if row['kind'] == 'diplomacy_result']

        results = settle(game)
        self.assertEqual(len(results), 2)
        self.assertEqual(results, settle(restored))
        self.assertEqual(game.state.rng, restored.state.rng)

    def test_battle_result_overrides_a_high_diplomacy_score(self):
        game = self.start()
        state = game.state
        diplomacy._change_relation(state, 'shu', 'wei', 140)
        source, target = (state.cities[key] for key in ('nanyang', 'xiangyang'))
        game._start_expanded_battle(state, source, target, source.roster.officer_ids[:1], manual_deployment=True)
        confirm_default_placement(game)
        battle = game.state.battle['id']
        game.command('retreat', {'battle_id':battle}, game.revision)
        game.command('settle', {'battle_id':battle}, game.revision)
        self.assertEqual(diplomacy.relation(game.state, 'wei', 'shu'), 0)
        self.assertEqual(diplomacy.relation(game.state, 'wu', 'shu'), 50)

    def test_attack_request_has_a_result_and_intimacy_guarantees_acceptance(self):
        for initial, success in [(80, False), (100, True)]:
            with self.subTest(initial=initial):
                game = self.start()
                state = game.state
                diplomacy.reconcile_treaty(state, 'shu', 'wu', duration=20)
                diplomacy._change_relation(state, 'shu', 'wu', initial-50)
                state.cities['nanjun'].grain = 0
                preview = next(t for t in diplomacy.view(game,state)['targets'] if t['id']=='wu')
                self.assertEqual(preview['rates']['request_attack']['nanyang'],100 if success else 0)
                self.order(game, 'request_attack', target='wu', attack_city='nanyang')
                result = game.state.extension['events']['items'][-1]['details']
                self.assertEqual((result['success'], result['score']), (success, initial+(10 if success else -10)))
                self.assertEqual(diplomacy.requested_target(game.state, 'wu'), 'nanyang' if success else None)

    def test_official_opening_diplomacy_and_xiang_boundary(self):
        from unittest.mock import patch
        from remake import strategic_ai
        examples = (
            ('184-02', 'han', 'yellow_turban', 0, False),
            ('184-02', 'han', 'liu_yan', 50, True),
            ('190-01', 'wei', 'dong_zhuo', 0, False),
            ('190-01', 'yuan_shao', 'shu', 50, True),
            ('194-06', 'wei', 'lubu', 0, False),
            ('198-03', 'wei', 'shu', 80, True),
            ('200-01', 'wuhuan', 'yuan_shao', 50, True),
            ('200-01', 'wei', 'yuan_shao', 0, False),
            ('202-06', 'yuan_shang', 'yuan_tan', 40, False),
            ('207-09', 'shu', 'liu_biao', 50, True),
            ('208-10', 'shu', 'wu', 80, True),
            ('211-07-tongguan', 'ma_teng', 'han_sui', 80, True),
            ('215-08', 'shu', 'wu', 40, False),
            ('217-07', 'wei', 'wu', 80, True),
            ('219-07', 'wei', 'wu', 80, True),
            ('219-07', 'shu', 'wu', 0, False),
            ('221-07', 'shu', 'wu', 0, False),
            ('227-02', 'shu', 'wu', 80, True),
            ('234-02', 'shu', 'wu', 80, True),
            ('238-01', 'goguryeo', 'wei', 50, True),
            ('249-01', 'shu', 'wu', 80, True),
            ('263-05', 'shu', 'wu', 80, True),
        )
        for date, first, second, score, allied in examples:
            with self.subTest(date=date, pair=(first, second)):
                game = Campaign(Catalog(ROOT/'game/data/campaigns'/f'{date}.json'))
                game.command('new', dict(faction='observer', seed=2026), 0)
                self.assertTrue(diplomacy.modern(game.state))
                self.assertEqual(diplomacy.relation(game.state, first, second), score)
                self.assertEqual(historical_campaigns.allied(game.state, first, second), allied)
        game = Campaign(Catalog(ROOT/'game/data/campaigns/215-08.json'))
        game.command('new', dict(faction='observer', seed=2026), 0)
        owners = tuple(game.state.cities[i].owner for i in ('nanjun','lingling','wuling','jiangxia','changsha','guiyang'))
        with patch.object(strategic_ai, '_open_ai_queue'):
            game.command('observe_turn', {}, game.revision)
        self.assertTrue(historical_campaigns.allied(game.state, 'shu', 'wu'))
        self.assertEqual(diplomacy.relation(game.state,'shu','wu'),50)
        self.assertEqual(tuple(game.state.cities[i].owner for i in ('nanjun','lingling','wuling','jiangxia','changsha','guiyang')), owners)
        receipt, = [row for row in game.state.extension['events']['items']
                    if row['kind'] == historical_campaigns.XIANG_BOUNDARY]
        self.assertEqual(receipt['turn'], 2)
        save = game.export_save(compact=True)
        loaded = Campaign(game.catalog)
        loaded.load_save(save, 0)
        self.assertEqual(loaded.export_save(compact=True), save)

    def test_nine_actual_departures_consume_only_the_city_slots(self):
        game = Campaign(Catalog(ROOT/'game/data/campaigns/207-09.json'))
        game.command('new', dict(faction='wei', seed=2026), 0)
        for city in ('nanyang', 'xincheng'):
            game.state.cities[city].grain = 1000000
        def candidates(key):
            return [i for i in game.state.cities[key].roster.officer_ids
                    if game.state.officers[i].troops and game.state.officers[i].health]
        from remake.officers import OFFICER_TROOP_CAP
        officers = candidates('nanyang')
        self.assertGreaterEqual(len(officers), 10)
        # Keep a fully supplied garrison through nine independent departures:
        # normal roster rebalancing gives the strongest remaining officers troops first.
        for ident in officers:
            officer = game.state.officers[ident]
            game.state.soldiers['initial'] += OFFICER_TROOP_CAP - officer.troops
            officer.troops = OFFICER_TROOP_CAP
        for ident in officers[:9]:
            game.command('depart', dict(source='nanyang', target='yiyang', officers=[ident]), game.revision)
        before = game.export_save()
        with self.assertRaisesRegex(GameError, '9支'):
            game.command('depart', dict(source='nanyang', target='yiyang', officers=[officers[9]]), game.revision)
        self.assertEqual(game.export_save(), before)
        game.command('depart', dict(source='xincheng', target='xiangyang', officers=candidates('xincheng')[:1]), game.revision)
        self.assertEqual(len(game.state.extension['travel']['marches']), 10)
        self.assertEqual(command_books.view(game, game.state)['city_departures'], dict(nanyang=9, xincheng=1))
        self.assertEqual(command_books.remaining(game.state, 'wei'), 30)
        game._complete_turn(game.state)
        self.assertTrue(command_books.can_depart(game.state, 'nanyang'))


class FriendlyTradeTests(unittest.TestCase):
    def setUp(self):
        from remake.session import CampaignSession
        self.session = CampaignSession([ROOT / 'game/data/campaigns/208-10.json'], record_journal=False)
        self.session.command('new', dict(faction='shu', seed=2026, full_world=True), 0)
        self.game = self.session.game
        self.state = self.game.state

    def quote(self, resource='grain', direction='buy'):
        data = diplomacy.view(self.game, self.state)
        target = next(t for t in data['targets'] if t['id'] == 'wu')
        q = next(q for q in target['trade'] if q['resource'] == resource and q['direction'] == direction)
        envoy = next(c['envoys'][0]['id'] for c in data['cities'] if c['id'] == q['city'])
        return q, dict(action='trade', city=q['city'], envoy=envoy, target='wu', resource=resource,
                       direction=direction, partner_city=q['partner_city'], rate=q['rate'], batches=1)

    def check_transfer(self, resource, direction):
        from remake import grain_market
        q, order = self.quote(resource, direction)
        before = command_books.remaining(self.state, 'shu')
        keys = order['city'], order['partner_city']
        def balances(state):
            return [(state.cities[k].gold, state.cities[k].grain if resource == 'grain' else treasures.count(state, k))
                    for k in keys]
        prior = balances(self.state)
        market = deepcopy(grain_market.row(self.state, keys[0]))
        ledger = deepcopy(self.state.extension['treasury']['ledger'])
        self.session.command('diplomacy', order, self.session.revision)
        after = self.session.game.state
        actual = balances(after)
        sign = 1 if direction == 'buy' else -1
        for i in range(2):
            self.assertEqual(actual[i], (prior[i][0] - sign*q['rate'], prior[i][1] + sign*q['size']))
            sign *= -1
        self.assertEqual(market, grain_market.row(after, keys[0]))
        self.assertEqual(ledger, after.extension['treasury']['ledger'])
        self.assertEqual(command_books.remaining(after, 'shu'), before-command_books.cost('diplomacy'))
        self.assertEqual(after.extension['officer_actions'][str(order['envoy'])], after.turn)
        saved = self.session.export_save(compact=True)
        with self.assertRaises(GameError):
            self.session.command('diplomacy', order, self.session.revision)
        self.assertEqual(self.session.export_save(compact=True), saved)
        self.session.load_save(saved, self.session.revision)
        self.assertEqual(balances(self.session.game.state), actual)

    def test_normal_trade_cutoff_first_trade_only_and_compact(self):
        from remake import friendly_trade, dynamic_diplomacy as dynamics
        state, game = self.state, self.game
        def target():
            return next(t for t in diplomacy.view(game, game.state)['targets'] if t['id']=='han_xuan')
        with patch.object(diplomacy, 'active_conflicts', wraps=diplomacy.active_conflicts) as scan:
            row = target()
            self.assertEqual(scan.call_count, 1)
        self.assertEqual(row['score'], 50)
        q = row['trade'][0]
        city = q['city']
        def order(action, **details):
            actor = diplomacy._envoys(game.state, game.state.cities[city], game._march_ids(game.state))[0]
            game.command('diplomacy', dict(action=action, target='han_xuan', city=city,
                         envoy=actor.runtime_id, **details), game.revision)
        fields = {k:q[k] for k in friendly_trade.FIELDS - {'batches'}}
        diplomacy._change_relation(state,'shu','han_xuan',-1)
        self.assertNotIn('trade', target())
        before = game.export_save()
        with self.assertRaises(GameError):
            order('trade', **fields, batches=1)
        self.assertEqual(game.export_save(), before)
        diplomacy._change_relation(state,'shu','han_xuan',1)
        order('trade', **fields, batches=1)
        self.assertEqual(target()['score'], 51)
        self.assertTrue(target()['actions']['commerce'])
        dynamics.record_trade(game.state, 'han_xuan', 'shu')
        self.assertEqual(target()['score'], 51)
        order('commerce')
        self.assertEqual(target()['agreements'], {'commerce':12})
        saved = game.export_save()
        game.load_save(saved, game.revision)
        self.assertEqual(game.export_save(), saved)
        game._complete_turn(game.state)
        diplomacy.synchronize(game, game.state)
        dynamics.record_trade(game.state, 'shu','han_xuan')
        self.assertEqual(target()['score'], 53)
        self.assertFalse(target()['actions']['commerce'])

    def test_trade_search_skips_distant_partners_and_battle_clears_terms(self):
        from remake import friendly_trade, dynamic_diplomacy as dynamics
        with patch.object(friendly_trade, '_reachable', wraps=friendly_trade._reachable) as walk:
            offers = friendly_trade.offers(self.game, self.state, 'shu', ['jiangxia'],
                                           list(self.game.catalog.factions))
        self.assertIn('wu', offers)
        self.assertLess(walk.call_count, 20)
        self.assertEqual(diplomacy.relation(self.state,'realm_yamatai','realm_kuna'), 20)
        dynamics.record_trade(self.state, 'shu','wu')
        key = 'shu|wu'
        diplomacy._pool(self.state)['commerce'] = {key:self.state.turn+12}
        diplomacy.battle_relations(self.game, self.state, dict(attacker='shu', defender='wu', extended={}))
        self.assertNotIn(key, diplomacy._section(self.state, dynamics.TRADE))
        self.assertNotIn(key, diplomacy._section(self.state, 'commerce'))

    def test_purchase_and_restore_grain(self):
        self.check_transfer('grain', 'buy')

    def test_purchase_and_restore_treasure(self):
        self.check_transfer('treasure', 'buy')

    def test_sell_and_restore_treasure(self):
        self.check_transfer('treasure', 'sell')

    def test_sale_only_to_understocked_partner_with_cash(self):
        from remake import friendly_trade
        state = self.state
        other = state.cities['chaisang']
        other.grain = 0
        other.gold = friendly_trade.CASH_FLOOR
        def quotes():
            return [q for q in friendly_trade.offers(self.game, state, 'shu', ['jiangxia'], ['wu']).get('wu', [])
                    if q['resource'] == 'grain' and q['direction'] == 'sell' and q['partner_city'] == other.id]
        self.assertFalse(quotes())
        other.gold += 1000
        q = quotes()[0]
        self.assertLessEqual(q['rate']*q['maximum'], 1000)
        envoy = diplomacy._envoys(state, state.cities['jiangxia'], self.game._march_ids(state))[0].runtime_id
        order = dict(action='trade', city=q['city'], envoy=envoy, target='wu', resource='grain',
                     direction='sell', partner_city=other.id, rate=q['rate'], batches=q['maximum'])
        diplomacy.execute(self.game, state, order, 'shu')
        self.assertEqual(other.grain, q['size']*q['maximum'])
        self.assertGreaterEqual(other.gold, friendly_trade.CASH_FLOOR)

    def test_reject_stale_rate_hostility_capacity_and_unreachable_counterparty_atomically(self):
        from remake import public_granary
        q, order = self.quote()
        state = self.state
        def reject(**fields):
            before = digest(self.game.export_save())
            with self.assertRaises(GameError):
                diplomacy.execute(self.game, state, order | fields, 'shu')
            self.assertEqual(digest(self.game.export_save()), before)
        for value in (True, -1, 0, 1.5, q['maximum']+1):
            reject(batches=value)
        reject(rate=q['rate']-1)
        reject(partner_city=q['city'])
        reject(direction='unknown')
        reject(resource='gold')
        with patch.object(diplomacy, 'active_conflicts', return_value=(set(), {('wu', 'shu')})):
            reject()
        with patch.object(self.game, '_known_routes', return_value=[]):
            reject()
        with patch.object(public_granary, 'room', return_value=q['size']-1):
            reject()
        diplomacy._pool(state)['relations'][diplomacy._pair('shu','wu')] = 49
        # A scripted alliance imposes a floor of 50. Remove it for a true 49.
        with patch.object(historical_campaigns, 'historical_allied', return_value=False):
            reject()

    def test_ai_emergency_respects_player_and_invalidates_both_budgets(self):
        from types import SimpleNamespace
        from remake import friendly_trade, grain_market
        state = self.state
        state.phase = 'ai'
        market = grain_market.row(state, 'jiangxia')
        state.cities['jiangxia'].grain = 0
        state.cities['jiangxia'].gold = 2000
        ai = SimpleNamespace(state=state, game=self.game, economy_plans=dict(shu=1, wu=1),
                             grain_outlooks=dict(shu=1, wu=1))
        shortages = {'jiangxia': SimpleNamespace(zero_in=1, first_missing=1200)}
        state.player = 'wu'
        # Only Wu may offer grain here. Normal third parties now qualify too.
        for owner in {c.owner for c in state.cities.values()} - {'shu','wu','neutral'}:
            diplomacy._pool(state)['relations'][diplomacy._pair('shu', owner)] = 49
        market['stock'] = 0
        self.assertFalse(friendly_trade.emergency_purchase(ai, 'shu', shortages))
        state.player = observer.SEAT
        shortages['jiangxia'].zero_in = 0
        market['stock'] = 1000
        self.assertFalse(friendly_trade.emergency_purchase(ai, 'shu', shortages))
        market['stock'] = 0
        self.assertTrue(friendly_trade.emergency_purchase(ai, 'shu', shortages))
        self.assertEqual(state.cities['jiangxia'].grain, 2000)
        self.assertFalse(ai.economy_plans or ai.grain_outlooks)
        self.assertFalse(friendly_trade.emergency_purchase(ai, 'shu', shortages))

    def test_rejected_persuasion_leaves_roster_and_skips_world_reconciliation(self):
        game, state = self.game, self.state
        city = state.cities['jiangxia']
        actor = city.roster.officer_ids[0]
        target = state.cities['chaisang'].roster.officer_ids[0]
        choice = dict(actor=actor, id=target, method='persuade_officer', chance=5)
        with patch.object(type(state.rng), 'next', return_value=99), patch.object(game, '_reconcile_factions') as reconcile:
            self.assertTrue(domestic._personnel(game, state, city, choice))
            self.assertEqual(state.officers[target].faction_id, 'wu')
            self.assertFalse(domestic.can_attempt(state, 'shu', target))
            reconcile.assert_not_called()

    def test_envoy_graph_and_equipment_views_do_not_leak_changes(self):
        from remake import diplomacy_envoys, equipment
        game, state = self.game, self.state
        with game._strategy_routes():
            with patch.object(diplomacy_envoys.route_hazards, '_python_route_allowed',
                              wraps=diplomacy_envoys.route_hazards._python_route_allowed) as allowed:
                first = diplomacy_envoys._roads(game, state)
                calls = allowed.call_count
                self.assertGreater(calls, 0)
                self.assertIs(first, diplomacy_envoys._roads(game, state))
                self.assertEqual(allowed.call_count, calls)
                with patch.object(game, '_known_routes', return_value=[]):
                    self.assertEqual(diplomacy_envoys._roads(game, state), {})
        for field in ('source', 'signature'):
            person = next(k for k, row in game.catalog.data['equipment_initial'].items() if row.get(field))
            view = equipment.initial_view(game, person)
            view['initial'][field].clear()
            self.assertTrue(equipment.initial_view(game, person)['initial'][field])

    def test_reconciliation_rechecks_new_owner_and_living_officers_in_same_turn(self):
        class Roster(dict):
            scans = 0
            def items(self):
                self.scans += 1
                return super().items()
        state = self.state
        state.officers = Roster(state.officers)
        self.game._reconcile_factions(state)
        first = state.officers.scans
        self.assertEqual(first, 1)
        for city in state.cities.values():
            if city.owner == 'shu':
                city.owner = 'wu'
        for person in state.officers.values():
            if person.faction_id == 'shu':
                person.alive = False
        self.game._reconcile_factions(state)
        self.assertIn('shu', state.extension['ended_factions'])
        self.assertEqual(state.officers.scans, 2*first)


if __name__ == '__main__':
    unittest.main()
