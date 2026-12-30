"""March 2.0, deterministic road work and highland losses in the full world."""
from copy import deepcopy
from pathlib import Path
from unittest import TestCase

from remake import grain_units, logistics, plateau_march as high, transport_capacity, world_campaign
from remake import route_hazards, winter_weather
from remake.campaign import Campaign, digest
from remake.errors import GameError
from remake.session import CampaignSession
from remake.strategic_ai import StrategicAI

OPENING = Path(__file__).resolve().parents[1]/'game/data/campaigns/208-10.json'


def session():
    return CampaignSession([OPENING], record_journal=False)


def start(faction='realm_yutian', **settings):
    s = session()
    s.command('new', dict(faction=faction, full_world=True, seed=3127, **settings), 0)
    return s


def depart(s, a='yutian', b='zhangzhung'):
    state = s.game.state
    actor = max(state.cities[a].roster.officer_ids, key=lambda i:state.officers[i].troops)
    s.command('depart', dict(source=a, target=b, officers=[actor]), s.revision)
    return actor


def advance(s):
    s.command('end_turn', {}, s.revision)
    s.command('ai', dict(turn=s.game.state.turn), s.revision)
    if s.game.state.phase == 'arrivals':
        s.command('arrivals', {}, s.revision)


def march(state, actor):
    return next(m for m in state.extension['travel']['marches'] if actor in m['officers'])


class PlateauMarch(TestCase):
    def reload(self, s):
        data = s.export_save(compact=True)
        s.load_save(data, s.revision)
        self.assertEqual(data, s.export_save(compact=True))

    def test_five_profiles_bridges_and_read_only_preview(self):
        s = start()
        rows = s.game.catalog.data['travel_routes']
        self.assertEqual({r['id'] for r in rows if 'plateau' in r}, set(high.HEIGHTS))
        self.assertEqual([(r['plateau']['normal'],r['days'],r['bridge_days']) for r in rows if 'plateau' in r],
                         [(5,6,1),(12,14,1),(83,101,1),(48,108,1),(65,117,1)])
        original = s.export_save()
        for _ in range(2):
            preview = s.preview_march('yutian','zhangzhung',str(s.revision))['options'][0]
            profile = preview['plateau'][0]
            self.assertEqual((preview['days'],profile['peak'],profile['capacity']), (108,6121,45))
            self.assertEqual(profile['estimates']['yutian'], dict(loss_bps=866,sick=4))
            self.assertNotEqual(profile['estimates']['yutian'],profile['estimates']['zhangzhung'])
        self.assertEqual(original,s.export_save())

    def test_speed_setting_reprices_risk_without_changing_catalog(self):
        data = start().game.catalog.data
        road = next(r for r in data['travel_routes'] if r['id']=='yutian:zhangzhung:land')
        fixed = deepcopy(road)
        leg = route_hazards._python_evaluate_leg(dict(data,_test_speed=200),road,'yutian','zhangzhung',10)
        self.assertEqual(leg['days'],55)
        self.assertEqual(leg['plateau']['estimates']['yutian'],high.estimate(road['id'],'yutian',55))
        self.assertEqual(road,fixed)

    def test_weather_work_units_have_one_checkpoint(self):
        with winter_weather.experiment(5):
            s = start(logistics_rules_version=2)
            actor = depart(s)
            advance(s)
            self.reload(s)
            book = march(s.game.state,actor)['supply']
            self.assertIn('winter',book)
            self.assertEqual([(r['tick'],r['lost']) for r in book['altitude']],[(10,6)])

    def test_ledger_once_per_crossing_reload_and_forgery(self):
        s = start()
        actor = depart(s)
        for turn, troops, losses in [(2,1844,[6]),(3,1800,[6,44])]:
            advance(s)
            t = s.game.state
            self.assertEqual((t.turn,t.officers[actor].troops),(turn,troops))
            self.assertEqual(s.game._process_march_supply(t),0)
            entries = march(t,actor)['supply']['altitude']
            self.assertEqual([r['lost'] for r in entries],losses)
            self.assertEqual([r['tick'] for r in entries],list(range(10,turn*10,10)))
            self.reload(s)
        original = s.export_save()
        for bad in ('duplicate','missing','count','roster'):
            data = s.export_save()
            row = next(r for r in data['state']['extension']['travel']['marches'] if actor in r['officers'])
            entries = row['supply']['altitude']
            if bad == 'duplicate':
                entries.append(entries[-1])
            elif bad == 'missing':
                entries.pop()
            elif bad == 'count':
                entries[0]['lost'] += 1
            else:
                entries[0].update(before={},after={},lost=0)
            data.pop('checksum')
            data['checksum'] = digest(data)
            with self.assertRaises(GameError):
                s.load_save(data,s.revision)
            self.assertEqual(original,s.export_save())

    def test_observer_same_service_and_ai_forecast(self):
        s = start('observer')
        s.command('observer_control',dict(faction='realm_yutian'),s.revision)
        actor = depart(s)
        t = s.game.state
        quote = march(t,actor)['quote']
        ai = StrategicAI(s.game,t)
        self.assertEqual(ai.survivors(quote,[actor]),high.forecast(quote['routes'][0],1850))
        self.assertLess(ai.survivors(quote,[actor]),1850)
        s.command('observer_control',dict(faction='observer'),s.revision)
        s.command('observe_turn',{},s.revision)
        self.reload(s)
        self.assertEqual(s.game.state.officers[actor].troops,1844)

    def test_battle_arrival_short_interval_and_recovery(self):
        s = start(world_campaign.OWNERS['huangzhong'])
        actor = depart(s,'huangzhong','liangshao')
        advance(s)
        advance(s)
        self.reload(s)
        t = s.game.state
        self.assertEqual(t.phase,'battle')
        self.assertEqual(high.impairment(t,actor),1)
        # Hold the damage roll and nominal strength fixed for comparison.
        healthy = deepcopy(t)
        del healthy.extension['travel']['altitude']
        attacker = dict(id=actor,troops=10000,martial=95)
        target = dict(id=t.battle['defenders'][0]['id'],troops=10000,martial=60)
        self.assertLess(s.game._damage(t,attacker,target),s.game._damage(healthy,attacker,target))
        t.battle['round'] = 11
        self.assertEqual(high.impairment(t,actor),0)
        t.turn += 1
        high.recover(t)
        self.assertNotIn(str(actor),t.extension['travel'].get('altitude',{}))

    def test_convoy_with_friendly_destination(self):
        s = start(transport_capacity_rules_version=303,logistics_rules_version=2)
        a,b = 'yutian','zhangzhung'
        s.command('set_logistics',dict(city=a,policy=dict(reserve_officers=1)),s.revision)
        g = s.game
        t = g.state
        t.cities[b].owner = t.player  # Synthetic post-conquest supply corridor.
        with grain_units.using(t):
            actor = logistics._eligible(g,t,t.cities[a])[-1]
            logistics.dispatch(g,t,dict(source=a,target=b,officers=[actor],
                cargo=dict(gold=0,grain=500,reserves=0),route_mode='land'),t.player)
            row = t.extension['logistics']['convoys'][-1]
            leg = row['journeys'][-1]
            self.assertEqual(transport_capacity.physical(g,t,leg['quote'])['bottleneck']['percent'],45)
            g._complete_turn(t)
            self.assertEqual((t.officers[actor].troops,row['cargo']['grain']),(947,453))
            self.assertEqual([e['lost'] for e in leg['supply']['altitude']],[3])
            logistics.validate(g,t)

    def test_shortage_snow_and_round_once(self):
        self.assertEqual(high.exposure(100,[10,1,1,0],1),100)
        self.assertEqual(high.exposure(100,[10,1,50,0,180000,0],100),125)
        self.assertEqual(high.exposure(100,[10,0,50,4,180000,0],100),175)
        self.assertEqual(sum(high.survivors({'1':25,'2':25},100).values()),49)

    def test_existing_world_v5_march_is_not_retimed(self):
        s = session()
        old = world_campaign.expand(s.game.catalog,s._world_pack,legacy=5)
        self.assertEqual(old.sha256,'713d62245b6b91375d93f590ac2e1d99aa45ff460ed0fac30dcd3e3ce6e52a89')
        g = Campaign(old,record_journal=False)
        g.command('new',dict(faction='realm_yutian',seed=3127),0)
        g.command('depart',dict(source='yutian',target='zhangzhung',officers=[
            max(g.state.cities['yutian'].roster.officer_ids,key=lambda i:g.state.officers[i].troops)]),g.revision)
        s.load_save(g.export_save(compact=True),s.revision)
        advance(s)
        self.reload(s)
        row = next(m for m in s.game.state.extension['travel']['marches'] if m['source']=='yutian')
        self.assertEqual(row['quote']['days'],64)
        self.assertNotIn('altitude',row['supply'])
