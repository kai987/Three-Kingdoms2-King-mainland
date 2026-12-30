"""Synthetic identity boundaries; release results use actual campaign receipts."""
from collections import defaultdict
from unittest import TestCase
from v3084_compare import decompose, first_gap, identity


class Arm:
    def __init__(self,rows):
        self.force=defaultdict(list)
        self.rows=rows
        for r in rows:
            self.force[identity(r)].append(r)
    def daily(self,t,k):
        return sum(r[k] for r in self.rows if r['tick']==t)
    def total(self,k,start,end):
        return sum(r[k] for r in self.rows if start<=r['tick']<=end)


def meal(ident, turn, tick, loss, *, status='outbound'):
    return dict(formation=['wu',turn,'qiao','henan','transfer',['8']],unit_id=ident,
                tick=tick,losses=loss,journey=0,status=status,crew=['8'],route=['qiao','henan'])


class MarchMealTests(TestCase):
    def test_local_id_reuse_does_not_pair_different_departures(self):
        a,b=Arm([meal(1,2,31,5)]),Arm([meal(1,3,31,8)])
        self.assertEqual(decompose(a,b,1,40)['single_arm_formation'],3)
        self.assertEqual(first_gap(a,b,1,40,'losses'),31)

    def test_equal_orders_different_ids_and_active_days(self):
        a=Arm([meal(1,2,30,1),meal(1,2,31,5)])
        b=Arm([meal(8,2,31,7),meal(8,2,32,3,status='returning')])
        result=decompose(a,b,1,40)
        self.assertEqual((result['matched_route_day'],result['different_active_days']),(2,2))
        self.assertIsNone(first_gap(a,b,1,20,'losses'))

    def test_changed_journey_and_ambiguous_identity(self):
        a=Arm([meal(2,2,31,5)])
        b=Arm([meal(9,2,31,7,status='returning')])
        self.assertEqual(decompose(a,b,1,40)['changed_journey'],2)
        c=Arm(b.rows+[meal(10,2,31,1)])
        self.assertEqual(decompose(a,c,1,40)['ambiguous'],3)

    def test_same_route_with_captured_or_different_node(self):
        first=meal(1,2,31,0)
        second=meal(2,2,31,100)
        first.update(current_city='qiao',city_owner='wu')
        second.update(current_city='qiao',city_owner='wei')
        self.assertEqual(decompose(Arm([first]),Arm([second]),1,40)['changed_node_owner'],100)
        second['current_city']='henan'
        self.assertEqual(decompose(Arm([first]),Arm([second]),1,40)['changed_location'],100)
