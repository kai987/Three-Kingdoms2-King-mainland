"""Non-calendar evidence checks and bounded synthetic transaction validation."""
import sys
from unittest import TestCase
from common import TOOL_ROOT
sys.path.insert(0,str(TOOL_ROOT/'tests'))
from test_remake_personnel_competition import fixture_catalog, run_case
from copy import deepcopy
from v3074_boundaries import evaluate
from v3074_reader import read_points, validate_movement


class CompetitionEvidenceTests(TestCase):
    def test_enough_people(self):
        four=run_case('buy4',people=4)
        before=four['snapshots'][0]['shadow']['result']
        self.assertEqual((before['departure_room'],before['slots']),(2,1))
        s0=four['snapshots'][0]
        limits=evaluate(s0,fixture_catalog(4))
        self.assertNotEqual(limits['distinct-estimators']['selector'],limits['distinct-estimators']['service'])
        self.assertNotEqual(set(before['eligible']),set(s0['point']['data']['entities'][0]['locals']['eligible']))
        read_points(four['snapshots'],'xiangyang')
        for change in ('order','line','actor','quote-as-payment','shadow-as-actual','wrong-command'):
            points=deepcopy(four['snapshots'])
            if change=='order':points[0],points[3]=points[3],points[0]
            elif change=='line':points[0]['point']['line']=112
            elif change=='actor':points[0]['point']['data']['order']['actor']='missing'
            elif change=='quote-as-payment':points[2]['point']['data']['order']['purchase_gold']=0
            elif change=='shadow-as-actual':points[0]['shadow']['result']['actual_creation']='rejected'
            else:points[1]['point']['command']+=1
            with self.subTest(change=change), self.assertRaises(ValueError):
                read_points(points,'xiangyang')

    def test_failed_shipping(self):
        failed=run_case('dispatch-error',fail=True)
        points=failed['snapshots']
        s0,s1,s2=[p['world']['cities']['xiangyang'] for p in points[:3]]
        order=points[0]['point']['data']['order']
        self.assertEqual((s0['gold']-s2['gold'],s2['grain']-s0['grain']),(order['gold'],order['cargo']))
        self.assertEqual(s1,s2)
        self.assertIsNone(points[2]['point']['data']['order']['convoy'])
        read_points(points,'xiangyang')
        invented=deepcopy(points)
        invented[2]['point']['data']['order']['convoy']=0
        with self.assertRaises(ValueError):
            read_points(invented,'xiangyang')
        self.assertEqual(points[2]['world']['extension']['command_books']['factions']['shu']['used'],1)

    def test_transaction_pair(self):
        a=run_case('quiet',transaction=True,quiet=True)
        b=run_case('traced',transaction=True)
        for key in ('domain','save','rng','events','legacy','coverage','meals','calls'):
            self.assertEqual(a[key],b[key],key)
        self.assertTrue(any(e['kind']=='unit_meal_settled' for e in a['events']))

    def test_rollback_after_payment(self):
        outcome=run_case('rollback',transaction=True,rollback=True)
        self.assertTrue(outcome['failed_points'])
        self.assertFalse(outcome['events'])

    def test_mapping_is_narrow(self):
        from v3074_reader import translate
        example=dict(kind='warehouse_posting',sequence=1,posting_seq=1,commit=68,command_seq=68,
                     nested={'revision':1,'sequence':1,'ordinal':3})
        old=translate('events',example,1)
        self.assertEqual((old['sequence'],old['posting_seq'],old['command_seq']),(5174,2046,68))
        self.assertEqual(old['nested'],example['nested'])
        self.assertEqual(translate('events',old,-1),example)

    def test_selection_cannot_stand_for_formal_loading(self):
        quote=dict(kind='shadow',actual_creation='not_executed',status='feasible',chosen=[1],
                   service_route={'days':1},service_grain=23,selection_grain=7)
        march=dict(kind='transfer',officers=[1],quote={'days':1},supply={'loaded':23})
        self.assertEqual(validate_movement(quote,march)['actual_load'],23)
        march['supply']['loaded']=7
        with self.assertRaises(ValueError):
            validate_movement(quote,march)

    def test_missing_or_unsealed_history_rejected(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from v3074_reader import audit_history
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            with self.assertRaises(FileNotFoundError):
                audit_history(folder)
            (folder/'seal.json').write_text('{}')
            with self.assertRaises(ValueError):
                audit_history(folder)
