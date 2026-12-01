"""Small accounting examples; the actual economic study uses natural events."""
from unittest import TestCase
from v3081_analysis import assess_overlap


class OverlapTests(TestCase):
    def setUp(self):
        base=dict(owner='shu',city='badong',bills={20},turn=1,original=20)
        self.orders=[dict(base,id='w1',channel='wharf',ordered=1,receipt_seq=5,received=100),
                     dict(base,id='c1',channel='granary',ordered=2,receipt_seq=6,received=60)]
        self.stocks={'badong':[(5,'grain',100),(6,'grain',160),(8,'grain',60)]}
        self.meals={('shu','badong',20):dict(seq=9,missing=0)}

    def outcome(self):
        return assess_overlap(self.orders,self.stocks,self.meals)

    def test_full_duplicate_requires_actual_earlier_coverage(self):
        row,=self.outcome()
        self.assertEqual((row['confirmed'],row['removable_grain']),(1,60))
        self.orders[0]['received']=40
        self.assertEqual(self.outcome()[0]['status'],'partial_prior_coverage')

    def test_followup_and_unsettled_shipments_are_not_proofs(self):
        self.stocks['badong'][-1]=(8,'grain',30)
        self.assertEqual(self.outcome()[0]['status'],'additional_grain_used')
        self.orders[0]['receipt_seq']=10
        self.assertEqual(self.outcome()[0]['status'],'no_two_timely_receipts')
        del self.orders[1]['receipt_seq']
        self.assertEqual(self.outcome()[0]['status'],'open_or_without_city_receipt')

    def test_owner_change_and_missing_meal_bar_credit(self):
        self.stocks['badong'].insert(1,(6,'ownership','wu'))
        self.assertEqual(self.outcome()[0]['confirmed'],0)
        self.meals['shu','badong',20]['missing']=1
        self.assertEqual(self.outcome()[0]['status'],'actual_meal_unpaid')

    def test_multiple_orders_do_not_reuse_the_same_slack(self):
        self.orders.append(dict(self.orders[1],id='c2',ordered=3,receipt_seq=7,received=20))
        self.stocks['badong'].insert(2,(7,'grain',180))
        self.assertEqual(sum(r['confirmed'] for r in self.outcome()),1)

    def test_different_installments_are_not_duplicate_orders(self):
        self.orders[0]['bills']={30}
        self.assertEqual(self.outcome(),[])
