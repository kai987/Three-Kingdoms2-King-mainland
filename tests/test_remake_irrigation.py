"""Dated irrigation contracts, including shared resources and historic weather."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from remake import (city_development as dev, city_economy, command_books, events, facilities, farmland,
                    industry, irrigation as water, linked_weather, public_works as works, refugees,
                    regional_hazards, strategy, workforce)
from remake.errors import GameError
from remake.march_core import using_backend
from test_remake_public_works import ROOT, Catalog, Headless
import test_remake_historical_campaigns as campaigns


class Irrigation(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog(ROOT / 'game/data/campaigns/234-02.json')

    def setUp(self):
        self.enterContext(using_backend('python'))
        self.g = Headless(self.catalog)
        self.g.command('new', dict(seed=2026, faction='shu', farmland=True, disaster_rules_version=13), 0)
        self.s = self.g.state
        self.city = self.s.cities['shujun']
        self.row = self.s.extension['city_development']['cities']['shujun']

    def start(self, k):
        c = self.s.cities[works.PLANS[k].city]
        works.order(self.g, self.s, c, dict(action='public_work', city=c.id, project=k))

    def settle(self, turn):
        self.s.turn = turn
        strategy.settle(self.g, self.s)
        current = deepcopy(self.s.extension[strategy.KEY])
        strategy.settle(self.g, self.s)
        self.assertEqual(current, self.s.extension[strategy.KEY])

    def finish(self, k='dujiang'):
        self.start(k)
        for t in range(1, works.PLANS[k].months*3+1):
            self.settle(t)
        return works.records(self.s)[k]

    def test_shared_catchment_and_cache(self):
        s = self.s
        s.year = 243
        c = s.cities['jiujiang']
        c.gold, c.grain = 10000, 80000
        hefei = s.extension['city_development']['cities']['hefei']
        before = city_economy.production_basis(self.g,s,'hefei',hefei,1)
        self.finish('huainan')
        self.assertNotEqual(before, city_economy.production_basis(self.g,s,'hefei',hefei,1))
        for city, crop, area in [('jiujiang',12,15),('hefei',6,8),('runan',6,8),('shujun',0,0)]:
            self.assertEqual(works.crop_bonus(s,city),crop)
            self.assertEqual(water.bonus(s,city,'area'),area)
        self.assertFalse(works.protections(s,45))
        self.assertEqual(works.protections(s,46)['runan'],dict(flood=8,drought=15))
        s.cities['hefei'].owner = 'wu'
        self.assertEqual(works.crop_bonus(s,'hefei'),6)
        s.turn = 46
        self.start('shaopi')
        for t in range(46,67):
            self.settle(t)
        self.assertEqual(works.crop_bonus(s,'hefei'),10)
        self.assertEqual(works.protections(s,67)['jiujiang'],dict(flood=25,drought=50))

    def test_no_free_fields_dormancy_repair_and_orders(self):
        s, g, row, c = self.s, self.g, self.row, self.city
        base = farmland.district(g,c.id,s)
        row.update(land=farmland.limit(g,c.id), cropland=base.capacity, governance=100)
        def output():
            return farmland.potential(g,c.id,row,1,999999,state=s)
        before = output()
        job = self.finish('jiuli')
        self.assertEqual((row['cropland'],output()),(base.capacity,before))
        s.turn += 1
        q = dev.quote(g,s,c.id,944,'develop_land')
        self.assertTrue(q['eligible'],q)
        cash = c.gold
        receipt = dev.execute(g,s,dict(city=c.id,kind='develop_land',actor=944),'shu')
        events.validate(g, s)
        task = water.pending(s,c.id)
        self.assertEqual(receipt['area_queued'],task['area'])
        self.assertNotIn('area_gain',receipt)
        self.assertLess(c.gold,cash)
        self.assertEqual(output(),before)
        self.assertEqual(row['cropland'],base.capacity)
        self.assertEqual(task['left'],task['area']*water.LABOR)
        self.assertEqual(works.workers(s,c.id),task['left'])
        strategy.validate(g,s)
        self.assertEqual(farmland.reclamation(g,c.id,row,1,s),0)
        self.settle(s.turn)
        self.assertFalse(water.pending(s,c.id))
        self.assertEqual(row['cropland'],base.capacity+task['area'])
        cleared = output()
        self.assertGreater(cleared,before)
        c.gold = 0
        for i in range(1,5):
            self.settle(18+i*36)
            self.assertEqual(water.level(job),i)
            self.assertEqual(water.shield(s,c.id,'flood',s.turn),25-5*i)
        self.assertEqual(output(),before)
        self.assertEqual(farmland.details(g,s,c.id,row,1,999999)['dormant'],task['area'])
        dev.validate(g,s)
        s.turn += 1
        c.gold = 9000
        order = dict(city=c.id,action='repair_water',project='jiuli')
        offer = water.quote(s,c,'jiuli',job)[1]
        books = command_books.remaining(s,c.owner)
        strategy.execute(g,s,order)
        with self.assertRaises(GameError):
            strategy.execute(g,s,order)
        self.assertEqual(command_books.remaining(s,c.owner),books-1)
        self.assertEqual(c.gold,9000-offer['gold'])
        self.assertEqual(water.level(job),4)
        strategy.validate(g,s)
        self.settle(s.turn)
        self.assertEqual(c.gold,9000-offer['gold'])
        self.assertEqual(water.level(job),0)
        self.assertEqual(output(),cleared)
        strategy.validate(g,s)

    def test_anniversary_uses_one_batch_and_real_stocks(self):
        g,s,c = self.g,self.s,self.city
        g.command('new',dict(faction='shu',seed=2026,farmland=True,agriculture=5,cattle_freight=True),g.revision)
        self.s=s=g.state
        self.city=c=s.cities['shujun']
        industry.enable(g,s,8)
        job=self.finish()
        p=industry.pool(s)
        town=p['towns'][c.id]
        for good in ('timber','tools'):
            industry.change(town,good,3)
        s.turn=45
        offer=water.quote(s,c,'dujiang',job)[1]
        self.assertEqual(offer['used'],[1,1])
        self.assertEqual(offer['gold'],offer['fee'])
        self.assertEqual(works.workers(s,c.id),120)
        staff=workforce.view(s)[c.id]
        self.assertEqual(staff['jobs']['construction'],120)
        self.assertEqual(staff['other']+staff['free']+sum(staff['jobs'].values()),staff['population'])
        stock=industry.stock(town,'tools')
        before=c.gold
        with patch.object(workforce,'index',wraps=workforce.index) as scan:
            works.shifts(s,s.extension[strategy.KEY])
            scan.assert_called_once()
        self.settle(45)
        self.assertEqual((industry.stock(town,'tools'),c.gold),(stock-1,before-offer['gold']))
        self.assertEqual(len(job['care']),1)
        self.assertEqual(water.due(job),81)
        s.turn+=1
        strategy.validate(g,s)
        job['care'][0][3]+=1
        with self.assertRaises(ValueError):
            strategy.validate(g,s)

    def test_water_damage_displacement_compound_and_carry(self):
        s,c,g = self.s,self.city,self.g
        self.finish()
        s.turn=10
        self.row['land']=400
        c.grain=10000
        s.extension['facilities']['cities'][c.id].update(preparedness=0,damage=0)
        result=facilities.apply_water_loss(g,s,c,'flood',weather_roll=0)
        self.assertEqual(self.row['land'],400-(4*result['rate']*75//100))
        self.assertEqual(result['grain'],100*result['rate']*75//100)
        hit={'flood':3}
        self.assertEqual(refugees.weather_rate(hit,True,s,c.id),600)
        self.assertEqual(refugees.weather_rate({'drought':3},True,s,c.id),315)
        self.assertEqual(refugees.weather_rate({'hail':3},True,s,c.id),120)
        self.assertEqual(refugees.weather_rate({'hail':3,**hit},True,s,c.id),713)
        data=regional_hazards.empty()
        with patch.object(regional_hazards,'events',return_value={c.id:hit}):
            regional_hazards.step(g.catalog,s,data,(234,6,1),10,{c.id},{})
        self.assertEqual(data['crop'][c.id],33)
        self.assertEqual(linked_weather.carry(data['history'],7,s)[c.id],11)
        self.assertEqual(linked_weather.carry([dict(turn=9,hits={c.id:hit})],7,s)[c.id],15)

    def test_legacy_water_history_and_dated_capacity(self):
        s=self.s
        job=self.finish('shaopi')
        for field in ('irrigation_since','care','water_since'):
            job.pop(field)
        self.assertEqual(works.crop_bonus(s,'jiujiang'),0)
        self.settle(22)
        self.assertFalse(works.protections(s,22))
        self.assertEqual(water.shield(s,'hefei','drought',23),10)
        self.assertEqual(water.due(job),58)
        self.assertEqual(water.shield(s,'hefei','drought',21),0)

    def test_live_calendar_replays_after_annual_service(self):
        g=self.g
        g.command('strategy',dict(action='public_work',city='shujun',project='dujiang'),g.revision)
        for turn in range(1,46):
            for kind in ('end_turn', 'ai', 'arrivals'):
                if kind=='end_turn' or g.state.phase==kind:
                    g.command(kind,{'turn':g.state.turn} if kind=='ai' else {},g.revision)
            campaigns.HistoricalCampaignTests().finish_pending_battles(g)
            if turn in (9,44,45):
                save=g.export_save(compact=True)
                other=Headless(self.catalog)
                other.load_save(save,0)
                self.assertEqual(other.export_save(),g.export_save())
                g=other
        self.assertEqual(len(works.records(g.state)['dujiang']['care']),1)

    def test_labor_shortage_stops_service_and_prepaid_repair_waits(self):
        s, c, row = self.s, self.city, self.row
        job = self.finish()
        c.gold = 9000
        row['population'] = 1000
        self.settle(45)
        self.assertEqual((c.gold,water.level(job)),(9000,1))
        s.turn += 1
        order = dict(city=c.id, action='repair_water', project='dujiang')
        with self.assertRaises(GameError):
            strategy.execute(self.g,s,order)
        row['population'] = 200000
        strategy.execute(self.g,s,order)
        cash = c.gold
        row['population'] = 1000
        self.settle(46)
        self.assertEqual(water.level(job),1)
        self.assertIn('repair',job)
        strategy.validate(self.g,s)
        row['population'] = 200000
        self.settle(47)
        self.assertNotIn('repair',job)
        self.assertEqual((c.gold, water.level(job)),(cash,0))
        self.assertEqual(water.shield(s,c.id,'flood',47),19)
        self.assertEqual(water.shield(s,c.id,'flood',48),25)
        strategy.validate(self.g,s)

    def test_canal_dispatch_and_joint_construction(self):
        s = self.s
        s.year = 250
        c = s.cities['danyang']
        c.owner,c.gold,c.grain = 'shu',10000,80000
        row = s.extension['city_development']['cities'][c.id]
        row['population'] = 200000
        job = self.finish('chishan')
        route = 'danyang:wujun:pogang:river'
        s.year,s.turn = 305,63
        self.start('lianhu')
        with patch.object(works,'shift',wraps=works.shift) as shifts:
            build, service = works.shifts(s,s.extension[strategy.KEY])
            shifts.assert_called_once()
        self.assertEqual(build['lianhu'],2700)
        self.assertEqual(service[c.id]['chishan'],310)
        c.gold = 0
        self.settle(63)
        self.assertEqual(water.level(job),1)
        self.assertEqual(works.river_bonus(s,route,63),5)
        self.assertEqual(works.river_bonus(s,route,64),4)
        self.assertEqual(water.bonus(s,c.id,'crop'),5)
