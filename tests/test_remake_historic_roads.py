"""Dated routes, passage, economic effects and save-roundtrip checks."""
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'source'))
from remake import (cattle_routes, grain_units, historic_roads as h, march_preview, public_works,
                    road_disasters, road_stations as posts, seismic_field, strategy, transport_capacity)
from remake.errors import GameError
from remake.session import CampaignSession


def new(faction='shu',trial=True):
    s=CampaignSession([ROOT/'game/data/campaigns/234-02.json'],record_journal=False)
    args=dict(faction=faction,seed=2026,full_world=True,terrain_march=True,disaster_rules_version=20)
    if trial:
        args['historic_roads']=True
    s.command('new',args,0)
    return s


def order(s,operation,key='tangluo-2'):
    s.command('strategy',dict(action='road_post',post=key,operation=operation,city='hanzhong'),s.revision)


class HistoricalNetwork(unittest.TestCase):
    def roundtrip(self,s):
        save=s.export_save(compact=True)
        s.load_save(save,s.revision)
        self.assertEqual(save,s.export_save(compact=True))

    def test_parallel_departure_and_saving(self):
        s=new()
        g=s.game
        st=g.state
        preview=march_preview.preview(g,st,'hanzhong','jingzhao',s.revision)
        self.assertEqual({opt['mode'] for opt in preview['options']},{'special','tangluo'})
        quote=g._travel_view(st)['travel_quotes']['hanzhong:jingzhao:tangluo']
        self.assertEqual(quote['routes'][0]['id'],h.TANGLUO)
        self.assertGreater(len(quote['routes'][0]['terrain_time']),1)
        i=next(i for i in st.cities['hanzhong'].roster.officer_ids if st.officers[i].troops)
        s.command('depart',dict(source='hanzhong',target='jingzhao',officers=[i],route_mode='tangluo'),s.revision)
        row=g.state.extension['travel']['marches'][0]
        self.assertEqual(row['quote']['routes'][0]['id'],h.TANGLUO)
        state=g.state
        city=state.cities['jingzhao']
        before=city.reserves
        pool=state.extension[strategy.KEY]
        posts.defend(g,state,pool)
        posts.defend(g,state,pool)
        self.assertEqual(city.reserves,before-100)
        self.assertEqual(posts.defence(state,'jingzhao',h.TANGLUO),3)
        order(s,'guard')
        order(s,'cut')
        journey=g.state.extension['travel']['marches'][0]
        self.assertEqual(seismic_field.obstruction(g.state,journey)['turns'],3)
        self.assertTrue(road_disasters.at_stop(g.state,journey,'hanzhong','jingzhao'))
        self.roundtrip(s)

    def test_route_order_and_passage(self):
        s=new()
        g=s.game
        st=g.state
        def direct(a,b,mode='land'):
            return g._travel_path(st,a,b,st.cities[a].owner,mode,adjacent=True)
        with grain_units.using(st), g._strategy_routes():
            def edge(a,b,m='land'):
                return direct(a,b,m)['routes'][0]['id']
            self.assertNotEqual(edge('henei','shangdang','baixing'),edge('henei','shangdang','taihang'))
            self.assertEqual(edge('hefei','danyang','river'),h.RUXU)
            self.assertEqual(edge('danyang','hefei','river'),h.RUXU)
            self.assertEqual(edge('jingzhao','nanyang'),'jingzhao:nanyang:wuguan')
            st.cities['nanxiang'].owner='shu'
            self.assertIsNone(direct('jingzhao','nanyang'))
            st.cities['wudu'].owner=st.cities['jiameng'].owner='wei'
            self.assertEqual(edge('hanzhong','baxi'),'baxi:hanzhong:land')
            self.assertEqual(edge('baxi','hanzhong'),'baxi:hanzhong:land')
            self.assertIsNone(direct('hanzhong','baxi','tangluo'))
            self.assertNotIn(('yinping','yinping:shujun:land'),cattle_routes.network(g,st,'wei').edges)
        self.assertEqual(set(g.catalog.data['road_book']),set(posts.BOOK))

    def test_guards_tolls_repairs_and_conservation(self):
        s=new()
        g=s.game
        def st():return s.game.state
        def town():return st().cities['hanzhong']
        def deployed():return st().extension[strategy.KEY]['road_posts']['tangluo-2']
        before=(town().reserves,town().grain,town().gold)
        with self.assertRaises(GameError):
            order(s,'guard','tangluo-0')
        order(s,'guard')
        self.assertEqual(town().reserves+deployed()['guard'],before[0])
        self.assertEqual(town().grain+deployed()['grain'],before[1])
        self.assertEqual(posts.defence(st(),'hanzhong',h.TANGLUO),3)
        self.assertEqual(posts.defence(st(),'hanzhong','hanzhong:jingzhao:ziwu'),0)
        order(s,'toll')
        self.assertEqual(posts.toll(st(),h.TANGLUO,9,11),1)
        self.assertEqual(town().gold,before[2]-20+1)
        order(s,'cut')
        self.assertIn(h.TANGLUO,road_disasters.blocked(st()))
        self.assertNotIn(h.TANGLUO,{r['id'] for r in g._known_routes(st())})
        self.assertTrue(g._travel_path(st(),'hanzhong','jingzhao','shu','special',adjacent=True))
        self.assertIsNone(g._travel_path(st(),'hanzhong','jingzhao','shu','tangluo',adjacent=True))
        self.assertEqual(next(iter(posts.closures(g.catalog,st())))['turns'],3)
        self.assertTrue(any(r.get('post')=='興勢圍' for r in march_preview.map_road_status(g.catalog,st())))
        self.roundtrip(s)
        order(s,'repair')
        self.assertNotIn(h.TANGLUO,road_disasters.blocked(st()))
        order(s,'withdraw')
        order(s,'ship')
        self.assertEqual((town().reserves,town().grain),before[:2])
        self.roundtrip(s)

    def test_once_only_and_opening(self):
        s=new()
        order(s,'guard')
        order(s,'cut')
        g=s.game
        st=g.state
        pool=st.extension[strategy.KEY]
        row=pool['road_posts']['tangluo-2']
        original=row['grain']
        for _ in range(2):
            posts.view(g,st)
            strategy.settle(g,st)
        self.assertEqual(row['grain'],original-grain_units.amount(2))
        st.turn+=3
        self.assertNotIn(h.TANGLUO,road_disasters.blocked(st))
        st.year,st.month,st.day=246,6,21
        self.assertNotIn(h.MAONIU,{r['id'] for r in g._known_routes(st)})
        self.assertIn('qianwei:yuexi:anshang',{r['id'] for r in g._known_routes(st)})
        strategy.settle(g,st)
        strategy.settle(g,st)
        self.assertEqual(sum(r['kind']=='maoniu' for r in pool['reports']),1)
        st.month=7
        self.assertIn(h.MAONIU,{r['id'] for r in g._known_routes(st)})

    def test_named_works_and_old_save(self):
        for trial in (False,True):
            s=new(trial=trial)
            g=s.game
            st=g.state
            self.roundtrip(s)
            self.assertEqual(h.TANGLUO in {r['id'] for r in g._known_routes(st)},trial)
            pool=st.extension.setdefault(strategy.KEY,strategy.new_pool())
            pool[public_works.FIELD]={'tangluo':dict(left=0,finish=0)}
            for target in ('fufeng','jingzhao'):
                self.assertEqual(bool(public_works.road_bonus(st,'hanzhong',target)),not trial)
            if trial:
                self.assertGreater(public_works.road_bonus(st,'hanzhong','jingzhao',route=h.TANGLUO),0)
                quote=g._travel_path(st,'hanzhong','jingzhao','shu','tangluo',adjacent=True)
                cap=lambda:transport_capacity.physical(g,st,quote)['physical_capacity']
                after=cap()
                pool[public_works.FIELD].clear()
                self.assertGreater(after,cap())

    def test_actual_convoy(self):
        s=new('wei')
        g=s.game
        # The 234 opening has no officers at Henei. Move one Wei escort
        # from Jingzhao inside the fixture, conserving roster and troops.
        origin=g.state.cities['jingzhao'].roster.officer_ids
        for i in list(origin)[1:]:
            origin.remove(i)
            g.state.cities['henei'].roster.officer_ids.append(i)
            try:
                s.command('dispatch_transport',dict(source='henei',target='shangdang',officers=[i],
                    cargo=dict(gold=1,grain=10,reserves=0),route_mode='baixing'),s.revision)
                break
            except GameError as error:
                reason=str(error)
        else:
            self.fail(locals().get('reason','no escort'))
        convoy=g.state.extension['logistics']['convoys'][-1]
        self.assertEqual(convoy['journeys'][0]['quote']['routes'][0]['id'],h.CHOICES['baixing'])
        self.roundtrip(s)
