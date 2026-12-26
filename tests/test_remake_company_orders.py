"""Map 5.43 orders in the campaign, including saves and original mode guards."""
import sys
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'source'))
from campaign_fixtures import controlled_catalog
from test_remake_battle_siege import castle_contact
from remake import siege, battle_grid, battle_works
from remake.errors import GameError
from remake.campaign import Campaign


def fresh(mode):
    g=Campaign(controlled_catalog())
    g.command('new',dict(seed=2026,faction='shu',battle_rules_version=536),0)
    s=g.state
    g._start_expanded_battle(s,s.cities['xiangyang'],s.cities['nanyang'],[146],manual_deployment=False)
    b,a,t,_=castle_contact(g,fort_side='attackers' if mode=='defence' else 'defenders')
    if mode=='field':
        grid=battle_grid._field(b)
        x,y=next((x,y) for y in range(2,17) for x in range(2,28) if grid['classes'][y][x]==grid['classes'][y][x+1]==2)
        for i,u in enumerate([a,t]):
            b['extended']['tactical']['positions'][str(u['id'])]=dict(x=x+i,y=y)
    send(g,'attack',actor=a['id'],target=t['id'])
    send(g,'siege_form',formation=2)
    return g


def send(g,kind,**kw):
    return g.command(kind,dict(battle_id=g.state.battle['id'],**kw),g.revision)


def board(g):
    return g.state.battle['extended']['siege']


class CompanyTests(TestCase):
    def test_crews_on_both_sides_and_breach(self):
        # Xiahou Dun holds the home fort with leadership 89. Five points
        # of engine work / 1.234 consume four gate HP and carry 0.052.
        for mode,amount in [('siege',4),('defence',1)]:
            game=fresh(mode)
            orders=dict(a0='wait',a1='engineer',a2='engineer')
            initial=board(game)['works']['gate']
            with patch.object(battle_works,'advance',wraps=battle_works.advance) as work:
                send(game,'siege_orders',piece_orders=orders)
                self.assertEqual(work.call_count,0)
                send(game,'siege_step')
                self.assertEqual(work.call_count,1)
                row=board(game)
                self.assertEqual(row['works']['gate'],initial-amount)
                self.assertEqual(row['works'].get('wear',0),52 if mode=='siege' else 0)
                self.assertFalse(any(e['actor'] in ('a1','a2') for e in row['events']))
                if mode=='siege':
                    for _ in range(2):
                        send(game,'siege_orders',piece_orders=orders)
                        send(game,'siege_step')
                    self.assertEqual(work.call_count,3)
                    row=board(game)
                    self.assertTrue(row['works']['opened'])
                    self.assertEqual(row['piece_orders']['attackers']['a1'],'advance')
                    self.assertFalse(any(e['actor'] in ('a1','a2') for e in row['events']))
                    with self.assertRaises(GameError):send(game,'siege_orders',piece_orders=orders)

    def test_unavailable_crews_do_not_work_and_stale_orders_fail(self):
        game=fresh('siege')
        row=board(game)
        orders=dict(a0='wait',a1='engineer',a2='engineer')
        send(game,'siege_orders',piece_orders=orders)
        row=board(game)
        self.assertFalse(siege._valid_pieces(row,'defenders',{f'd{i}':'engineer' if i else 'wait' for i in range(6)}))
        game.state.battle['extended']['support'][str(row['actor'])]['stunned']=1
        send(game,'siege_step')
        row=board(game)
        self.assertEqual(row['works']['capacity']-row['works']['gate'],2)
        self.assertEqual(row['works']['wear'],431)
        saved = game.export_save()
        resumed = Campaign(game.catalog)
        resumed.load_save(saved,0)
        self.assertEqual(resumed.export_save(),saved)
        game = resumed
        self.assertEqual(game.state.battle['extended']['support'][str(row['actor'])]['stunned'],0)
        send(game,'siege_orders',piece_orders=orders)
        send(game,'siege_step')
        self.assertEqual(board(game)['works']['gate'],6)
        self.assertEqual(board(game)['works']['wear'],483)

    def test_legal_context_and_round_trip(self):
        game=fresh('field')
        self.assertFalse(siege._legal_order({'stage':'orders'},'archer','volley'))
        for value in ('engineer','volley','pursue','invalid',None):
            before=game.export_save()
            with self.assertRaises(GameError):
                send(game,'siege_orders',piece_orders=dict(a0='wait',a1=value,a2='advance'))
            self.assertEqual(before,game.export_save())
        send(game,'siege_orders',orders=dict(general='wait',infantry='brace',archer='volley',cavalry='pursue'))
        row=board(game)
        self.assertEqual(row['piece_orders']['attackers']['a1'],'brace')
        saved=game.export_save()
        clone=Campaign(game.catalog)
        clone.load_save(saved,clone.revision)
        for session in [game,clone]:
            send(session,'siege_step')
            self.assertFalse(any(e['actor'].startswith('a') for e in board(session)['events']))
        self.assertEqual(game.export_save(),clone.export_save())

    def test_range_screen_pursuit_and_brace(self):
        game=fresh('field')
        row=board(game)
        units={u['id']:u for u in row['units']}
        for side in siege.SIDES:
            row['piece_orders'][side]={k:'wait' for k in row['piece_orders'][side]}
        a,d=units['a1'],units['d1']
        a.update(kind='archer',x=4,y=4)
        d.update(x=9,y=4)
        row['piece_orders']['attackers']['a1']='volley'
        row['piece_orders']['defenders']['d1']='brace'
        self.assertEqual(siege._stance_damage(row,a,d,100,True),102)
        # A friendly squad between the two units blocks the ray. Moving it
        # later in this same engagement must immediately unblock the shot.
        units['a2'].update(x=6,y=4)
        with patch.object(siege,'_hit',wraps=siege._hit) as hit:
            siege._step_turn(game,game.state,row)
            self.assertEqual(hit.call_count,0)
            units['a2']['y']=3
            siege._step_turn(game,game.state,row)
            self.assertEqual(hit.call_count,1)
            self.assertEqual(row['events'][0]['kind'],'arrow')
            self.assertEqual((a['x'],a['y']),(4,4))
        a.update(kind='cavalry')
        row['piece_orders']['attackers']['a1']='pursue'
        self.assertEqual(siege._stance_damage(row,a,d,100,False),60)
        units['d2'].update(kind='archer',x=4,y=8)
        siege._step_turn(game,game.state,row)
        self.assertEqual((a['x'],a['y']),(4,6))
        self.assertEqual(len([e for e in row['events'] if e['actor']=='a1']),2)

    def test_ray_indexes_live_cells_once_per_shot_and_preserves_priority(self):
        def unit(x,y):
            return dict(x=x,y=y,kind='infantry',withdrawn=False,troops=9)

        archer=unit(6,6)
        enemies=[unit(6,3),unit(6,9),unit(3,6),unit(11,6)]
        blocker=unit(8,6)
        row={'units':[archer,blocker,*enemies]}
        def shoot(expected,reach=5):
            with patch.object(siege,'_live',wraps=siege._live) as live:
                self.assertIs(siege._ray_target(row,archer,enemies,reach),expected)
                self.assertLessEqual(live.call_count,len(row['units']))
        shoot(enemies[2])
        blocker['withdrawn']=True
        shoot(enemies[3])
        shoot(enemies[2],4)
        blocker.update(withdrawn=False,x=9)
        shoot(enemies[2])
        blocker['troops']=0
        shoot(enemies[3])
        for target in reversed(enemies):
            shoot(target)
            target['troops']=0
        shoot(None)

    def test_legacy_orders_fill_missing_opponent_only_once(self):
        game=fresh('field')
        row=board(game)
        other=row.pop('piece_orders')['defenders']
        orders=dict(general='wait',infantry='brace',archer='volley',cavalry='pursue')
        send(game,'siege_orders',orders=orders)
        row=board(game)
        self.assertEqual(row['piece_orders']['defenders'],other)
        other['d0']='retreat'
        row['piece_orders']['defenders']['d0']='retreat'
        send(game,'siege_orders',piece_orders=dict(a0='wait',a1='wait',a2='wait'))
        self.assertEqual(board(game)['piece_orders']['defenders'],other)
