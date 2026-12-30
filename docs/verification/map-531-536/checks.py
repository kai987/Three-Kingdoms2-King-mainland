"""Run from the repository root with PYTHONPATH=source:tests."""
from copy import deepcopy
from types import SimpleNamespace
import json, unittest
from pathlib import Path
from unittest.mock import patch
from remake import battle_grid as grid, battle_survey as survey
from remake.campaign import Campaign, Catalog
from remake.world_campaign import additions
from campaign_fixtures import controlled_catalog


def fresh(manual=False):
    game=Campaign(controlled_catalog())
    game.command('new',dict(seed=2026,faction='shu',battle_rules_version=536),0)
    s=game.state
    game._start_expanded_battle(s,s.cities['xiangyang'],s.cities['nanyang'],[146],manual_deployment=manual)
    return game


class Checks(unittest.TestCase):
    def test_531_atlas(self):
        for city in ('hanzhong','nanjun','jiangxia','selenga','kabul'):
            i=survey.atlas()['dates']['20810'][city]
            t=survey.field('gis-'+str(i))['survey']
            print(city,i,t['climate'],[t['tiles'].count(str(c)) for c in range(6)],len(t['roads']))
        count=total=0
        ids=set()
        for folder in ('campaigns','supplements'):
            base=Path('game/data')
            for file in json.loads((base/folder/'index.json').read_text())['catalogs']:
                data=json.loads((base/file).read_text())
                keys=set(data['active_cities'])|{c['id'] for c in additions(data)['cities']}
                ids.update(keys)
                catalog=SimpleNamespace(data=data)
                for city in keys:
                    key=survey.identity(catalog,city)
                    f=survey.field(key)
                    self.assertEqual(f['survey']['tiles'].count('5'),1)
                    self.assertEqual(len(f['survey']['tiles']),589)
                    for direction in ('north','south','east','west'):
                        group=[p for side in survey.SIDES for p in survey._zone(key,direction,side)[:10]]
                        self.assertEqual(len(set(group)),20,(key,city))
                    total+=1
                count+=1
        print(count,total,len(ids))
        self.assertEqual((count,total,len(ids)),(30,6310,228))

    def test_531_deployment(self):
        for manual in (False,True):
            g=fresh(manual)
            b=g.state.battle
            ctx=grid.view(g,g.state,b)
            self.assertEqual(ctx['deployment']['policy'],'survey')
            self.assertIn('survey',ctx)
            self.assertEqual(bool(ctx['placement'] and ctx['placement']['pending']),manual)
            before=g.export_save()
            other=Campaign(g.catalog)
            other.load_save(before,0)
            self.assertEqual(other.export_save(),before)
            grid.validate(g,g.state,b)


    def test_532_terrain(self):
        from remake import siege
        rate=survey.attack_percent
        self.assertGreater(rate('cavalry',2,2,False,False,True,0),rate('cavalry',0,2,False,False,True,0))
        self.assertGreater(rate('infantry',3,3,True,False,False,0),rate('infantry',3,3,False,False,False,0))
        p=dict(side='attackers',kind='infantry',x=1,y=1,troops=50,withdrawn=False)
        e=dict(p,side='defenders',x=6)
        self.assertIsNone(siege._ray_target(dict(units=[p,e]),p,[e]))
        self.assertIs(siege._ray_target(dict(units=[p,e]),p,[e],5),e)
        e['x']=2
        ally=dict(p,x=3)
        self.assertEqual(survey.pressure(p,e,[p,e,ally]),18)
        ally.update(x=2,y=0)
        self.assertEqual(survey.pressure(p,e,[p,e,ally]),10)
        ally['troops']=0
        self.assertEqual(survey.pressure(p,e,[p,e,ally]),0)


    def test_533_gates(self):
        from remake import siege, battle_works
        from test_remake_battle_siege import castle_contact
        for engine in ('ram','stone','ladder','parley'):
            g=fresh()
            s=g.state
            castle_contact(g)
            b=s.battle
            a,t=b['attackers'][0],b['defenders'][0]
            context=grid.siege_context(b,a,t)
            row=siege.begin(g,s,a,t,context)
            siege.form(g,s,dict(battle_id=b['id'],formation=2,assault=engine))
            siege.validate(g,s,b)
            w=row['works']
            self.assertIn((6,5),siege._walls(b,row))
            previous=deepcopy(row)
            grid.view(g,s,b)
            self.assertEqual(previous,row)
            for _ in range(10):battle_works.advance(s,b,row)
            self.assertNotIn((6,5),siege._walls(b,row))
            self.assertEqual((6,3) in siege._walls(b,row),engine!='ladder')
            siege.validate(g,s,b)


    def test_534_naval(self):
        from remake import strategy, naval_battle as navy
        g=Campaign(Catalog('game/data/campaigns/208-10.json'))
        g.command('new',dict(seed=2026,faction='shu',battle_rules_version=536),0)
        def order(action,**kw):
            g.command('strategy',dict(city='jiangxia',action=action,**kw),g.revision)
        order('build',captain=999,hull='tower')
        order('sail',route='nanjun:jiangxia:river',mission='blockade',formation='line',order='volley')
        order('maneuver',formation='wedge',order='fire')
        s=g.state
        pool=s.extension[strategy.KEY]
        f=pool['fleets']['jiangxia']
        f['remaining']=1
        weather=dict(wind=1,flow=-1,storm=0)
        enemy=dict(formation='linked')
        a=navy.exchange(f,enemy,weather)
        self.assertGreater(a[0],navy.exchange(f,enemy,dict(weather,storm=2))[0])
        self.assertGreater(navy.exchange(dict(f,order='land'),enemy,weather,support=True)[2],a[2])
        with patch.object(navy,'resolve',wraps=navy.resolve) as calls:
            strategy.settle(g,s)
            save=g.export_save()
            strategy.settle(g,s)
            self.assertEqual(calls.call_count,1)
            self.assertEqual(save,g.export_save())
        self.assertEqual(len(pool['water_battles']),1)
        self.assertEqual(pool['water_battles'][0]['weather']['flow'],-1)
        self.assertLess(f['hp'],100)
        Campaign(g.catalog).load_save(save,0)


    def test_535_guard(self):
        from remake import tactical_ai, battle_doctrine
        from remake.campaign_expansion import TACTICS
        g=fresh()
        s=g.state
        b=s.battle
        a,t=b['attackers'][0],b['defenders'][0]
        row=b['extended']['tactical']
        row['side']='defenders'
        row['positions'][str(a['id'])]=dict(x=12,y=9)
        row['positions'][str(t['id'])]=dict(x=16,y=9)
        before=deepcopy(b)
        with patch.object(battle_doctrine.Picture,'rank',autospec=True,side_effect=battle_doctrine.Picture.rank) as rank:
            action=tactical_ai.choose_action(s,b,'defenders','attackers','plain',TACTICS)
            self.assertEqual(rank.call_count,1)
        self.assertEqual(before,b)
        self.assertTrue(action.get('rescue'))
        self.assertEqual((action['x'],action['y']),(15,9))
        row['positions'][str(t['id'])]=dict(x=15,y=9)
        action=tactical_ai.choose_action(s,b,'defenders','attackers','plain',TACTICS)
        self.assertNotEqual(action['kind'],'move')
        b['round']=4
        a['troops']=1
        b['extended']['supply']['sides']['attackers'].update(remaining=0,credit_units=0)
        self.assertTrue(battle_doctrine.exhausted(s,b,'attackers'))


    def test_536_delegate(self):
        from remake.errors import GameError
        g=fresh(True)
        command=dict(battle_id=g.state.battle['id'])
        before=g.export_save()
        with self.assertRaises(GameError):g.command('battle_quick',command,g.revision)
        self.assertEqual(g.export_save(),before)
        g=fresh()
        other=Campaign(g.catalog)
        other.load_save(g.export_save(),0)
        with patch.object(g,'_resolve_ai_battle',wraps=g._resolve_ai_battle) as run:
            g.command('battle_quick',command,g.revision)
            self.assertEqual(run.call_count,1)
        self.assertEqual(g.state.phase,'result')
        other.command('battle_quick',command,other.revision)
        self.assertEqual(g.export_save(),other.export_save())
        result=g.export_save()
        restored=Campaign(g.catalog)
        restored.load_save(result,0)
        with self.assertRaises(GameError):g.command('battle_quick',command,g.revision)
        self.assertEqual(g.export_save(),result)
        for session in (g,restored):
            session.command('settle',command,session.revision)
            self.assertIsNone(session.state.battle)
        self.assertEqual(g.export_save(),restored.export_save())


    def test_536_persistent_assault(self):
        from test_remake_battle_siege import castle_contact
        from remake import siege
        game=fresh()
        b,a,t,_=castle_contact(game)
        def action(kind,**args):
            game.command(kind,dict(battle_id=b['id'],**args),game.revision)
        action('attack',actor=a['id'],target=t['id'])
        action('siege_form',formation=2,assault='stone')
        action('siege_orders',orders={k:'advance' for k in siege.KINDS})
        action('siege_step')
        w=game.state.battle['extended']['siege']['works']
        self.assertEqual(w['gate'],w['capacity']-3)
        save=game.export_save()
        other=Campaign(game.catalog)
        other.load_save(save,0)
        self.assertEqual(other.export_save(),save)

if __name__=='__main__':unittest.main(verbosity=2)
