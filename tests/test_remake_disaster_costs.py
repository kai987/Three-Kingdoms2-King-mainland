"""Live district prices, player and delegated commits, and save compatibility."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from remake import city_development as development, disaster_costs as costs
from remake import disaster_response, facilities, refugees, seismic_recovery
from remake.errors import GameError
from remake.session import CampaignSession

DATA = Path(__file__).resolve().parents[1] / 'game/data/campaigns'


def opening(*, modern=True, world=False, observer=False):
    path, faction, seed = ('208-10', 'wu', 20810) if world else ('190-01', 'ma_teng', 63996)
    session = CampaignSession([DATA / (path+'.json')], record_journal=False)
    payload = dict(faction='observer' if observer else faction, seed=seed, full_world=world,
                   disaster_rules_version=20 if world else 19)
    if modern:
        payload[costs.FIELD] = 1
    session.command('new', payload, 0)
    return session


def offer(s, kind, key='wuwei', actor=803):
    catalog = s.view()['catalog']
    facility = catalog['facilities']['cities'][key]
    if kind == 'improve_prevention':
        return facility['prevention_quotes'][str(actor)]
    if kind == 'relieve_city':
        return facility['recovery']['relief_quotes'][str(actor)]
    return catalog['city_development']['cities'][key]['actor_quotes'][str(actor)][kind]


class DisasterCosts(TestCase):
    def test_four_factors_and_tiers_move_each_price(self):
        def prices(population=10000, tier='normal', level=1, cells=20, politics=50, intellect=50):
            basis = costs.basis(dict(population=population, tier=tier, level=level, affected_cells=cells),
                                SimpleNamespace(politics=politics, intellect=intellect))
            return [costs.fee(base, basis['factor']) for base in (*costs.PREVENTION, *costs.RESTORATION)] + [
                costs.relief(100, basis)]
        base = prices()
        for changed in (prices(100000), prices(tier='large'), prices(level=3), prices(cells=300),
                        prices(politics=10), prices(intellect=10)):
            self.assertTrue(all(a < b for a, b in zip(base, changed)))
        self.assertTrue(all(10*b >= 14*a for a,b in zip(base, prices(100000,'large'))))
        self.assertEqual(prices(level=0,cells=0)[::4], [36,37,49])
        self.assertEqual(costs.relief(0, {'factor':40000}), 0)
        self.assertEqual(costs.relief(51, {'factor':40000}), 56)

    def test_live_advice_reuses_city_price_and_commits_once(self):
        s = opening()
        g, t = s.game, s.game.state
        frozen = s.export_save(compact=True)
        with patch.object(costs, '_district', wraps=costs._district) as scan:
            catalog = s.view()['catalog']
        self.assertEqual(frozen,s.export_save(compact=True))
        counts = Counter(call.args[2] for call in scan.call_args_list)
        self.assertEqual((counts['wuwei'], max(counts.values())), (1,1))
        rows = {q['kind']: q for q in catalog['disaster_advice']['items'] if q['city']=='wuwei'}
        q = rows['relieve_city']
        c = catalog['facilities']['cities']['wuwei']
        self.assertEqual((q['payload']['actor'], q['grain'], q['gold']), (803,268,42))
        self.assertEqual([r['gold'] for r in c['recovery']['relief_quotes'].values()], [50,45,42,46])
        old = c['prevention_quotes']['803']['cost_basis']
        self.assertEqual(old, q['cost_basis'])
        self.assertEqual(old, catalog['city_development']['cities']['wuwei']['actor_quotes']['803']['develop_land']['cost_basis'])
        self.assertEqual((old['level'],old['affected_cells'],old['coverage']), (1,119,6))
        city = t.cities['wuwei']
        revision = s.revision
        s.command(q['kind'],q['payload'],revision)
        paid = g.state.cities['wuwei']
        self.assertEqual((city.gold-paid.gold,city.grain-paid.grain),(42,268))
        self.assertEqual(offer(s,'improve_prevention')['cost_basis']['population'], old['population']+268)
        after = s.export_save(compact=True)
        for rev in (revision,s.revision):
            with self.assertRaises(GameError):
                s.command(q['kind'],q['payload'],rev)
        self.assertEqual(after, s.export_save(compact=True))

    def test_seeded_effects_and_legacy_prices(self):
        for modern in (False, True):
            s = opening(modern=modern)
            outcome = []
            for kind in ('improve_prevention','develop_land','relieve_city'):
                q = offer(s,kind) if modern or kind!='relieve_city' else {'gold':3}
                before = s.game.state
                s.command(kind,dict(city='wuwei',actor=803),s.revision)
                t = s.game.state
                paid = before.cities['wuwei'].gold - t.cities['wuwei'].gold
                if kind == 'relieve_city':
                    self.assertEqual(paid,q['gold'])
                else:
                    self.assertLessEqual(q['gold_min'],paid)
                    self.assertLessEqual(paid,q['gold_max'])
                    receipt = t.extension['events']['items'][-1]['details']
                    self.assertEqual(receipt['gold'],paid)
                    self.assertEqual('cost_factor' in receipt, modern)
                self.assertEqual(t.rng.draws-before.rng.draws, 0 if kind=='relieve_city' else 2)
                self.assertGreaterEqual(t.cities['wuwei'].gold,0)
                outcome.append((paid,t.rng.state,deepcopy(t.extension['facilities']['cities']['wuwei']),
                                deepcopy(t.extension['city_development']['cities']['wuwei'])))
                snap=s.export_save(compact=True)
                s.load_save(snap,s.revision)
                self.assertEqual(snap,s.export_save(compact=True))
            if modern:
                for a,b in zip(outcome,legacy):
                    self.assertGreater(a[0],b[0])
                    self.assertEqual(a[1:],b[1:])
            else:
                legacy=outcome

    def test_funds_reject_before_book_storage_or_rng(self):
        s = opening()
        for kind in ('relieve_city','develop_land','improve_prevention'):
            q = offer(s,kind)
            gold = q.get('gold_max',q.get('gold'))
            s.game.state.cities['wuwei'].gold = gold-1
            q = offer(s,kind)
            self.assertFalse(q.get('eligible') or q.get('can_relieve') or q.get('can_prevent'))
            before = s.export_save(compact=True)
            with self.assertRaises(GameError):
                s.command(kind,dict(city='wuwei',actor=803),s.revision)
            self.assertEqual(before,s.export_save(compact=True))

    def test_full_world_partial_batch_and_ordinary_development(self):
        s = opening(world=True)
        state = s.game.state
        city = state.cities['kuaiji']
        district = state.extension['city_development']['cities'][city.id]
        district['land'] = district['baseline']['land']
        for kind in development.ACTIONS:
            q=offer(s,kind,city.id,133)
            self.assertNotIn('cost_basis',q)
            self.assertEqual(q['gold_max'],development._gold_choices(q['intellect'])[-1])
        refugees.displace(state,city.id,'weather',941)
        waiting = seismic_recovery.sites(state)[city.id]['waiting']
        q = offer(s,'relieve_city',city.id,133)
        price = offer(s,'improve_prevention',city.id,133)['cost_basis']
        batch = seismic_recovery.quote(state,city)['grain']
        self.assertGreater(batch,0)
        self.assertLess(batch,941)
        self.assertEqual(q['gold'],costs.relief(batch,price))
        s.command('relieve_city',dict(city=city.id,actor=133),s.revision)
        self.assertEqual(city.gold - s.game.state.cities[city.id].gold,q['gold'])
        self.assertEqual(seismic_recovery.sites(s.game.state)[city.id]['waiting'],waiting-batch)

    def test_observer_ai_and_auto_policy_respect_live_ceiling(self):
        s = opening(observer=True)
        game, state = s.game, s.game.state
        state.phase = 'ai'
        owner = 'ma_teng'
        with patch.object(costs,'_district', wraps=costs._district) as scan:
            orders = disaster_response._plans(game,state,{owner})
        self.assertEqual(Counter(c.args[2] for c in scan.call_args_list)['wuwei'],1)
        q = next(q for q in orders if q['kind']=='relieve_city' and q['city']=='wuwei')
        self.assertEqual(q['gold'],42)
        city = state.cities['wuwei']
        before = city.gold
        disaster_response.run_ai(game,state)
        self.assertEqual(before-city.gold,q['gold'])
        self.assertEqual(seismic_recovery.sites(state)['wuwei']['assisted'],268)
        rules=state.extension['facilities']['factions'][owner]
        rules.update(facilities.DEFAULT_POLICY)
        rules.update(enabled=True,gold_budget=20,auto_treat=False)
        for key,other in state.cities.items():
            if other.owner==owner and key!=city.id:
                other.gold=0
        rich=deepcopy(state)
        self.assertEqual(facilities.auto_turn(game,state,owner),[])
        self.assertEqual(facilities.auto_turn(game,state,owner),[])
        rich.extension['facilities']['factions'][owner].update(gold_budget=100,gold_floor=city.gold-100)
        receipts=facilities.auto_turn(game,rich,owner)
        self.assertEqual(len(receipts),1)
        self.assertTrue(19 < receipts[0]['gold'] <= 100)
        self.assertEqual(facilities.auto_turn(game,rich,owner),[])

    def test_ai_restores_once_then_pays_ordinary_price_and_cannot_repair_for_free(self):
        s = opening(observer=True)
        game, state = s.game, s.game.state
        state.phase = 'ai'
        owner = 'ma_teng'
        for key, city in state.cities.items():
            if city.owner == owner:
                row = state.extension['city_development']['cities'][key]
                row.update(governance=100, land=row['baseline']['land']-1, industry=999)
                city.gold = 0
        poor = deepcopy(state)
        unpaid = development.auto_turn(game, poor, owner)
        self.assertFalse(any(order['development']=='land' for order in unpaid))
        state.cities['wuwei'].gold = 2500
        with patch.object(costs,'_district', wraps=costs._district) as scan:
            orders = development.auto_turn(game, state, owner)
        self.assertEqual(scan.call_count, 2)  # one shared planning scope and one fresh commit
        self.assertEqual([o['development'] for o in orders], ['land'] * 4)
        self.assertIn('cost_factor', orders[0])
        self.assertTrue(all('cost_factor' not in o and o['gold'] <= 26 for o in orders[1:]))
        self.assertEqual(2500 - state.cities['wuwei'].gold, sum(o['gold'] for o in orders))
        self.assertEqual(development.auto_turn(game, state, owner), [])

    def test_corrupt_version_and_event_fee_rejected(self):
        s=opening()
        g=s.game
        s.command('improve_prevention',dict(city='wuwei',actor=803),s.revision)
        for value in (True,0,2,None):
            bad=deepcopy(g.state)
            bad.extension['facilities'][costs.FIELD]=value
            with self.assertRaises(ValueError):
                g.validate(bad)
        for key,value in [('gold',999),('cost_factor',True),('cost_factor',70000)]:
            bad=deepcopy(g.state)
            bad.extension['events']['items'][-1]['details'][key]=value
            with self.assertRaises(ValueError):
                g.validate(bad)
