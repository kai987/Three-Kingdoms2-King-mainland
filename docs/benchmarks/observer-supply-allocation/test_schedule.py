"""Check the balanced design and stopping rules without any measured times."""
from unittest import TestCase, main
from unittest.mock import patch
from collections import Counter
import schedule as s


def host(idle=40, load=9):
    return dict(start=dict(ns=0,ticks=[0]*4,load=9),
                end=dict(ns=2_000_000_000,ticks=[100-idle,0,idle,0],load=load))


class Design(TestCase):
    def test_restore_and_window_positions(self):
        for t in s.TURNS:
            for phase,n in (('restore',6),('window',3)):
                orders = [r[3] for r in s.plan() if r[:2]==(phase,t)]
                self.assertEqual(len(set(orders)),n)
                for position in zip(*orders):
                    self.assertEqual(Counter(position),Counter(s.ARMS*(n//3)))

    def test_load_criteria(self):
        self.assertTrue(s.ready(host(40,10)))
        self.assertFalse(s.ready(host(39,10)))
        self.assertFalse(s.ready(host(41,10.01)))
        self.assertTrue(s.qualified(host(25,12)))
        self.assertFalse(s.qualified(host(24,11)))
        self.assertFalse(s.qualified(dict(host(50,8),loads=[12.01])))

    def test_matched_comparison_never_accepts_unbalanced_background_work(self):
        from matched import precheck, match
        self.assertTrue(precheck(host(25,12)))
        self.assertFalse(precheck(host(24,8)))
        self.assertTrue(match([host(14,10),host(20,11),host(17,12)]))
        self.assertFalse(match([host(14,10),host(21,11),host(17,12)]))
        self.assertFalse(match([host(15,9),host(18,12),host(17,11)]))
        self.assertFalse(match([host(11,10),host(15,11),host(14,11)]))
        self.assertFalse(match([host(26,13),host(25,14),host(23,14.1)]))

    def test_retry_whole_block_only_and_continue(self):
        schedule = list(s.plan())[0:8:4]
        samples = []
        for kind,t,i,order in schedule:
            for attempt in range(s.ATTEMPTS if i==0 else 2):
                for arm in order:
                    pre = host()
                    h = dict(start=pre['end'],end=dict(ns=4_000_000_000,ticks=[120,0,80,0],load=9),
                             loads=[13 if arm=='R' and (not i or not attempt) else 10])
                    samples.append(dict(kind=kind,turn=t,block=i,arm=arm,attempt=attempt,host=h,preflight=[pre]))
        first,kept,blocks = s.extract(iter(samples),schedule)
        self.assertEqual(len(first),6)
        self.assertEqual(kept,samples[-3:])
        self.assertEqual([b['accepted'] for b in blocks],[None,1])

    def test_no_qualification_on_incomplete_blocks(self):
        with patch.object(s, 'extract', return_value=([],[],[dict(accepted=None)])):
            self.assertFalse(s.summarize(iter(()))['decision']['passed'])

    def test_a_good_median_cannot_override_the_tail_or_route_control(self):
        a = dict(median=1450,mean=1450,p95=1500)
        c = dict(median=1290,mean=1290,p95=1500)
        info = dict(restore={736:dict(builds=dict(A=a,C=c,R=a),changes={'CA':dict(wins=5)})})
        self.assertFalse(s.gate(info,False)['passed'])
        c['p95']=1470
        self.assertTrue(s.gate(info,False)['passed'])
        info['restore'][736]['builds']['R']=dict(median=1280)
        self.assertFalse(s.gate(info,False)['passed'])


if __name__=='__main__':
    main()
