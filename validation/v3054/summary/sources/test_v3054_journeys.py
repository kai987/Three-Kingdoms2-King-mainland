"""Focused regressions for the offline schema 2 journey resolver."""

from copy import deepcopy
import json
from pathlib import Path
import unittest

from v3054_journeys import EvidenceError, Journeys, pair_identities

FIXTURE = Path(__file__).parent / 'fixtures/v3054-chibi-return-slices.json'
SLICES = json.loads(FIXTURE.read_bytes())['runs']
HAN = ('han_xuan', 27, 0)


def graph(layer, records=None, **kwargs):
    source = SLICES[layer]
    index = Journeys(layer, source['run'], **kwargs)
    for event in deepcopy(source['events'] if records is None else records):
        index.record(event)
    return index


class JourneyEvidenceTests(unittest.TestCase):
    def test_real_delayed_battle_settlement_and_no_field_shortage(self):
        a, b = (graph(layer) for layer in ('B0', 'V3052'))
        self.assertEqual(a.scope, ('B0', 'B0-208-10-2026-211'))
        self.assertEqual(b.scope, ('V3052', 'B1-208-10-2026-211'))
        for index in (a, b):
            r = index.births[HAN]
            s = index.battles[r['battle_id']]
            self.assertEqual((r['sequence'], s['sequence'], r['commit'], r['tick']), (2323,2325,2,20))
            self.assertEqual((r['bag'], r['credit_units'], r['path']), (2685,2200000,['jiangxia','changsha']))
            rows = [e for e in SLICES[index.scope[0]]['events'] if e['kind']=='unit_meal_settled']
            self.assertEqual((len(rows), sum(e['required_grain'] for e in rows),
                              sum(e['paid_grain'] for e in rows), sum(e['missing_grain'] for e in rows)), (10,25,25,0))
        left, _, _ = a.resolve()
        right, _, _ = b.resolve()
        self.assertEqual(pair_identities(left, right, {HAN}, {HAN}), ({HAN:HAN},set(),set()))

    def test_genuine_inheritance_chain_policy_preserves_explicit_journey_order(self):
        index = graph('V3052')
        resolved, _, edges = index.resolve()
        for n in range(1,3):
            self.assertIn(('wei',159,n), resolved)
            self.assertEqual(edges['wei',159,n], (('wei',159,n-1),))

    def test_missing_real_predecessor_and_missing_settlement_have_distinct_reasons(self):
        archive = SLICES['V3052']['events']
        whole = graph('V3052')
        successor = whole.births['wei',159,2]
        seen = graph('V3052', [successor], start_turn=successor['departure_turn'])
        self.assertEqual(seen.resolve()[1]['wei',159,2], 'predecessor_before_window')
        sliced = graph('V3052', [e for e in archive if e['sequence']!=2325])
        self.assertEqual(sliced.resolve()[1][HAN], 'battle_settlement_not_recorded')

    def test_actual_multi_withdrawals_and_city_defender_with_no_own_entrance(self):
        index = graph('B0')
        signatures, reasons, edges = index.resolve()
        battle = index.successors['battle-25']
        self.assertGreaterEqual(len(battle),2)
        for key in battle.values():
            self.assertIn(key, signatures)
            self.assertNotEqual(len(edges[key]),0)
        defenders = index.successors['battle-5']
        self.assertIn(('wei',31,0), signatures)
        self.assertTrue(all(key in signatures and not reasons[key] for key in defenders.values()))
        self.assertFalse(any(445 in {p['id'] for p in e['people']} for e in index.entries['battle-5'].values()))

    def test_wrong_scope_commit_tick_and_conflicting_actor_fail(self):
        for field, value, reason in (('run','foreign','run scope'),('tick',21,'transaction'),
            ('commit',3,'transaction'),('successor_march',987,'personnel')):
            with self.subTest(field=field):
                data = deepcopy(SLICES['B0']['events'])
                event = next(e for e in data if e['sequence']==2325)
                if field=='successor_march':
                    next(p for p in event['people'] if p['id']==270)[field]=value
                else:
                    event[field]=value
                with self.assertRaisesRegex(EvidenceError,reason):
                    graph('B0',data).resolve()

    def test_duplicates_and_invalid_explicit_reference_fail(self):
        book = graph('B0')
        for event in (book.births[HAN], book.battles['battle-1'], next(iter(book.entries['battle-1'].values()))):
            with self.assertRaisesRegex(EvidenceError,'duplicate'):
                graph('B0', [event, dict(event,sequence=event['sequence']+1)])
        bad = deepcopy(book.births['wei',33,1])
        bad['predecessor']['unit_id'] = 34
        with self.assertRaisesRegex(EvidenceError,'invalid explicit predecessor'):
            graph('B0',[bad])

    def test_cycle_is_detected_and_signature_ambiguity_has_no_fallback(self):
        index = graph('B0')
        key, event = next(iter(index.entries['battle-1'].items()))
        rows = deepcopy(SLICES['B0']['events'])
        replacement = next(e for e in rows if e['sequence']==event['sequence'])
        replacement.update(owner=HAN[0],unit_id=HAN[1],journey_index=HAN[2])
        with self.assertRaisesRegex(EvidenceError,'cyclic journey ancestry'):
            graph('B0',rows).resolve()
        self.assertEqual(pair_identities({'a':'dup','b':'dup'}, {'single':'dup'}, {'a'}, {'single'}),
                         ({},{'a','b'},{'single'}))


if __name__ == '__main__':
    unittest.main()
