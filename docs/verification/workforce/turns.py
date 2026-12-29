"""Compare issued orders in the player and spectator loops, including reloads."""
import sys
from unittest.mock import patch
sys.path[:0] = ['source', 'docs/verification/industry']
from sample import start, cmd, ind, restore, RULES
from remake import mining, workforce, battle_placement, battle_reinforcements

RULES.update(battle_rules_version=536)


def run(observer, capture=False):
    faction, opening, city, deposit, product = (('han', '184-02', 'henan', 'tie', 'iron') if capture
                                                else ('wu', '208-10', 'danyang', 'tongling', 'copper'))
    ss = start('observer' if observer else faction, 8, 18402, opening)
    def action(kind, **kw):
        ss.command(kind, kw, ss.revision)
    if observer:
        action('observer_control', faction=faction)
    cmd(ss, city, 'develop_site', site=deposit)
    cmd(ss, city, 'upgrade')
    actors = ss.game.state.cities[city].roster.officer_ids
    actor = actors[0] if capture else max(actors, key=lambda k: ss.game.state.officers[k].profile.politics)
    cmd(ss, city, 'appoint', actor=actor)
    restore(ss)
    if observer:
        action('observer_control', faction='observer')
    with patch.object(mining, 'extract', wraps=mining.extract) as extract:
        for _ in range(420):
            s = ss.game.state
            if s.turn >= 12:
                break
            if s.phase == 'city' and (pending := s.extension['pending_succession'].get(s.player)):
                action('choose_successor', officer=pending['candidates'][0])
                continue
            if not capture and s.turn >= 10 and s.phase == 'city':
                if observer:
                    action('observer_control', faction=faction)
                live = ss.game.state
                c = live.cities[city]
                t = ind.pool(live)['towns'][city]
                away = ss.game._march_ids(live)
                if not ind.master(live, c, t, away):
                    ready = [i for i in c.roster.officer_ids if i not in away and ind.domestic._working(live,faction,i)]
                    print('replace supervisor', t['master'], ready,flush=True)
                    cmd(ss, city, 'appoint', actor=ready[0])
                if s.turn == 10:
                    cmd(ss, city, 'craft', good=product)
                if observer:
                    action('observer_control', faction='observer')
            if s.phase == 'result':
                action('settle', battle_id=s.battle['id'])
                continue
            if s.phase == 'battle':
                b = s.battle
                if battle_reinforcements.supporting_side(b):
                    action('battle_decline_support', battle_id=b['id'])
                elif battle_placement.pending(b):
                    actor = battle_placement.view(ss.game, s, b)['actor']
                    action('battle_place', battle_id=b['id'], actor=actor,
                           **b['extended']['tactical']['positions'][str(actor)])
                elif b['extended']['duel']:
                    action('duel_action', battle_id=b['id'], move='withdraw')
                elif siege := b['extended'].get('siege'):
                    if siege['stage'] == 'formation':
                        action('siege_form', battle_id=b['id'], formation=3)
                    elif siege['stage'] == 'orders':
                        action('siege_orders', battle_id=b['id'], orders={
                            k:'advance' for k in ('infantry', 'archer', 'cavalry', 'general')})
                    else:
                        action('siege_step', battle_id=b['id'])
                else:
                    action('battle_quick', battle_id=b['id'])
                continue
            kind = 'observe_turn' if observer else dict(city='end_turn', arrivals='arrivals', ai='ai')[s.phase]
            action(kind, **({'turn': s.turn} if kind == 'ai' else {}))
            if ss.game.state.turn == s.turn:
                continue
            restore(ss)
            now = ss.game.state
            p = ind.pool(now)
            t = p['towns'][city]
            labor = workforce.view(now)
            for row in labor.values():
                assert row['population'] == row['other'] + row['free'] + sum(row['jobs'].values())
            if city in labor:
                detail = labor[city]
                print('labor', detail['population'], detail['free'], {k:v for k,v in detail['jobs'].items() if v}, flush=True)
            print(opening, observer, now.cities[city].owner, now.turn, now.month, now.day, extract.call_count, p['mining'][deposit],
                  t['produced'], t['consumed'], t['master'], t['works'], flush=True)
            if capture and now.turn == 4:
                assert now.cities[city].owner != faction
                assert extract.call_count == 1 and not p['mining'][deposit]['running']
                assert p['mining'][deposit]['extracted'] == 0 and p['mining'][deposit]['left'] == 10
                return
            assert extract.call_count == (now.turn-1)//3
            m = p['mining'][deposit]
            assert m.get('left',0) == max(0, (13 if capture else 7)-now.turn)
            assert m['extracted'] == int(now.turn>=10)
        assert now.turn == 12 and t['produced'][product] == t['consumed'][product+'_ore'] == 1


for spectator in (False, True):
    run(spectator)
run(False, capture=True)
