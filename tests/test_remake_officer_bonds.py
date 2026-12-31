"""The social opt-in, not the calendar or the previews, owns tie changes."""

from pathlib import Path
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
from remake import (
    campaign,
    households as h,
    officer_bonds as rel,
    command_books,
    civil_staff as staff,
    battle_command as bc,
    diplomacy,
    domestic,
    succession,
    tactic_effects as tactics,
    treasures,
    women_debut,
)
from remake.errors import GameError


class Bonds(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = campaign.Catalog(ROOT / 'game/data/campaigns/208-10.json')

    def start(self, owner='shu', enabled=True):
        self.g = campaign.Campaign(self.catalog)
        self.city = 'jiangxia' if owner == 'shu' else 'wei'
        extra = dict(officer_bonds=True) if enabled else {}
        self.g.command('new', dict(seed=2026, faction=owner, households=True, **extra), 0)

    @property
    def state(self):
        return self.g.state

    @property
    def pool(self):
        return self.state.extension['households']

    def order(self, action='bond_action', **kw):
        self.g.command('strategy', dict(city=self.city, action=action, **kw), self.g.revision)

    def reject(self, **kw):
        before = self.g.export_save(), self.g.revision
        with self.assertRaises(GameError):
            self.order(**kw)
        self.assertEqual(before, (self.g.export_save(), self.g.revision))

    def edge(self, a, b):
        return rel.graph(self.state)['edges'][rel.pair(a, b)]

    def score(self, a, b):
        self.assertEqual(rel.score(self.state, a, b), rel.score(self.state, b, a))
        return rel.score(self.state, a, b)

    def advance(self, n=1):
        for _ in range(n):
            s = self.state
            s.year, m = divmod(staff.month_index(s) + 1, 12)
            s.month = m + 1
            h.settle(self.g, s)
            h.settle(self.g, s)
            h.validate(self.g, s)

    def deliver_midmonth(self):
        self.state.day = 11
        h.settle(self.g, self.state)
        h.settle(self.g, self.state)
        h.validate(self.g, self.state)

    def reload(self):
        saved = self.g.export_save(compact=True)
        self.g.load_save(saved, self.g.revision)
        self.assertEqual(saved, self.g.export_save(compact=True))

    @staticmethod
    def proposal(direction='receive', gold=0, grain=0, equipment='', city=''):
        return dict(direction=direction, gold=gold, grain=grain, equipment=equipment, city=city)

    def test_political_prices_follow_rank_personality_and_actual_opponents(self):
        from remake import diplomatic_terms as prices, marriage_negotiation as treaty
        self.start()
        s = self.state
        with patch.object(diplomacy,'active_conflicts', wraps=diplomacy.active_conflicts) as conflicts, \
             patch.object(prices,'strengths', wraps=prices.strengths) as powers:
            book = h.view(self.g,s)
            self.assertEqual((powers.call_count,conflicts.call_count),(1,1))
        a,b = (next(p for p in book['candidates'] if p['key']==k) for k in (951,564))
        self.assertEqual((a['role'],b['role']), ('ruler','close'))
        def score(row):
            return treaty.political_score(row,a,b,50)
        normal = book['negotiation']['realms']['wu']
        self.assertGreater(score(normal),treaty.political_score(normal,dict(a,standing=2),b,50))
        self.assertGreater(score(normal),treaty.political_score(normal,a,dict(b,merit=b['merit']+3),50))
        diplomacy._change_relation(s,'shu','wu',-60)
        poor = prices.political_terms(s,())['wu']
        self.assertLess(score(poor),score(normal)-50)
        self.assertGreater(poor['gap'],normal['gap'])
        # Two opposing columns and the reverse front still describe one rival.
        fronts = [('wei','wu'),('wei','wu'),('wu','wei')]
        pressure = prices.political_terms(s,fronts)['wu']
        self.assertEqual(pressure['other_front']['enemies'],['wei'])
        self.assertGreater(score(pressure),score(poor))
        self.assertLess(score(prices.political_terms(s,[('wei','shu')])['wu']),score(poor))
        self.assertEqual(prices.political_terms(s,[('shu','wu')])['wu']['war'],0)
        diplomacy._change_relation(s,'shu','wu',100)
        intimate = prices.political_terms(s,fronts)['wu']
        self.assertEqual((intimate['gap'],intimate['war']),(0,0))
        self.assertGreater(score(intimate)-b['transfer'],0)

    def test_marriage_cedes_ruler_seat_and_another_town_without_double_spending(self):
        self.start('wei')
        self.city='wei'
        offer=dict(direction='alliance',gold=0,grain=0,equipment='',cities=['wei','beihai'],treasure=0,risk=False)
        self.reject(action='marry',first=520,second=564,offer=dict(offer,cities=['wei','wei']))
        self.reject(action='marry',first=520,second=564,offer=dict(offer,cities=['wujun']))
        old=self.state
        self.order('marry',first=520,second=564,offer=offer)
        s=self.state
        self.assertEqual([s.cities[k].owner for k in offer['cities']],['wu','wu'])
        self.assertEqual(s.cities['wei'].gold,old.cities['wei'].gold-h.COSTS['treaty'])
        self.assertTrue(diplomacy.allied(s,'wei','wu'))
        self.assertEqual(s.extension['leaders']['wei'],520)
        self.assertTrue(any(520 in c.roster.officer_ids for c in s.cities.values() if c.owner=='wei'))
        self.reload()

    def test_diplomatic_exchange_releases_only_mutual_prisoners(self):
        self.start('wei')
        self.capture(564)
        self.capture(554)
        self.capture(525,'wu','wujun')
        self.capture(146)
        def offer(k):
            return dict(cities=[],officer=None,prisoner=k,gold=0,grain=0,treasure=0)
        def order(k):
            self.g.command('diplomacy',dict(city='wei',target='wu',envoy=520,action='bargain',
                partner_city='wujun',give=dict(offer(k),gold=1500),take=offer(525),risk=False,
                attack_city='',pact='none',secondary=False,spouses=[]),self.g.revision)
        before=self.g.export_save()
        with self.assertRaises(GameError):
            order(146)
        self.assertEqual(before,self.g.export_save())
        order(564)
        self.assertEqual(set(self.state.extension['diplomacy']['prisoners']),{'146','554'})
        for key,city in ((564,'wujun'),(525,'wei')):
            self.assertIn(key,self.state.cities[city].roster.officer_ids)
            self.assertEqual(self.state.officers[key].faction_id,self.state.cities[city].owner)
        self.reload()

    def test_combined_wedding_uses_identical_prices_and_family_eligibility(self):
        self.start()
        def order(first,gold):
            blank=dict(cities=[],officer=None,prisoner=None,gold=0,grain=0,treasure=0)
            self.g.command('diplomacy',dict(city='jiangxia',target='wu',envoy=439,action='bargain',
                partner_city='wujun',give=dict(blank,gold=gold),take=blank,risk=False,
                attack_city='',pact='marriage_alliance',secondary=False,spouses=[first,564]),self.g.revision)
        before=self.g.export_save()
        with self.assertRaises(GameError):
            order(439,900)
        self.assertEqual(before,self.g.export_save())
        order(951,0)
        self.assertEqual(self.pool['couples'][-1]['parents'],[951,564])
        self.assertEqual(self.pool['couples'][-1]['agreement'],'alliance')
        self.assertTrue(diplomacy.allied(self.state,'shu','wu'))
        self.assertEqual(self.state.cities['jiangxia'].gold,1000)
        self.reload()

    def test_risky_treaty_failure_spends_only_one_book(self):
        self.start()
        before=self.state
        offer=dict(direction='receive',gold=120,grain=0,treasure=0,cities=[],equipment='',risk=True)
        with patch.object(type(before.rng),'next',return_value=99) as draw:
            self.order('marry',first=951,second=564,offer=offer)
            self.assertEqual(draw.call_count,1)
        self.assertEqual(self.pool['couples'],[])
        self.assertEqual(self.state.cities['jiangxia'].gold,before.cities['jiangxia'].gold)
        self.assertEqual(command_books.remaining(self.state,'shu'),command_books.remaining(before,'shu')-1)
        self.reload()

    def test_all_but_one_requires_exact_displacement_warning_and_keeps_all_troops(self):
        self.start('wei')
        owned = [c for c in self.state.cities.values() if c.owner=='wei']
        original = {i for c in owned for i in c.roster.officer_ids}
        excess = len(original) - self.g.catalog.rules.city_officer_capacity
        self.assertGreater(excess,0)
        offer = dict(direction='alliance',gold=0,grain=0,equipment='',treasure=0,risk=False,
                     cities=[c.id for c in owned if c.id!='anping'])
        self.reject(action='marry',first=520,second=564,offer=offer)
        old = self.state
        self.order('marry',first=520,second=564,offer=dict(offer,overflow=excess))
        s = self.state
        self.assertEqual([c.id for c in s.cities.values() if c.owner=='wei'],['anping'])
        retained = s.cities['anping']
        self.assertIn(520, retained.roster.officer_ids)
        displaced = original-set(retained.roster.officer_ids)
        self.assertEqual(len(displaced),excess)
        self.assertEqual(retained.reserves, old.cities['anping'].reserves+sum(old.officers[k].troops for k in displaced))
        for k in displaced:
            self.assertIsNone(s.officers[k].faction_id)
            self.assertEqual(s.extension['free_locations'][str(k)],'anping')
        self.reload()

    def test_full_stock_is_not_a_guarantee_and_only_one_kind_is_required(self):
        self.start()
        old = self.state
        available = treasures.count(old,'jiangxia')
        offer = dict(direction='receive',equipment='',cities=[],risk=False,gold=0,grain=0,treasure=available,pool=True)
        self.assertEqual([c.id for c in old.cities.values() if c.owner == 'shu'], ['jiangxia'])
        self.assertEqual(available,2)
        rel.change(self.state,951,564,-8,'visit')
        # Ten points of treasure, sixteen needed. Even giving everything only buys a 25% chance.
        self.reject(action='marry',first=951,second=564,offer=offer)
        with patch.object(type(old.rng),'next',return_value=25):
            self.order('marry',first=951,second=564,offer=dict(offer,risk=True))
        self.assertEqual(treasures.count(self.state,'jiangxia'),available)
        with patch.object(type(old.rng),'next',return_value=24):
            self.order('marry',first=951,second=564,offer=dict(offer,risk=True))
        self.assertEqual(treasures.count(self.state,'jiangxia'),0)
        self.assertEqual(treasures.count(self.state,'wujun'),treasures.count(old,'wujun')+available)
        self.assertEqual(self.state.cities['jiangxia'].grain,old.cities['jiangxia'].grain)
        self.assertEqual(self.state.cities['jiangxia'].gold,old.cities['jiangxia'].gold-100)
        self.reload()

    def test_pooled_wedding_gifts_protect_fee_and_use_other_towns(self):
        self.start('wei')
        self.city='wei'
        terms=dict(direction='alliance',equipment='',cities=[],risk=False,gold=3600,grain=0,treasure=0)
        self.reject(action='marry',first=520,second=564,offer=terms)
        old=self.state
        total=lambda state:sum(c.gold for c in state.cities.values() if c.owner=='wei')
        self.order('marry',first=520,second=564,offer=dict(terms,pool=True))
        self.assertEqual(self.state.cities['wei'].gold,0)
        self.assertEqual(total(old)-total(self.state),3700)
        self.assertEqual(self.state.cities['wujun'].gold-old.cities['wujun'].gold,3600)
        self.reload()

    def test_exchange_both_real_equipment_items_and_reject_wrong_donor(self):
        from remake import marriage_negotiation as treaty
        self.start('wei')
        q=diplomacy.view(self.g,self.state)['exchange']['owners']
        def eligible(a,b,k):
            return next(x for x in q[a]['cities'][k]['items'] if x['equipped'] and
                        f"{x['slot']}:{x['item']}" not in q[b]['owned'])
        armor=eligible('wei','wu','wei')
        sword=eligible('wu','wei','wujun')
        blank=dict(cities=[],officer=None,prisoner=None,gold=0,grain=0,treasure=0)
        def trade(token):
            self.g.command('diplomacy',dict(city='wei',target='wu',envoy=520,action='bargain',
                partner_city='wujun',give=dict(blank,equipment=token,gold=1000),risk=False,
                take=dict(blank,equipment=sword['token']),attack_city='',pact='none',secondary=False,
                spouses=[]),self.g.revision)
        before=self.g.export_save()
        with self.assertRaises(GameError):
            trade(sword['token'])
        self.assertEqual(before,self.g.export_save())
        trade(armor['token'])
        for item, owner in ((armor,'wu'),(sword,'wei')):
            key=self.state.extension['leaders'][owner]
            self.assertIn(f"{item['slot']}:{item['item']}",treaty._owned(self.state,key))
            self.assertEqual(getattr(self.state.officers[item['donor']],item['slot']+'_id'),0)
        self.reload()

    def test_sworn_brothers_can_sign_diplomatic_marriages_without_becoming_heirs(self):
        for first in (146, 655):
            with self.subTest(first=first):
                self.start()
                before = self.g.export_save(compact=True)
                with patch.object(succession, 'family_index', wraps=succession.family_index) as scan:
                    people = {p['key']: p for p in h.view(self.g, self.state)['candidates']}
                    self.assertEqual(scan.call_count, 1)
                self.assertEqual(self.g.export_save(compact=True), before)
                self.assertEqual((people[first]['role'], people[first]['standing']), ('sworn', 2))
                self.assertNotIn('dynasty', people[182])  # Guan Ping does not inherit the oath.
                self.assertNotIn(first, succession.family_priorities(self.state, 951, [first]))
                self.order('marry', first=first, second=564, offer=self.proposal(gold=600))
                self.assertEqual(self.pool['couples'][-1]['parents'], [first, 564])
                self.assertNotIn('dynasty', next(p for p in h._candidates(self.g, self.state)
                                                if p['key'] == first))
                self.assertFalse(any(p['owner'] == 'wu' for p in h._candidates(self.g, self.state)))
                self.reload()

    def test_only_direct_oaths_to_current_ruler_apply_and_refresh_in_turn(self):
        self.start()
        s = self.state
        def roles():
            return {p['key']: p.get('role') for p in h._candidates(self.g, self.state)}
        rel.change(s, 951, 999, 15, 'visit')
        rel._edge(rel.graph(s), 146, 98, 'sworn', 90)
        self.assertIsNone(roles()[999])
        self.assertIsNone(roles()[98])
        self.order(first=999, second=951, op='sworn')
        self.assertEqual(roles()[999], 'sworn')
        self.reload()
        self.assertEqual(roles()[999], 'sworn')
        self.state.extension['leaders']['shu'] = 146
        self.assertIsNone(roles()[999])
        self.assertEqual(roles()[98], 'sworn')
        self.assertEqual(roles()[951], 'sworn')

    def test_ma_dai_qualifies_only_when_free_to_act_and_not_by_surname(self):
        self.g = campaign.Campaign(campaign.Catalog(ROOT / 'game/data/campaigns/200-01.json'))
        self.g.command('new', dict(seed=2026, faction='ma_teng', households=True, officer_bonds=True), 0)
        before = self.g.export_save(compact=True)
        self.assertNotIn(765, {p['key'] for p in h._candidates(self.g, self.state, away={765})})
        people = {p['key']:p for p in h._candidates(self.g, self.state)}
        self.assertEqual(people[765]['role'], 'kin')
        for key in (759, 769):  # Ma Xiu and Ma Tie
            self.assertEqual(people[key]['role'], 'close')
        self.assertNotIn('dynasty', people[758])  # Ma Wan
        self.assertEqual(self.g.export_save(compact=True), before)

    def test_marriage_supplement_distinguishes_half_siblings_kin_and_social_ties(self):
        self.start()
        s = self.state
        homes, places, _ = h._household_index(s)
        from remake import marriage_negotiation as treaty
        before = self.g.export_save(compact=True)
        roles = treaty.dynasties(self.g, s, set(homes), places)
        self.assertEqual(roles[557], ('kin', 2))  # Sun Quan's niece
        self.assertEqual(roles[504], ('kin', 2))  # Cao Xiu
        self.assertEqual(roles[522], ('close', 6))  # Cao Chong
        self.assertNotIn(182, roles)  # Guan Ping cannot inherit Guan Yu's oath.
        self.assertEqual(self.g.export_save(compact=True), before)
        # The fixed register is not injected into succession or the social graph.
        self.assertNotIn(522, succession.family_priorities(s, 520, [522]))
        father = s.officers[520].person_id
        self.assertIn(father, h._line(s, 522)['parents'])
        self.assertNotIn(father, h._line(s, 522, recorded=True)['parents'])
        brother = dict(h._line(s, 522), female=False, surname='曹')
        sister = dict(h._line(s, 'historical-lady-qinghe'), female=True, surname='清河')
        self.assertFalse(h._compatible(brother, sister))  # Shared parent, even with different surnames.

    def test_sun_shangxiang_is_family_under_either_brother_before_service(self):
        self.g = campaign.Campaign(campaign.Catalog(ROOT / 'game/data/campaigns/200-01.json'))
        self.g.command('new', dict(seed=2026, faction='shu', households=True, officer_bonds=True), 0)
        state = self.state
        state.year = 206
        women_debut.advance(self.g, state, self.g._ruler_child_appearance_cities(state))
        self.assertIsNone(state.officers[564].faction_id)
        for leader in (556, 552):
            state.extension['leaders']['wu'] = leader
            before = self.g.export_save(compact=True)
            with patch.object(succession, 'family_index', wraps=succession.family_index) as scan:
                person = next(p for p in h._candidates(self.g, state) if p['key'] == 564)
                self.assertEqual(scan.call_count, 1)
            self.assertEqual((person['owner'], person['role'], person['age']), ('wu', 'close', 13))
            self.assertTrue(person['uncommissioned'])
            self.assertEqual(self.g.export_save(compact=True), before)

    def test_treaty_live_balance_and_single_scan(self):
        self.start()
        before = self.g.export_save(compact=True)
        with patch.object(succession,'family_index',wraps=succession.family_index) as scan:
            book = h.view(self.g,self.state)
            self.assertEqual(scan.call_count,1)
        self.assertEqual(before,self.g.export_save(compact=True))
        self.assertEqual(self.score(951,564),50)
        q = book['negotiation']
        self.assertEqual((q['gold'], q['grain'], q['realms']['wu']['diplomacy']), (20,1000,30))
        self.assertEqual(q['realms']['wu']['gap'], 17)
        # Relation +30, power -17, position +6, merit +1, transfer -22. Zero still needs explicit risk.
        self.reject(action='marry',first=951,second=564,offer=self.proposal(gold=120))
        self.reject(action='marry',first=951,second=564,offer=self.proposal(gold=140))
        rel.change(self.state,951,564,1,'visit')
        books = command_books.remaining(self.state,'shu')
        with patch.object(h,'_candidates',wraps=h._candidates) as scan:
            self.order('marry',first=951,second=564,offer=self.proposal(gold=140))
            self.assertEqual(scan.call_count,1)
        self.assertEqual(command_books.remaining(self.state,'shu'),books-1)
        self.assertEqual(self.state.cities['jiangxia'].gold,860)
        self.assertEqual(self.state.officers[564].faction_id,'shu')
        self.assertFalse(any(p['owner']=='wu' for p in h._candidates(self.g,self.state)))
        self.reload()
        self.order('family_change',op='break_treaty',pair=0)
        self.assertEqual(self.state.officers[564].faction_id,'shu')
        self.assertTrue(any(p['owner']=='wu' for p in h._candidates(self.g,self.state)))
        self.reload()

    def test_below_neutral_mixed_offer_moves_real_property_once(self):
        self.start()
        rel.change(self.state,951,564,-5,'visit')
        before = self.state
        own, foreign = before.cities['jiangxia'],before.cities['wujun']
        key = '146:weapon:15'
        offer = self.proposal(gold=500, grain=2000, equipment=key)
        self.order('marry',first=951,second=564,offer=offer)
        new = self.state
        self.assertEqual((new.cities[own.id].gold,new.cities[own.id].grain),(own.gold-600,own.grain-2000))
        self.assertEqual((new.cities[foreign.id].gold,new.cities[foreign.id].grain),
                         (foreign.gold+500, foreign.grain+2000))
        self.assertEqual(new.cities[foreign.id].reserves,foreign.reserves+before.officers[564].troops)
        self.assertEqual((new.officers[564].troops,new.officers[146].weapon_id),(0,0))
        ledger = new.extension['equipment']
        recipient = new.officers[552].person_id
        self.assertEqual(ledger['uniques']['weapon:15']['holder'],recipient)
        self.assertEqual(ledger['reserves'][recipient]['weapon'].count(15),1)
        self.reject(action='marry',first=951,second=564,offer=offer)
        self.reload()

    def test_send_cedes_one_city_keeps_garrison_officers_and_blocks_second_treaty(self):
        self.start('wei')
        self.city = 'jiujiang'
        old = self.state.cities['xihe']
        ids = tuple(old.roster.officer_ids)
        self.assertIn(514,ids)
        self.order('marry',first=525,second=564,offer=self.proposal('send',city='xihe'))
        self.assertEqual(self.state.cities['xihe'].owner,'wu')
        self.assertTrue(set(ids).issubset(self.state.cities[self.city].roster.officer_ids))
        self.assertEqual(self.state.officers[525].faction_id,'wu')
        self.assertIn(525,self.state.cities['wujun'].roster.officer_ids)
        self.assertEqual(self.pool['couples'][0]['owner'],'wu')
        self.assertFalse(any(p['owner']=='wu' for p in h._candidates(self.g,self.state)))
        self.reload()
        self.order('family_change',op='break_treaty',pair=0)
        self.assertEqual(self.state.officers[525].faction_id,'wu')
        self.assertEqual(self.state.cities['xihe'].owner,'wu')
        self.reload()

    def test_political_ruler_keeps_primary_and_only_occupies_one_secondary_place(self):
        self.start()
        self.order('marry', first=951, second=162)
        original = deepcopy(self.pool['couples'][0])
        rel.change(self.state, 951, 564, -5, 'visit')
        offer = self.proposal('alliance', gold=60)
        self.reject(action='marry', first=951, second=564, offer=offer)
        self.reject(action='marry', first=951, second=564, secondary=True,
                    offer=self.proposal('alliance', gold=40))
        self.assertEqual(self.pool['couples'][0], original)
        before = command_books.remaining(self.state, 'shu')
        self.order('marry', first=951, second=564, secondary=True, offer=offer)
        self.assertEqual(command_books.remaining(self.state, 'shu'), before - 1)
        self.assertEqual(self.pool['couples'][0], original)
        row = self.pool['couples'][1]
        self.assertTrue(row['secondary'])
        self.assertEqual(row['parents'], [951,564])
        self.assertEqual(self.state.officers[564].faction_id, 'wu')
        self.assertFalse(any(p['owner'] == 'wu' for p in h._candidates(self.g, self.state)))
        self.reload()
        self.order('family_change', pair=1, op='break_treaty')
        self.assertTrue(h._active(self.state, self.pool['couples'][0]))
        candidates = {p['key']: p for p in h._candidates(self.g, self.state)}
        self.assertEqual(candidates[951]['used'], 0)
        self.assertIn(564, candidates)
        self.reload()

    def political_mother(self, widowed=False):
        from remake import dated_events
        self.start('wu')
        self.city = 'wujun'
        self.order('marry', first=564, second=901)
        row = self.pool['couples'][0]
        row['start'] -= 10
        row['due'] = [self.pool['month'], 0]
        self.pool['month'] -= 1
        h.settle(self.g, self.state)
        self.assertNotIn(564, {p['key'] for p in h._candidates(self.g, self.state)})
        if widowed:
            dated_events.retire_resident(self.g, self.state, self.state.officers[901], self.state.cities[self.city])
            treasures.synchronize(self.g, self.state)
            domestic.synchronize(self.g, self.state)
        else:
            self.order('family_change', pair=0, op='separate')
        self.reload()

    def test_political_mother_can_remarry_after_separation_or_widowhood_without_moving_children(self):
        for widowed in (False, True):
            with self.subTest(widowed=widowed):
                self.political_mother(widowed)
                children = deepcopy(self.pool['children'])
                self.assertTrue(children)
                with patch.object(succession, 'family_index', wraps=succession.family_index) as scan:
                    view = h.view(self.g, self.state)
                    self.assertEqual(scan.call_count, 1)
                mother = next(p for p in view['candidates'] if p['key'] == 564)
                self.assertTrue(mother['dynasty'])
                self.assertEqual(mother['children'], len(children))
                self.assertEqual(mother['previous'], 'widowed' if widowed else 'divorced')
                self.order('marry', first=564, second=951, offer=self.proposal('send', gold=100))
                self.assertEqual(self.state.officers[564].faction_id, 'shu')
                self.assertEqual(self.pool['children'], children)
                self.assertEqual(self.pool['couples'][0]['parents'], [901,564])
                self.assertEqual(self.pool['couples'][1]['parents'], [951,564])
                self.assertEqual(h._residence(self.state, self.pool['couples'][0], h._homes(self.state)).owner, 'wu')
                self.reload()

    def test_political_foreign_ruler_can_receive_a_secondary_without_changing_primary(self):
        self.start('wu')
        self.city = 'wujun'
        city = self.state.cities['jiangxia']
        people = [h._candidate(self.g, self.state, key, city, h._age(self.g, self.state, key), female)
                  for key, female in ((951, False),(162, True))]
        h._couple(self.g, self.state, *people, 'internal')
        self.reload()
        offer = self.proposal('send', gold=100)
        self.reject(action='marry', first=564, second=951, offer=offer)
        self.reject(action='marry', first=564, second=951, secondary=True, offer=self.proposal(gold=900))
        self.order('marry', first=564, second=951, secondary=True, offer=offer)
        self.assertEqual(self.state.officers[564].faction_id, 'shu')
        self.assertEqual([row['secondary'] for row in self.pool['couples']], [False, True])
        self.reload()

    def test_political_recruitment_uses_a_secondary_place_and_can_be_promoted(self):
        self.start('wei')
        self.order('marry', first=520, second=317)
        self.capture(564)
        self.capture(554)
        self.order('marry', first=520, second=564, secondary=True,
                   offer=self.proposal('recruit', gold=1000))
        self.assertIn('554', self.state.extension['diplomacy']['prisoners'])
        self.assertNotIn('564', self.state.extension['diplomacy']['prisoners'])
        self.reject(action='family_change', pair=1, op='promote')
        self.order('family_change', pair=0, op='separate')
        self.order('family_change', pair=1, op='promote')
        self.assertFalse(self.pool['couples'][1]['secondary'])
        self.assertEqual(self.pool['couples'][1]['agreement'], 'recruit')
        self.reload()

    def test_political_secondary_requires_a_ruler_with_room(self):
        self.start('wei')
        self.order('marry', first=520, second=317)
        self.city = 'jiujiang'
        self.order('marry', first=525, second=321)
        self.reject(action='marry', first=525, second=564, secondary=True,
                    offer=self.proposal('alliance', gold=600))
        self.city = 'wei'
        people = {p['key']: p for p in h._candidates(self.g, self.state, local=True)}
        for _ in range(8):
            match = h._seek(self.g, self.state, self.state.cities[self.city], people[520])
            h._couple(self.g, self.state, people[520], match, 'seek', True)
        self.reload()
        self.assertNotIn(520, {p['key'] for p in h._candidates(self.g, self.state)})
        self.reject(action='marry', first=520, second=564, secondary=True,
                    offer=self.proposal('alliance', gold=600))

    def test_two_unmarried_rulers_can_ally_without_annexation(self):
        self.start('wei')
        self.state.extension['leaders']['wu'] = 564
        self.state.officers[564].loyalty = 100
        self.reject(action='marry',first=520,second=564,offer=self.proposal('merge',gold=3400))
        self.reject(action='marry',first=520,second=564,offer=self.proposal('receive',gold=3400))
        self.reject(action='marry',first=520,second=564,offer=self.proposal('send',gold=3400))
        before = {k:c.owner for k,c in self.state.cities.items()}
        self.order('marry',first=520,second=564,offer=self.proposal('alliance',gold=600))
        self.assertEqual(before,{k:c.owner for k,c in self.state.cities.items()})
        self.assertEqual(self.state.extension['leaders']['wu'],564)
        self.assertEqual(self.state.officers[564].faction_id,'wu')
        self.assertEqual(diplomacy.expiry(self.state,'wei','wu'),self.state.turn+36)
        self.reload()
        self.order('family_change',op='break_treaty',pair=0)
        self.assertEqual(self.state.officers[564].faction_id,'wu')
        self.reload()

    def test_alliance_does_not_shorten_a_longer_pact(self):
        self.start()
        diplomacy.reconcile_treaty(self.state,'shu','wu',duration=64)
        self.order('marry',first=951,second=564,offer=self.proposal('alliance',gold=400))
        self.assertEqual(diplomacy.expiry(self.state,'shu','wu'),self.state.turn+64)
        self.assertEqual(self.state.officers[564].faction_id,'wu')
        self.reload()

    def test_diplomatic_terms_do_not_override_eligibility_or_allow_counterfeit_bids(self):
        self.start()
        bid = self.proposal(gold=1000)
        self.reject(action='marry',first=439,second=564,offer=bid)
        self.reject(action='marry',first=951,second=564)
        self.reject(action='marry',first=439,second=248,offer=bid)
        for change in (dict(score=500),dict(direction='send'),dict(direction='merge'),
                       dict(gold=1100),dict(gold=999),dict(grain=-1000),dict(grain=True),
                       dict(equipment='552:weapon:3'),dict(city='jiangxia'),dict(city='wujun')):
            self.reject(action='marry',first=951,second=564,offer=dict(bid,**change))
        with patch.object(diplomacy,'active_conflicts',return_value=(set(),{('wu','shu')})):
            self.reject(action='marry',first=951,second=564,offer=bid)
        self.start('wei')
        self.city = 'liaoxi'
        self.reject(action='marry',first=508,second=552,offer=self.proposal('send'))
        choices={p['key']:p for p in h._candidates(self.g,self.state)}
        self.assertEqual(choices[508]['age'],14)
        self.assertTrue(choices[508]["uncommissioned"])
        self.assertTrue(choices[516]['dynasty'])  # Cao Zhen, adopted

    def test_women_debut_before_service_without_pay_or_military_eligibility(self):
        from remake import payroll, women_debut
        from remake.session import CampaignSession, faction_officer_counts, faction_resources
        session = CampaignSession([ROOT/'game/data/campaigns/207-09.json'])
        session.command('new', dict(faction='wei', seed=2026, households=True, officer_bonds=True), 0)
        self.g, self.city = session.game, 'wei'
        s, c = self.state, self.g.catalog
        self.assertEqual(faction_officer_counts(c), faction_officer_counts(c, s))
        self.assertEqual(faction_resources(c), faction_resources(c, s))
        town = session.preview_city('mainland207-09', 'danyang')['city']
        self.assertNotIn(564, [o['id'] for o in town['officers']])
        self.assertEqual(town['reserves'],s.cities['danyang'].reserves)
        entries = {p['id']:p for p in self.g._expanded_catalog_view(s)['library']}
        self.assertEqual((entries[508]['debut'],entries[508]['service']), (207,209))
        self.assertEqual(entries[508]['year_state'], 'uncommissioned')
        self.assertNotIn(519, s.officers)
        for key in (508,564):
            row = s.extension[women_debut.FIELD][str(key)]
            city = s.cities[row['city']]
            self.assertNotIn(key, city.roster.officer_ids)
            self.assertNotIn(key, self.g._free_candidates(s, city))
            self.assertNotIn(s.officers[key], list(payroll._paid_roster(s,city)))
            with self.assertRaises(GameError):
                self.g._personnel_actor(s, city, key)
        self.reject(action='marry',first=508,second=520)  # Father and daughter
        self.order('marry', first=508, second=30)
        self.assertFalse(h.view(self.g,self.state)['members'][508]['serving'])
        self.reload()

    def test_women_marriage_moves_residence_then_enlists_exactly_once(self):
        from test_remake_civil_staff_campaign import CivilStaffCampaignTests
        from remake import women_debut
        self.start('wei')
        self.city = 'liaoxi'
        self.order('marry',first=508,second=552,offer=self.proposal('send',gold=360))
        self.assertIsNone(self.state.officers[508].faction_id)
        self.assertEqual(self.state.extension[women_debut.FIELD]['508'],dict(city='wujun',owner='wu'))
        self.reload()
        step = CivilStaffCampaignTests().step
        # Isolate the commission boundary from campaigns against the receiving court.
        with patch('remake.strategic_ai.StrategicAI.depart', return_value=False):
            for i in range(9):
                self.assertIsNone(self.state.officers[508].faction_id)
                step(self.g)
        s = self.state
        self.assertEqual((s.year,s.month,h._age(self.g,s,508)),(209,1,15))
        self.assertEqual(s.officers[508].faction_id,'wu')
        self.assertEqual(s.cities['wujun'].roster.officer_ids.count(508),1)
        self.assertNotIn('508',s.extension[women_debut.FIELD])
        self.assertIn('519',s.extension[women_debut.FIELD])
        self.assertEqual(self.pool['couples'][0]['parents'],[552,508])
        before = self.g.export_save(compact=True)
        self.g._spawn_eligible(s)
        self.assertEqual(before,self.g.export_save(compact=True))
        self.reload()

    def test_women_wait_for_a_vacancy_and_can_enter_another_city_of_the_same_realm(self):
        from remake import women_debut
        self.start('wei')
        s = self.state
        s.year = 209
        home = s.extension[women_debut.FIELD]['508']['city']
        capacity = self.catalog.rules.city_officer_capacity
        with patch.object(self.g, '_city_occupancy', return_value=capacity) as occupancy:
            women_debut.advance(self.g, s, {})
            self.assertEqual(occupancy.call_count, len(s.cities))
        self.assertIn('508', s.extension[women_debut.FIELD])
        self.assertNotIn('508', s.extension['free_locations'])
        self.assertIsNone(s.officers[508].faction_id)
        other = next(c for c in s.cities.values() if c.owner == 'wei' and c.id != home
                     and self.g._city_occupancy(s, c) < capacity)
        with patch.object(self.g, '_city_occupancy', side_effect=lambda _, c: capacity - int(c is other)):
            women_debut.advance(self.g, s, {})
            women_debut.advance(self.g, s, {})
        self.assertEqual(other.roster.officer_ids.count(508), 1)
        self.assertEqual(s.officers[508].faction_id, 'wei')
        self.assertNotIn('508', s.extension[women_debut.FIELD])

    def test_women_legacy_roster_migration_and_no_premature_service(self):
        from remake import women_debut
        # Generate the prior opening including its original roster and equipment.
        with patch.object(self.catalog, 'women', {}):
            self.start('wei')
        s = self.state
        del s.extension[women_debut.FIELD]
        town = s.cities['liaoxi']
        troops = town.reserves + s.officers[508].troops
        self.g.load_save(self.g.export_save(compact=True),self.g.revision)
        self.assertEqual(self.state.cities['liaoxi'].reserves,troops)
        self.assertIsNone(self.state.officers[508].faction_id)
        self.assertNotIn(508,self.state.cities['liaoxi'].roster.officer_ids)
        self.reload()
        with patch.dict(self.state.extension['free_locations'],{'508':'liaoxi'}), self.assertRaises(ValueError):
            self.g.validate(self.state)

    def test_female_initiator_can_receive_a_male_without_buying_his_loyalty(self):
        self.g = campaign.Campaign(self.catalog)
        self.city = 'wujun'
        self.g.command('new',dict(seed=2026,faction='wu',households=True,officer_bonds=True),0)
        self.state.officers[525].loyalty = 18
        self.order('marry',first=564,second=525,offer=self.proposal(gold=2700))
        self.assertEqual(self.state.officers[525].faction_id,'wu')
        self.assertEqual(self.state.officers[525].loyalty,18)
        self.assertEqual(self.pool['couples'][0]['parents'],[525,564])
        self.reload()

    def capture(self, key, captor='wei', city='wei'):
        officer = self.state.officers[key]
        home = next(c for c in self.state.cities.values() if key in c.roster.officer_ids)
        home.reserves += officer.troops
        home.roster.officer_ids.remove(key)
        officer.troops = 0
        officer.faction_id = None
        self.assertTrue(diplomacy.capture(self.state, officer, city=city, captor=captor, origin=home.owner))
        domestic.synchronize(self.g,self.state)
        treasures.synchronize(self.g,self.state)

    def test_recruit_only_our_selected_captive_and_keep_after_divorce(self):
        self.start('wei')
        self.capture(564)
        self.capture(554)
        self.capture(571,'shu','jiangxia')
        self.reload()
        options = {p['key']:p for p in h.view(self.g,self.state)['candidates'] if p.get('recruit')}
        self.assertEqual(set(options),{554,564})
        self.assertEqual(options[564]['recruit'],'prisoner')
        self.reject(action='marry',first=520,second=564,offer=self.proposal('receive',gold=1200))
        self.reject(action='marry',first=520,second=564,offer=self.proposal('recruit',city='xihe'))
        self.reject(action='marry',first=520,second=564,offer=self.proposal('recruit'))
        before = self.state.cities['wei'].gold
        relation = diplomacy.relation(self.state,'wei','wu')
        self.order('marry',first=520,second=564,offer=self.proposal('recruit',gold=1000,equipment='520:armor:5'))
        self.assertEqual(self.state.cities['wei'].gold, before-1100)
        self.assertEqual(self.state.officers[564].faction_id,'wei')
        self.assertEqual(self.state.cities['wei'].roster.officer_ids.count(564),1)
        self.assertEqual(self.state.extension['equipment']['reserves']['san14-candidate-0565']['armor'],[5])
        self.assertEqual(set(self.state.extension['diplomacy']['prisoners']),{'554','571'})
        self.assertEqual(diplomacy.relation(self.state,'wei','wu'),relation)
        self.assertFalse(diplomacy.allied(self.state,'wei','wu'))
        self.reload()
        self.order('family_change',op='separate',pair=0)
        self.assertEqual(self.state.officers[564].faction_id,'wei')
        self.reload()

    def test_displaced_recruit_only_after_collapse_and_while_free(self):
        self.start('wei')
        self.capture(564,'shu','jiangxia')
        # The captive becomes free when the former court loses its last city.
        diplomacy._accept_surrender(self.g,self.state,'wei','wu',diplomacy._holdings(self.state,'wu'))
        diplomacy.synchronize(self.g,self.state)
        self.assertEqual(self.state.extension['diplomacy']['displaced']['564'],'wu')
        self.assertEqual(self.state.extension['free_locations']['564'],'jiangxia')
        self.assertEqual([p['key'] for p in h._candidates(self.g,self.state) if p.get('recruit')],[564])
        self.order('marry',first=520,second=564,offer=self.proposal('recruit',gold=1200))
        self.assertNotIn('564',self.state.extension['free_locations'])
        self.assertNotIn('564',self.state.extension['diplomacy'].get('displaced',{}))
        self.assertEqual(self.state.officers[564].faction_id,'wei')
        self.reload()

    def test_import_existing_union_once_and_read_only_projection(self):
        self.start(enabled=False)
        self.order('marry', first=439, second=248)
        self.reload()
        self.assertIsNone(rel.graph(self.state))
        before = deepcopy(self.pool)
        books = command_books.remaining(self.state, 'shu')
        rng = self.state.rng.draws
        self.order('bond_enable')
        self.assertEqual(before, {k: v for k, v in self.pool.items() if k != 'social'})
        self.assertEqual(books, command_books.remaining(self.state, 'shu'))
        self.assertEqual(self.state.rng.draws, rng)
        self.reject(action='bond_enable')
        saved = self.g.export_save()
        with patch.object(self.g, '_march_ids', wraps=self.g._march_ids) as scan:
            one = h.view(self.g, self.state)
            self.assertEqual(scan.call_count, 1)
        self.assertEqual(one, h.view(self.g, self.state))
        self.assertEqual(one['families'][0]['affinity'], self.score(439, 248))
        self.assertEqual(saved, self.g.export_save())
        self.reload()

    def test_relationship_orders_costs_and_invalid_arguments(self):
        self.start()
        old = self.state.cities[self.city].gold
        self.reject(first=True, second=98, op='visit')
        self.reject(first=439, second=439, op='visit')
        self.reject(first=439, second=520, op='visit')
        self.reject(first=439, second=98, op='sworn')
        self.reject(first=439, second=98, op='mentor')
        self.order(first=999, second=98, op='adopt')
        self.assertEqual(self.edge(999, 98)['kind'], 'adopt')
        self.assertEqual(self.score(999, 98), 60)
        self.assertEqual(old - self.state.cities[self.city].gold, 30)
        self.reject(first=999, second=98, op='gift')
        self.reload()
        self.advance()
        self.assertEqual(self.score(999, 98), 61)

    def test_adoption_snapshot_and_unchanged_bloodlines(self):
        self.start()
        original = h._line(self.state, 119)
        _, locations, _ = h._household_index(self.state)
        with patch.object(rel, 'adoption_rules', wraps=rel.adoption_rules) as snapshot:
            before = rel.view(self.g, self.state, locations, set())
            self.assertEqual(snapshot.call_count, 1)
        self.assertIn(119, before['people'][951]['adoptable'])
        self.assertNotIn(958, before['people'][999]['adoptable'])  # Liu Feng
        self.order(first=951, second=119, op='adopt')
        self.reject(first=999, second=119, op='adopt')
        self.assertEqual(h._line(self.state, 119, recorded=True), original)
        self.assertEqual(set(h._line(self.state, 119)['parents']),
                         {*original['parents'], self.state.officers[951].person_id})
        self.assertIn(119, succession.ruler_relatives(self.state, 951, {119}))
        choices = {r['key']:r for r in h._candidates(self.g, self.state)}
        self.assertTrue(choices[119]['dynasty'])
        self.assertFalse(h._compatible(choices[119], choices[951]))
        self.reject(action='marry', first=951, second=119)
        self.reload()
        self.advance()
        self.assertFalse(rel.adoption_rules(self.state)(999,119))

    def test_adoptive_siblings_age_and_same_turn_rechecks(self):
        self.start()
        self.order(first=999, second=119, op='adopt')
        # Re-read after the action with no time advance; the previous parent
        # cannot be replaced even if the target could act again.
        self.state.extension['officer_actions'].clear()
        self.reject(first=951, second=119, op='adopt')
        self.order(first=999, second=98, op='adopt')
        self.reject(action='marry', first=98, second=119)
        self.reload()
        rel._edge(rel.graph(self.state), 951, 98, 'adopt')
        with self.assertRaises(ValueError):
            rel.validate(self.state)

    def test_younger_and_same_age_adopter_without_cycles(self):
        self.start()
        self.order(first=439, second=98, op='adopt')  # 27 → 30
        self.state.extension['officer_actions'].clear()
        self.order(first=98, second=744, op='adopt')  # 30 → 30
        self.reload()
        self.state.extension['officer_actions'].clear()
        self.reject(first=744, second=439, op='adopt')
        rel._edge(rel.graph(self.state), 744, 439, 'adopt')
        with self.assertRaises(ValueError):
            rel.validate(self.state)

    def test_mentor_save_stays_a_mentor(self):
        self.start()
        edge = rel._edge(rel.graph(self.state), 439, 98, 'mentor', 60)
        edge.update(why='mentor', delta=10)
        self.reload()
        self.assertEqual(self.edge(439, 98)['kind'], 'mentor')
        self.assertFalse(rel.adoptive_parents(self.state))

    def test_gifts_spend_real_treasure_and_sworn_is_not_blood(self):
        self.start()
        gifts = treasures.count(self.state, self.city)
        self.order(first=439, second=98, op='gift')
        self.assertEqual(self.score(439, 98), 60)
        self.assertEqual(treasures.count(self.state, self.city), gifts - 1)
        self.assertEqual(self.edge(951, 146)['kind'], 'sworn')
        self.assertNotIn(146, succession.family_priorities(self.state, 951, [146]))
        rel.change(self.state, 595, 999, 15, 'visit')
        self.order(first=595, second=999, op='sworn')
        self.assertEqual(self.edge(595, 999)['kind'], 'sworn')
        self.assertEqual(self.score(595, 999), 80)
        self.reload()

    def test_month_guard_same_city_separation_reunion_and_no_draws(self):
        self.start()
        self.order(first=439, second=98, op='visit')
        self.assertEqual(self.score(439, 98), 55)
        self.assertEqual(self.score(951, 655), 90)
        draws = self.state.rng.draws
        with (
            patch.object(rel, '_colleagues', wraps=rel._colleagues) as add,
            patch.object(rel, '_homes', wraps=rel._homes) as scan,
        ):
            self.advance(2)
            self.assertEqual((scan.call_count, add.call_count), (2, 2))
        self.assertEqual(self.score(439, 98), 57)
        with patch.object(self.g, '_march_ids', return_value={98, 655}):
            self.advance(5)
            self.assertEqual(self.score(439, 98), 57)
            self.advance()
            self.assertEqual(self.score(439, 98), 56)
            self.assertEqual(self.score(951, 655), 89)
        self.advance()
        self.assertEqual(self.edge(439, 98)['away'], 0)
        self.assertEqual(self.score(439, 98), 57)
        self.assertEqual(self.state.rng.draws, draws)

    @patch.object(h, "_miscarried", lambda *args: False)  # Isolate successful deliveries.
    def test_parent_and_half_siblings_survive_remarriage_and_change(self):
        self.start('wei')
        self.order('marry', first=520, second=317)
        self.order('marry', first=520, second=321, secondary=True)
        for row in self.pool['couples']:
            row['due'] = self.pool['month'] + 8
        self.order('family_change', op='separate', pair=0)
        self.order('family_change', op='promote', pair=1)
        self.reload()
        self.advance(9)
        self.deliver_midmonth()
        a, b = (next(k for k, e in self.pool['children'].items() if e['pair'] == i) for i in (0, 1))
        self.assertEqual(self.edge(a, b)['kind'], 'sibling')
        self.assertEqual(self.edge(a, 520)['kind'], 'parent')
        self.assertEqual(self.edge(a, 317)['a'], 317)
        self.assertEqual(self.score(a, b), 75)
        self.assertEqual(self.score(520, a), 80)
        self.advance()
        self.assertEqual(self.score(a, b), 76)
        self.assertEqual(self.score(520, a), 81)
        self.assertEqual(self.pool['children'][a]['pair'], 0)

    @patch.object(h, "_miscarried", lambda *args: False)  # Isolate successful deliveries.
    def test_ruling_wife_and_concubine_receive_per_child_credit_once(self):
        self.start('wei')
        self.order('marry', first=520, second=317)
        self.order('marry', first=520, second=321, secondary=True)
        for union in self.pool['couples']:
            union['due'] = self.pool['month'] + 8
        self.advance(9)
        for mother in (317, 321):
            self.state.officers[mother].loyalty = 60
            self.edge(520, mother)['value'] = 50
        # Both deliveries occur after the monthly loyalty adjustment and
        # settle on the same pass. Replaying it must not repeat either credit.
        with patch.object(h, 'birth_count', side_effect=lambda seed, a, b, m: 2 if b == 317 else 3), \
                patch.object(h, '_deliver', wraps=h._deliver) as deliveries:
            self.deliver_midmonth()
            self.assertEqual(deliveries.call_count, 2)
            self.assertEqual(len(self.pool['children']), 5)
            for mother, amount in ((317, 10), (321, 15)):
                self.assertEqual(self.edge(520, mother)['delta'], amount)
                self.assertEqual(self.edge(520, mother)['why'], 'birth')
                self.assertEqual(self.state.officers[mother].loyalty, 60 + amount)
            self.assertTrue(all('loyalty_due' not in row for row in self.pool['couples']))

    @patch.object(h, "_miscarried", lambda *args: False)  # Isolate successful deliveries.
    def test_nonruler_and_cap_on_birth(self):
        for owner, father, mother, expected in [('shu', 439, 248, 98), ('wei', 520, 317, 100)]:
            with self.subTest(owner=owner), patch.object(h, 'birth_count', return_value=1):
                self.start(owner)
                self.order('marry', first=father, second=mother)
                self.pool['couples'][0]['due'] = self.pool['month'] + 8
                self.advance(9)
                self.state.officers[mother].loyalty = 98
                self.edge(father, mother)['value'] = 98
                self.deliver_midmonth()
                self.assertEqual(len(self.pool['children']), 1)
                self.assertEqual(self.score(father, mother), 100)
                self.assertEqual(self.state.officers[mother].loyalty, expected)

    @patch.object(h, "_miscarried", lambda *args: False)  # Isolate successful deliveries.
    def test_consort_loyalty_waits_for_service_and_survives_save(self):
        from test_remake_civil_staff_campaign import CivilStaffCampaignTests, staff_catalog
        self.g = campaign.Campaign(staff_catalog())
        self.g.command('new', dict(faction='shu', households=True, officer_bonds=True, seed=88), 0)
        self.city = 'xiangyang'
        step = CivilStaffCampaignTests().step
        with patch.object(h, '_match_age', return_value=13), patch.object(h, '_conceive'):
            self.order('marry', first=951, second=None)
            mother, = self.pool['matches']
            self.pool['couples'][0]['due'] = self.pool['month'] + 8
            with patch.object(h, 'birth_count', return_value=1):
                for _ in range(28):
                    step(self.g)
                self.assertNotIn(mother, self.state.officers)
                self.assertEqual(self.pool['couples'][0]['loyalty_due'], 5)
                self.reload()
                for _ in range(44):
                    step(self.g)
                self.assertEqual(self.state.officers[mother].loyalty, 85)
                self.assertNotIn('loyalty_due', self.pool['couples'][0])
                self.reload()
                h.settle(self.g, self.state)
                self.assertEqual(self.state.officers[mother].loyalty, 85)

    def test_fertility_scales_existing_trial_and_has_no_age_ceiling(self):
        self.start()
        self.order('marry', first=439, second=248)
        row = self.pool['couples'][0]
        for value, rate in [(0, 150), (50, 200), (100, 250)]:
            self.edge(439, 248)['value'] = value
            self.assertEqual(rel.fertility(self.state, row, 200), rate)
            row.pop('due', None)
            with (
                patch.object(h, 'conception_rate', return_value=200),
                patch.object(staff, '_seed', return_value=205),
            ):
                h._conceive(self.g, self.state, row, self.pool['month'])
            self.assertEqual('due' in row, value == 100)
        row.pop('due', None)
        with patch.object(h, '_age_at', return_value=46), patch.object(staff, '_seed', return_value=0):
            h._conceive(self.g, self.state, row, self.pool['month'])
        self.assertEqual(row['due'], [self.pool['month'] + 9, 1])

    def test_same_turn_reconciliation_uses_current_affinity(self):
        self.start('wei')
        self.order('marry', first=520, second=815)
        self.order('family_change', op='repudiate', pair=0)
        rel.change(self.state, 520, 815, 49-self.score(520, 815), 'visit')
        before = self.g.export_save(compact=True)
        with self.assertRaises(GameError):
            self.order('marry', first=520, second=815)
        self.assertEqual(before, self.g.export_save(compact=True))
        rel.change(self.state, 520, 815, 1, 'visit')
        self.order('marry', first=520, second=815)
        self.reload()
        old, new = self.pool['couples']
        self.assertEqual(old['ended']['month'], new['start'])
        self.assertEqual(old['parents'], new['parents'])

    def test_spousal_deltas_keep_legacy_blood_and_clamp(self):
        self.start('wei')
        self.order('marry', first=520, second=815)
        original = self.score(520, 815)
        self.order('marry', first=520, second=321, secondary=True)
        self.assertEqual(self.score(520, 815), original - 5)
        side = self.score(520, 321)
        self.order('family_change', op='repudiate', pair=0)
        self.assertEqual(self.score(520, 815), original - 35)
        self.order('family_change', op='promote', pair=1)
        self.assertEqual(self.score(520, 321), side + 15)
        rel.change(self.state, 520, 815, -100, 'enemy')
        self.assertEqual(self.score(520, 815), 0)
        rel.change(self.state, 520, 321, 100, 'gift')
        self.assertEqual(self.score(520, 321), 100)
        self.reload()

    def test_quarterly_effects_are_bounded_per_person_and_realm(self):
        self.start()
        s = self.state
        for a, b in ((951, 98), (439, 98), (595, 98)):
            rel.change(s, a, b, 45, 'gift')
        s.officers[98].loyalty = 65
        s.officers[999].loyalty = 70
        rel.change(s, 951, 999, -35, 'enemy')
        for a, b in ((439, 520), (999, 815)):
            rel._edge(rel.graph(s), a, b, 'sworn', 90)
        before = diplomacy.relation(s, 'shu', 'wei')
        self.advance(2)
        self.assertEqual(s.officers[98].loyalty, 65)
        self.advance()
        self.assertEqual((s.officers[98].loyalty, s.officers[999].loyalty), (66, 69))
        self.assertEqual(diplomacy.relation(s, 'shu', 'wei'), before + 1)
        for a, b in ((439, 520), (999, 815)):
            rel.change(s, a, b, -80, 'betray')
        self.advance(3)
        self.assertEqual(diplomacy.relation(s, 'shu', 'wei'), before)

    def test_recruitment_and_enemy_conversion_cannot_bypass_immunity(self):
        self.start()
        s = self.state
        a = s.officers[98]
        target = s.officers[321]
        target.loyalty = 60

        def odds():
            return (
                domestic.personnel_chance(a, target, 'recruit_officer', state=s),
                domestic.personnel_chance(a, target, 'persuade_officer', state=s),
                tactics.conversion_chance(a, target, state=s),
            )

        base = odds()
        rel.change(s, 98, 321, 40, 'gift')
        self.assertEqual(odds(), tuple(n + 10 for n in base))
        rel.change(s, 520, 321, 40, 'gift')
        self.assertEqual(odds(), base)
        target.loyalty = 71
        self.assertEqual(tactics.conversion_chance(a, target, state=s), 0)
        rel.allegiance(s, 98, 321, 'wei')
        self.assertEqual(self.score(321, 520), 70)

    def test_tactical_position_uses_one_ally_and_one_update_per_battle(self):
        from test_remake_battle_grid import fixture, position

        self.start()
        s = self.state
        _, _, battle = fixture(3, 1)
        ids = [951, 146, 655, 520]
        x = battle['extended']
        x['support'] = {str(i): dict(stunned=0, health=80) for i in ids}
        for i, (unit, k) in enumerate(zip(battle['attackers'] + battle['defenders'], ids)):
            unit['id'] = k
            position(battle, k, i, 1)
        units = battle['attackers'] + battle['defenders']

        def command():
            return bc.panels(s, battle, units)

        initial = self.g.export_save()
        with patch.object(rel, 'support', wraps=rel.support) as supports:
            p = command()
            self.assertEqual(supports.call_count, 1)
        self.assertEqual(p[951].synergy, 8)
        self.assertEqual(self.g.export_save(), initial)
        baseline = bc.losses(500, (bc.Panel(p[951].leadership), p[520]))
        self.assertGreater(bc.losses(500, (p[951], p[520])), baseline)
        x['support']['146']['stunned'] = 1
        position(battle, 655, 5, 1)
        self.assertEqual(command()[951].synergy, 0)
        position(battle, 655, 1, 2)
        self.assertEqual(command()[951].ally, 655)
        for _ in range(2):
            rel.contact(s, battle, 951, 520, 655)
        self.assertEqual(self.score(951, 655), 92)
        self.assertEqual(self.score(951, 520), 47)
        self.reload()

    def test_invalid_scores_unknown_ids_and_duplicate_month_rejected(self):
        self.start()
        edge = self.edge(146, 655)
        for update in (
            dict(value=101),
            dict(value=-1),
            dict(a=True),
            dict(b='absent'),
            dict(kind='fake'),
            dict(away=7),
        ):
            with patch.dict(edge, update), self.assertRaises(ValueError):
                rel.validate(self.state)
        with (
            patch.dict(rel.graph(self.state), dict(month=self.pool['month'] + 1)),
            self.assertRaises(ValueError),
        ):
            rel.validate(self.state)

    def test_family_rate_and_away_notices_are_read_only_and_monthly(self):
        self.start()
        self.order('marry', first=439, second=248)
        row = self.pool['couples'][0]
        row.pop('due', None)
        entry = h.view(self.g, self.state)['families'][0]
        self.assertEqual(entry['current_rate'], h._current_rate(self.g, self.state, row, self.pool['month']))
        with patch.object(self.g, '_note') as note, patch.object(h, '_conceive'):
            with patch.object(self.g, '_march_ids', return_value={439}):
                self.advance(7)
            self.assertEqual(self.edge(439, 248)['away'], 6)
            self.advance()
            self.assertEqual(self.edge(439, 248)['away'], 0)
            self.assertEqual(sum('夫妻團聚' in str(c) for c in note.call_args_list), 1)

    def test_real_attack_costs_one_roll_and_retains_cooperation(self):
        from test_remake_battle_grid import fixture, position

        self.start()
        s = self.state
        _, _, battle = fixture(2, 1)
        s.battle = battle
        x = battle['extended']
        ids = [951, 146, 520]
        x['support'] = {str(i): dict(stunned=0, health=80) for i in ids}
        for index, (unit, k) in enumerate(zip(battle['attackers'] + battle['defenders'], ids)):
            unit['id'] = k
            position(battle, k, index, 1)
        draws = s.rng.draws
        self.assertGreater(self.g._damage(s, battle['attackers'][0], battle['defenders'][0]), 0)
        self.assertEqual(draws + 1, s.rng.draws)
        self.assertEqual(self.score(951, 146), 92)
        self.assertEqual(self.score(951, 520), 47)


class MarriageGains(TestCase):
    def test_remarriage_does_not_erode_strong_bonds(self):
        from types import SimpleNamespace
        for kind in ('internal','treaty','seek','history'):
            row=dict(parents=[520,815],kind=kind)
            for initial in (20,50,80,98,100):
                social=dict(month=2505,edges={})
                state=SimpleNamespace(year=208,month=10,extension={'households':{'social':social}})
                edge=rel._edge(social,520,815,value=initial)
                rel.wedding(None,state,row)
                self.assertEqual(rel.score(state,815,520),min(100,initial+10))
                self.assertEqual(edge['delta'],min(10,100-initial))
                self.assertEqual(edge['why'],'wedding')
