"""Mine rights, stock conservation, monthly guards, crafting and two-sided freight."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'source'))
from remake import command_books, industry as ind, industry_ai, merchandise, mining, strategy, workforce, shipyards
from remake.errors import GameError
from remake.session import CampaignSession


def launch(opening='184-02', faction='han', stage=8, world=True):
    ss = CampaignSession([ROOT/f'game/data/campaigns/{opening}.json'], record_journal=False)
    rules = json.loads((ROOT/'docs/verification/map-567/rules.json').read_text())
    ss.command('new', dict(rules, full_world=world, faction=faction, agriculture=5,
                           cattle_freight=True, industry=stage, seed=18402), 0)
    return ss


class Mines(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session = launch()
        cls.original = cls.session.export_save(compact=True)

    def setUp(self):
        self.ss = self.session
        self.ss.load_save(self.original, self.ss.revision)
        self.refresh()

    def refresh(self):
        self.g = self.ss.game
        self.s = self.g.state
        self.c = self.s.cities['henan']
        self.p = ind.pool(self.s)
        self.town = self.p['towns']['henan']
        self.mine = self.p.get('mining', {}).get('tie')

    def order(self, op, **data):
        self.ss.command('strategy', dict(city=self.c.id, action='industry', op=op, **data), self.ss.revision)
        self.refresh()

    def labor(self, city='henan'):
        return workforce.allocate(self.s, self.p, city, workforce.index(self.s, self.p))

    def progress(self, shifts):
        for _ in range(shifts):
            mining.progress(self.s, self.p, {'henan': self.labor()})

    def test_new_workings_complete_manifest_and_damage(self):
        self.mine.update(level=1, running=True, extracted=13)
        original = deepcopy(self.p)
        for k in mining.HAN_BELTS:
            del self.p['mining'][k]
        mining.migrate_sites(self.s)
        self.assertEqual(self.p, original)
        self.p['mining']['shishi'].update(level=2, extracted=5)
        del self.p['mining']['gannan']
        mining.migrate_sites(self.s)
        self.assertNotIn('gannan', self.p['mining'])
        self.assertEqual(self.p['mining']['shishi']['extracted'], 5)
        with self.assertRaises(ValueError):
            strategy.validate(self.g, self.s)

    def test_shared_reserve_conquest_and_full_associated_bin(self):
        k = 'guiyang'
        row = self.p['mining'][k]
        city = self.s.cities[row['city']]
        city.owner, city.gold, city.grain = 'han', 1000, 2000
        council = self.s.extension[strategy.KEY]
        ind.synchronize(self.s, council)
        town = self.p['towns'][city.id]
        row.update(level=2, running=True, extracted=94)
        ind.change(town, 'lead_ore', 12)
        self.assertEqual(self.labor(city.id)['jobs']['miners'], 240)
        with patch.object(ind, 'incoming', wraps=ind.incoming) as scan:
            plan = ind.view(self.g, self.s, council, {})['cities'][city.id]
            self.assertEqual(plan['lots'][k], {'silver_ore':1})
            self.assertEqual(scan.call_count, 1)
        mining.extract(self.s, self.p)
        self.assertEqual((row['extracted'], city.gold, city.grain), (95, 990, 1990))
        mining.extract(self.s, self.p)
        self.assertEqual((row['extracted'], city.gold, city.grain), (95, 990, 1990))
        city.owner = 'yellow_turban'
        ind.synchronize(self.s, council)
        self.assertFalse(row['running'])
        ind.change(town, 'lead_ore', -1)
        mining.operate(self.s, self.p, city, k, 'resume_site')
        mining.extract(self.s, self.p)
        self.assertEqual((row['extracted'], city.gold, city.grain), (96, 980, 1980))
        self.assertEqual((ind.stock(town, 'silver_ore'), ind.stock(town, 'lead_ore')), (1, 12))
        self.assertFalse(row['running'])
        self.assertEqual(self.labor(city.id)['jobs'].get('miners', 0), 0)

    def test_associated_plan_exact_lots_one_shift(self):
        for key, secondary in mining.ASSOCIATED.items():
            site = self.p['mining'][key]
            c = self.s.cities[site['city']]
            c.owner, c.gold, c.grain = 'han', 2000, 5000
            self.p['towns'][c.id]['owner'] = c.owner
            site.update(level=2, extracted=1, running=True)
        with patch.object(ind, 'incoming', wraps=ind.incoming) as scan:
            plan = ind.view(self.g,self.s,self.s.extension[strategy.KEY],{})['cities']
            self.assertEqual(scan.call_count,1)
        for key, secondary in mining.ASSOCIATED.items():
            site = self.p['mining'][key]
            self.assertEqual(plan[site['city']]['lots'][key], {mining.SITES[key][2]:1,secondary:1})
        self.s.day=21
        with patch.object(mining, 'production', wraps=mining.production) as calls:
            for _ in range(2):
                strategy.settle(self.g, self.s)
            self.assertEqual(calls.call_count,1)
        for key in mining.ASSOCIATED:
            self.assertEqual(self.p['mining'][key]['extracted'], 3, key)

    def test_energy_workings_salt_policy_and_manual_placer_costs(self):
        def run(key, owner, year, month, cost):
            self.s.year, self.s.month = year, month
            r = self.p['mining'][key]
            c = self.s.cities[r['city']]
            c.owner,c.gold,c.grain = owner, 1500, 2000
            r.update(level=1, running=True)
            v = next(m for m in mining.view(self.s) if m['id']==key)
            self.assertEqual(v['cost'], cost)
            self.assertEqual(v['official'],key=='nantou' and year>=265 and owner=='wu')
            mining.extract(self.s,self.p)
            self.assertEqual((c.gold,c.grain),(1500-cost,1990))
            r['running']=False
        run('huojing','shu',225,4,6)
        self.assertNotIn('fire_well',ind.goods(self.p))
        self.assertEqual(ind.stock(self.p['towns']['shujun'],'well_salt'),1)
        run('nantou','wu',264,12,7)
        run('nantou','wu',265,1,5)
        run('nantou','wei',265,1,7)
        run('hanjia','shu',225,4,38)
        run('hanjia','shu',225,5,44)
        run('hanjia','shu',225,8,44)
        run('hanjia','shu',225,9,38)
        run('zhuti','shu',225,8,28)
        for k in ('hanjia','zhuti','knongay'):
            self.assertFalse(mining.pays_back(k,mining.project(k,0)['gold']))
        self.assertTrue(mining.pays_back('wuan',mining.project('wuan',0)['gold']))
        costs=mining.reference_costs(('hanjia',),True,False)
        self.assertEqual(merchandise.estimate('bullion',8,costs),54)

    def test_coal_firing_explicit_inputs_and_single_completion(self):
        self.order('upgrade')
        self.order('appoint', actor=self.c.roster.officer_ids[0])
        ind.change(self.town,'iron_ore',2)
        before=self.ss.export_save(compact=True)
        for fields in (dict(good='iron',fuel='coal'),dict(good='copper',fuel='coal'),
                       dict(good='iron',fuel='fire_well')):
            with self.assertRaises(GameError):
                self.order('craft',**fields)
            self.assertEqual(before,self.ss.export_save(compact=True))
        ind.change(self.town,'coal',1)
        gold=self.c.gold
        self.order('craft', good='iron', fuel='coal')
        self.assertEqual(self.c.gold,gold-1)
        self.assertEqual(self.town['works'],[dict(good='iron',left=10,inputs=dict(iron_ore=1,coal=1))])
        self.assertEqual(self.labor()['jobs']['smelters'],100)
        self.assertEqual(ind.stock(self.town,'coal'),0)
        self.assertEqual(ind.stock(self.town,'iron'),0)
        copy=deepcopy(self.s)
        ind.pool(copy)['towns']['henan']['works'][0]['inputs']['coal']=2
        with self.assertRaises(ValueError):
            strategy.validate(self.g,copy)
        self.ss.load_save(self.ss.export_save(compact=True),self.ss.revision)
        self.refresh()
        for _ in range(2):
            strategy.settle(self.g,self.s)
        self.assertEqual(self.town['consumed'],dict(iron_ore=1,coal=1))
        self.assertEqual(ind.stock(self.town,'iron'),1)
        self.assertEqual(self.labor()['jobs'].get('smelters', 0), 0)

    def test_wuan_coal_to_wei_warehouse(self):
        self.ss=launch('208-10','wei')
        self.refresh()
        self.assertEqual(merchandise.profile('coal'),'heavy')
        self.p['mining']['wuan'].update(level=1,running=True)
        mining.extract(self.s,self.p)
        self.p['mining']['wuan']['running']=False
        def bids():
            return [b for b in merchandise.inquiry(self.g,self.s,'wei','coal',1) if b['source']=='zhao']
        bid=bids()[0]
        self.assertGreater(bid['days'],0)
        self.assertGreater(bid['fee'],0)
        merchandise.dispatch(self.s,self.p,bid,escort=True)
        self.assertFalse(bids())
        self.assertEqual(self.labor('zhao')['jobs']['carriers'],15)
        self.assertEqual(ind.stock(self.p['towns']['wei'],'coal'),0)
        self.ss.load_save(self.ss.export_save(compact=True),self.ss.revision)
        self.refresh()
        for _ in range(18):
            strategy.settle(self.g,self.s)
            strategy.settle(self.g,self.s)
            self.s.turn+=1
            if not self.p['orders']:
                break
        self.assertFalse(self.p['orders'])
        self.assertEqual(ind.stock(self.p['towns']['wei'],'coal'),1)
        self.assertEqual(ind.stock(self.p['towns']['zhao'],'coal'),0)
        self.assertEqual(self.labor('zhao')['jobs']['carriers'],0)

    def test_controls_save_and_bad_orders(self):
        self.assertFalse(self.town['stock'].get('iron'))
        start = self.c.gold
        books = command_books.remaining(self.s, self.s.player)
        self.order('develop_site', site='tie')
        self.order('pause_site', site='tie')
        self.assertEqual(self.labor()['jobs'].get('builders', 0), 0)
        self.order('resume_site', site='tie')
        self.assertEqual(self.mine['left'], 12)
        with self.assertRaises(GameError):
            self.order('develop_site', site='tie')
        self.progress(12)
        self.order('develop_site', site='tie')
        self.assertEqual((self.mine['level'], self.mine['left']), (1, 6))
        mining.extract(self.s, self.p)
        self.assertFalse(self.mine['extracted'])
        self.progress(6)
        self.assertEqual((self.mine['level'], self.c.gold), (2, start-720))
        self.assertEqual(command_books.remaining(self.s, self.s.player), books-2)
        saved = self.ss.export_save(compact=True)
        for op, arg in [('develop_site', dict(site='tie')), ('pause_site', dict(site='zhaoyuan')),
                        ('develop_site', dict(site='khewra')), ('gather', dict(good='iron')),
                        ('resume_site', dict(site='tie')), ('develop_site', dict(site=[]))]:
            with self.assertRaises(GameError):
                self.order(op, **arg)
            self.assertEqual(self.ss.export_save(compact=True), saved)
        self.ss.load_save(saved, self.ss.revision)
        self.assertEqual(self.ss.export_save(compact=True), saved)

    def test_save_rejects_spoofing(self):
        for changes in [dict(city='donglai'), dict(level=True), dict(running=True),
                        dict(level=3), dict(level=1, extracted=-1), dict(level=2, extracted=289),
                        dict(level=1, extracted=288, running=True), dict(extra=True)]:
            copy = deepcopy(self.s)
            ind.pool(copy)['mining']['tie'].update(changes)
            with self.assertRaises(ValueError):
                strategy.validate(self.g, copy)
        del self.p['mining']['tie']
        with self.assertRaises(ValueError):
            strategy.validate(self.g, self.s)

    def test_calendar_player_observer_and_depletion(self):
        self.order('develop_site', site='tie')
        self.progress(12)
        for player in ('han', 'observer'):
            s = deepcopy(self.s)
            s.player = player
            p = ind.pool(s)
            m = p['mining']['tie']
            m.update(level=2, extracted=287)
            c = s.cities['henan']
            gold, grain = c.gold, c.grain
            with patch.object(mining, 'extract', wraps=mining.extract) as settle, \
                 patch.object(ind, 'incoming', wraps=ind.incoming) as scan:
                for s.day in (1, 11, 21):
                    strategy.settle(self.g, s)
                    strategy.settle(self.g, s)
                    ind.tick(self.g, s, s.extension[strategy.KEY], None)
                    self.assertEqual(settle.call_count, int(s.day == 21))
                    s.turn += 1
                self.assertEqual(scan.call_count, 1)
            self.assertFalse(m['running'])
            self.assertEqual((m['extracted'], c.gold, c.grain), (288, gold-4, grain-10))
            self.assertEqual(p['towns']['henan']['produced'], {'iron_ore': 1})
            with self.assertRaises(GameError):
                mining.operate(s, p, c, 'tie', 'resume_site')

    def test_forecast_and_reordered_save_compete_for_last_slot(self):
        self.mine.update(level=2, running=True)
        self.p['mining']['mianchi'].update(level=1, running=True)
        ind.change(self.town, 'iron_ore', 11)
        self.p['mining'] = dict(reversed(list(self.p['mining'].items())))
        with patch.object(ind, 'incoming', wraps=ind.incoming) as scan:
            council = self.s.extension[strategy.KEY]
            forecast = ind.view(self.g, self.s, council, {})['cities']['henan']['extraction']
            self.assertEqual(scan.call_count, 1)
        self.assertEqual(forecast, {'tie':1, 'mianchi':0, 'gongcoal':0, 'yiyang':0})
        mining.extract(self.s, self.p)
        self.assertEqual((self.mine['extracted'], self.p['mining']['mianchi']['extracted']), (1, 0))
        self.assertEqual(ind.stock(self.town, 'iron_ore'), 12)

    def test_full_incoming_floor_pause_and_conquest(self):
        self.mine.update(level=2, running=True)
        self.c.gold, self.c.grain = 500, 1000
        ind.change(self.town, 'iron_ore', 11)
        self.p['orders'] = [dict(cargo=[dict(good='iron_ore', amount=1, **{'from':'pei','to':'henan'})])]
        mining.extract(self.s, self.p)
        self.p['orders'].clear()
        self.c.gold = 103
        mining.extract(self.s, self.p)
        self.c.gold, self.c.grain = 500, 509
        mining.extract(self.s, self.p)
        self.assertEqual(self.mine['extracted'], 0)
        self.c.grain = 1000
        mining.extract(self.s, self.p)
        self.assertEqual((self.c.gold, self.c.grain, self.mine['extracted']), (496, 990, 1))
        self.c.owner = 'neutral'
        ind.synchronize(self.s, self.s.extension[strategy.KEY])
        self.assertFalse(self.mine['running'])
        ind.change(self.town, 'iron_ore', -12)
        self.c.owner = 'han'
        ind.synchronize(self.s, self.s.extension[strategy.KEY])
        mining.extract(self.s, self.p)
        self.assertEqual(self.mine['extracted'], 1)

    def test_all_products_at_real_hosts_and_salt(self):
        for m in self.p['mining'].values():
            c = self.s.cities[m['city']]
            c.owner, c.gold, c.grain = 'han', 500, 1000
            m.update(level=1, running=True)
        with patch.object(ind, 'incoming', wraps=ind.incoming) as scan:
            mining.extract(self.s, self.p)
            self.assertEqual(scan.call_count, 1)
        self.assertEqual(sum(sum(t['produced'].values()) for t in self.p['towns'].values()), 88)
        self.assertEqual({g for t in self.p['towns'].values() for g in t['produced']}, mining.COST.keys())
        for item in mining.view(self.s):
            self.assertEqual(item['remaining'], None if item['kind']=='sea_salt' else item['capacity']-1)
            self.assertIn(item['kind'], ind.goods(self.p))
        self.assertEqual(merchandise.profile('iron_ore'), 'heavy')

    def test_smelting_consumes_once_then_feeds_tools(self):
        self.order('develop_site', site='tie')
        self.progress(12)
        mining.extract(self.s, self.p)
        self.order('upgrade')
        self.order('appoint', actor=self.c.roster.officer_ids[0])
        self.order('craft', good='iron')
        self.assertEqual(ind.stock(self.town, 'iron_ore'), 0)
        self.assertEqual(ind.stock(self.town, 'iron'), 0)
        saved = self.ss.export_save(compact=True)
        self.ss.load_save(saved, self.ss.revision)
        self.refresh()
        supervisor = self.town['master']
        self.town['master'] = None
        def step():
            strategy.settle(self.g, self.s)
            self.s.turn += 1
        step()
        self.assertEqual(self.town['works'][0]['left'], 20)
        self.town['master'] = supervisor
        step()
        step()
        self.assertEqual(ind.stock(self.town, 'iron'), 1)
        ind.change(self.town, 'timber', 1)
        ind.crafting(self.g, self.s, self.p, self.c, self.town, 'craft', 'tools', set())
        step()
        step()
        self.assertEqual(self.town['consumed'], dict(iron_ore=1, iron=1, timber=1))
        self.assertEqual(ind.stock(self.town, 'tools'), 1)

    def test_real_trade_swap_delivery_and_fresh_stock(self):
        self.ss = launch('208-10', 'shu')
        self.refresh()
        src, dst = 'wuchang', 'jiangxia'
        self.assertEqual(self.p['mining']['tonglushan']['city'], src)
        self.p['mining']['tonglushan'].update(level=2, running=True)
        mining.extract(self.s, self.p)
        seller, buyer = self.p['towns'][src], self.p['towns'][dst]
        ind.change(buyer, 'sea_salt', 1)
        def bids():
            return merchandise.inquiry(self.g, self.s, dst, 'copper_ore', 2)
        pop = self.s.extension['city_development']['cities'][src]
        before = pop['population']
        pop['population'] = 2590  # 240 miners, 19 free. This shipment needs 20.
        self.assertFalse(any(b['source']==src for b in bids()))
        pop['population'] = before
        bid = next(b for b in bids() if b['source']==src and b['payment']=='sea_salt')
        merchandise.dispatch(self.s, self.p, bid, escort=True)
        self.assertFalse(any(b['source']==src for b in bids()))
        self.assertEqual(self.labor(src)['jobs']['carriers'], 20)
        self.assertEqual(self.labor(dst)['jobs']['carriers'], 15)
        self.assertEqual(ind.stock(buyer, 'copper_ore') + ind.stock(seller, 'sea_salt'), 0)
        saved = self.ss.export_save(compact=True)
        self.ss.load_save(saved, self.ss.revision)
        self.refresh()
        for _ in range(18):
            strategy.settle(self.g, self.s)
            self.s.turn += 1
            if not self.p['orders']:
                break
        self.assertFalse(self.p['orders'])
        for key in (src, dst):
            self.assertEqual(self.labor(key)['jobs']['carriers'], 0)
        self.assertEqual(ind.stock(self.p['towns'][dst], 'copper_ore'), 2)
        self.assertEqual(ind.stock(self.p['towns'][src], 'sea_salt'), 1)

    def test_southern_survey_only_upgrades_a_complete_old_manifest(self):
        self.assertEqual({k: self.p['mining'][k]['city'] for k in mining.SOUTH_SEAS},
                         dict(kwai='jinlin', bongmieu='linyi', romchek='funan',
                              knongay='funan', bangrin='dunxun'))
        self.mine.update(level=1, extracted=4, running=True)
        original = deepcopy(self.p)
        for k in mining.SOUTH_SEAS | mining.HAN_BELTS:
            del self.p['mining'][k]
        mining.migrate_sites(self.s)
        self.assertEqual(self.p, original)
        self.p['mining']['kwai'].update(level=1, extracted=3)
        del self.p['mining']['knongay']
        mining.migrate_sites(self.s)
        self.assertNotIn('knongay', self.p['mining'])
        self.assertEqual(self.p['mining']['kwai']['extracted'], 3)
        with self.assertRaises(ValueError):
            strategy.validate(self.g, self.s)

    def test_funan_marginal_tin_requires_manual_order(self):
        city = self.s.cities['funan']
        city.gold, city.grain = 2000, 10000
        self.p['mining']['romchek'].update(level=1)
        batch = workforce.index(self.s, self.p)
        self.assertFalse(industry_ai.commission_mine(self.s, self.p, city, batch, 600, 100))
        self.assertEqual(city.gold, 2000)
        mining.operate(self.s, self.p, city, 'knongay', 'develop_site')
        self.assertEqual((city.gold, self.labor(city.id)['jobs']['builders']), (1760, 300))
        self.assertEqual(self.p['mining']['knongay']['left'], 6)

    def test_jinlin_weighed_silver_is_delivered_not_cash(self):
        self.ss = launch('208-10', 'realm_funan')
        self.refresh()
        src, dst = 'jinlin', 'funan'
        ind.change(self.p['towns'][dst], 'silver', 1)
        def bids():
            return [b for b in merchandise.inquiry(self.g, self.s, dst, 'spice', 2)
                    if b['source']==src and b['payment']=='silver']
        self.assertEqual(merchandise.accepted(self.p, self.s.cities[src]).count('silver'), 1)
        bid = bids()[0]
        self.assertEqual((bid['cash'], bid['units'], bid['unit']), (18, 1, 29))
        self.assertEqual([(v['from'],v['to'],v['good']) for v in bid['cargo']],
                         [(src,dst,'spice'), (dst,src,'silver')])
        merchandise.dispatch(self.s, self.p, bid, escort=True)
        self.assertEqual(bids(), [])
        self.assertEqual(ind.stock(self.p['towns'][src], 'silver'), 0)
        saved = self.ss.export_save(compact=True)
        self.ss.load_save(saved, self.ss.revision)
        self.refresh()
        for _ in range(18):
            strategy.settle(self.g, self.s)
            strategy.settle(self.g, self.s)
            self.s.turn += 1
            if not self.p['orders']:
                break
        self.assertFalse(self.p['orders'])
        self.assertEqual(ind.stock(self.p['towns'][src], 'silver'), 1)
        self.assertEqual(ind.stock(self.p['towns'][dst], 'spice'), 5)

    def test_southern_ore_uses_real_water_legs_and_spice_return(self):
        self.ss = launch('208-10', 'shi_xie')
        self.refresh()
        self.p['mining']['bongmieu'].update(level=2, running=True)
        mining.extract(self.s, self.p)
        bids = merchandise.inquiry(self.g, self.s, 'jiaozhi', 'gold_ore', 2)
        cargo = next(b['cargo'][0] for b in bids if b['source']=='linyi')
        self.assertIn('sea', {leg['mode'] for leg in cargo['legs']})
        self.assertGreater(cargo['days'], 10)
        merchant = self.s.cities['jiaozhi']
        self.assertIn('spice', merchandise.accepted(self.p, merchant))
        self.assertNotIn('spice', merchandise.accepted(dict(self.p, stage=7), merchant))
        self.assertNotIn('spice', merchandise.accepted(self.p, self.s.cities['henan']))

    def test_opt_in_and_legacy_iron(self):
        self.ss = launch(stage=7, world=False)
        self.refresh()
        self.assertFalse(self.mine)
        self.assertNotIn('gold_ore', ind.goods(self.p))
        self.assertEqual(ind.stock(self.town, 'iron'), 3)
        self.assertFalse(ind.blueprint(self.g,self.s,self.p,self.c,self.town,'iron',set())['allowed'])
        self.order('enable', stage=8)
        self.assertEqual(ind.stock(self.town, 'iron'), 3)
        self.assertNotIn('khewra', self.p['mining'])
        self.assertEqual(len(self.p['mining']), 70)
        self.assertNotIn('iron', ind.materials(8,'henan'))
        self.assertNotIn('salt', ind.materials(8,'shujun'))

    def test_observer_takes_over_recently_captured_mine_city(self):
        from remake import occupation_budget
        ss = launch(faction='observer')
        s = ss.game.state
        occupation_budget.captured(s, s.cities['henan'])
        record = deepcopy(s.extension[occupation_budget.FIELD])
        before = deepcopy(ind.pool(s))
        for owner in ('han', 'observer'):
            ss.command('observer_control', dict(faction=owner), ss.revision)
            self.assertEqual(ss.game.state.extension[occupation_budget.FIELD], record)
            self.assertEqual(ind.pool(ss.game.state), before)
        self.s.extension[occupation_budget.FIELD] = record
        with self.assertRaises(ValueError):
            occupation_budget.validate(self.g, self.s)

    def test_project_clock_no_early_output_and_one_scan(self):
        self.order('develop_site', site='tie')
        paid = self.ss.export_save(compact=True)
        self.ss.load_save(paid, self.ss.revision)
        self.assertEqual(self.ss.export_save(compact=True), paid)
        self.refresh()
        grain = self.c.grain
        council = self.s.extension[strategy.KEY]
        for i in range(15):
            self.s.day = (1, 11, 21)[i % 3]
            with patch.object(workforce, 'index', wraps=workforce.index) as scan:
                for _ in range(2):
                    strategy.settle(self.g, self.s)
                    ind.tick(self.g, self.s, council, None)
                self.assertEqual(scan.call_count, 1)
            self.assertEqual(self.mine.get('left', 0), max(11-i, 0))
            self.assertEqual(self.mine['extracted'], int(i == 14))
            self.assertEqual(self.mine['level'], int(i >= 11))
            self.s.turn += 1
        self.assertEqual(grain-self.c.grain, 12*30+10)
        self.assertEqual(self.labor()['jobs']['miners'], 120)

    def test_loss_of_people_grain_and_owner_suspend_without_recharging(self):
        self.order('develop_site', site='tie')
        self.progress(1)
        city = self.s.extension['city_development']['cities']['henan']
        gold = self.c.gold
        city['population'] = 5900
        self.progress(1)
        r = self.labor()
        self.assertEqual((r['shortage'], r['jobs']['standby'], r['free']), (10, 590, 0))
        self.assertFalse(r['sites']['tie'])
        city['population'] = 6000
        self.c.grain = 529
        self.progress(1)
        self.assertEqual((self.mine['left'],self.c.grain), (11,529))
        self.c.owner = 'neutral'
        ind.synchronize(self.s, self.s.extension[strategy.KEY])
        self.c.owner = 'han'
        ind.synchronize(self.s, self.s.extension[strategy.KEY])
        self.c.grain = 530
        self.progress(1)
        self.assertEqual(self.mine['left'], 11)
        mining.operate(self.s,self.p,self.c,'tie','resume_site')
        self.progress(1)
        self.assertEqual((self.mine['left'], self.c.gold, self.c.grain), (10,gold,500))

    def test_same_shift_competition_and_census(self):
        city = self.s.extension['city_development']['cities']['henan']
        city['population'] = 6400
        self.order('develop_site', site='tie')
        self.assertEqual(self.labor()['free'], 40)
        saved = self.ss.export_save(compact=True)
        with self.assertRaises(GameError):
            self.order('develop_site', site='mianchi')
        self.assertEqual(saved, self.ss.export_save(compact=True))
        self.order('pause_site', site='tie')
        self.order('develop_site', site='mianchi')
        with self.assertRaises(GameError):
            self.order('resume_site', site='tie')
        self.assertEqual(self.labor()['jobs']['builders'], 600)
        with patch.object(workforce, 'index', wraps=workforce.index) as scan:
            view = ind.view(self.g,self.s,self.s.extension[strategy.KEY],{})
            self.assertEqual(scan.call_count, 1)
        self.assertEqual(view['cities']['henan']['labor'], self.labor())
        self.assertEqual(self.s.extension['city_development']['cities']['henan']['population'], 6400)

    def test_sailors_drovers_and_regional_haulage_release(self):
        council = self.s.extension[strategy.KEY]
        ind.change(self.town,'scout',1)
        actor = self.c.roster.officer_ids[0]
        start, reserves = self.labor()['free'], self.c.reserves
        shipyards.commission(self.s,council,self.p,self.c,'scout',actor,set())
        self.assertEqual(self.c.reserves, reserves-20)
        self.assertEqual(self.labor()['jobs']['sailors'], 20)
        self.s.extension['agriculture']['freight']['contracts'].append(dict(source='henan',amount=5))
        self.s.extension['logistics']['convoys'].append(dict(source='henan',regional={'id':1},
                initial_cargo=dict(grain=500,gold=50,reserves=1000)))
        self.s.extension['agriculture']['projects']['henan'] = dict(owner='han',kind='civil',level=1)
        row = self.labor()
        self.assertEqual(row['jobs']['porters'], 16)
        self.assertEqual(row['jobs']['drovers'], 14)
        self.assertEqual(row['jobs']['farmers'], 500)
        self.assertEqual(start-row['free'], 550)
        self.assertEqual(row['population'], sum(row['jobs'].values())+row['other']+row['free'])
        self.s.extension['agriculture']['projects']['henan']['kind'] = 'military'
        self.s.extension['logistics']['convoys'].clear()
        self.s.extension['agriculture']['freight']['contracts'].clear()
        shipyards.execute(self.g,self.s,council,self.p,self.c,
                          dict(action='industry',city='henan',op='ship',task='store',fleet=next(iter(council['fleets']))))
        self.assertEqual((self.labor()['free'],self.c.reserves), (start,reserves))

    def test_startup_and_naval_minima_do_not_spend_on_failure(self):
        for gold, grain in [(579, 530), (580, 529)]:
            self.c.gold, self.c.grain = gold, grain
            saved = self.ss.export_save(compact=True)
            with self.assertRaises(GameError):
                self.order('develop_site', site='tie')
            self.assertEqual(saved, self.ss.export_save(compact=True))
            self.refresh()
        self.c.gold, self.c.grain = 580, 530
        self.s.extension['city_development']['cities']['henan']['population'] = 6190
        self.order('develop_site', site='tie')
        self.assertEqual(self.labor()['free'], 19)
        ind.change(self.town, 'scout', 1)
        saved = self.ss.export_save(compact=True)
        with self.assertRaisesRegex(GameError, '人力'):
            shipyards.commission(self.s, self.s.extension[strategy.KEY], self.p, self.c,
                                 'scout', self.c.roster.officer_ids[0], set())
        self.assertEqual(saved, self.ss.export_save(compact=True))

    def test_delegated_selective_operation(self):
        self.town['auto'] = True
        self.s.day = 21
        with patch.object(mining, 'operate', wraps=mining.operate) as op:
            industry_ai.plan(self.g, self.s, self.s.extension[strategy.KEY])
            first = op.call_count
            industry_ai.plan(self.g, self.s, self.s.extension[strategy.KEY])
            self.assertEqual(op.call_count, first)
        self.assertTrue(self.mine['running'])
        self.assertFalse(self.p['mining']['mianchi']['running'])


if __name__ == '__main__':
    unittest.main()
