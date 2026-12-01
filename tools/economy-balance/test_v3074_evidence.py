"""Non-calendar evidence checks and bounded synthetic transaction validation."""
import sys
from unittest import TestCase
from common import TOOL_ROOT
sys.path.insert(0,str(TOOL_ROOT/'tests'))
from test_remake_personnel_competition import run_case


class CompetitionEvidenceTests(TestCase):
    def test_enough_people(self):
        four=run_case('buy4',people=4)
        before=four['snapshots'][0]['shadow']['result']
        self.assertEqual((before['departure_room'],before['slots']),(2,1))

    def test_failed_shipping(self):
        failed=run_case('dispatch-error',fail=True)
        points=failed['snapshots']
        s0,s1,s2=[p['world']['cities']['xiangyang'] for p in points[:3]]
        order=points[0]['point']['data']['order']
        self.assertEqual((s0['gold']-s2['gold'],s2['grain']-s0['grain']),(order['gold'],order['cargo']))
        self.assertEqual(s1,s2)
        self.assertIsNone(points[2]['point']['data']['order']['convoy'])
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
