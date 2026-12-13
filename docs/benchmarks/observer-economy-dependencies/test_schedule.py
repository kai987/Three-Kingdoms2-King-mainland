"""Check the balanced design and stopping rules without any measured times."""
from unittest import TestCase, main
from collections import Counter
import schedule as s


def host(idle=40, load=9):
    return dict(start=dict(ns=0,ticks=[0]*4,load=9),
                end=dict(ns=2_000_000_000,ticks=[100-idle,0,idle,0],load=load))


class Design(TestCase):
    def test_restore_and_window_positions(self):
        for t in s.TURNS:
            for phase,n in (('restore',6),('window',4)):
                orders = [r[3] for r in s.plan() if r[:2]==(phase,t)]
                self.assertEqual(len(orders),n)
                for position in zip(*orders):
                    self.assertEqual(Counter(position),Counter(s.ARMS*(n//2)))

    def test_load_criteria(self):
        self.assertTrue(s.ready(host(40,10)))
        self.assertFalse(s.ready(host(39,10)))
        self.assertFalse(s.ready(host(41,10.01)))
        self.assertTrue(s.qualified(host(25,12)))
        self.assertFalse(s.qualified(host(24,11)))
        self.assertFalse(s.qualified(dict(host(50,8),loads=[12.01])))

    def test_matched_comparison_never_accepts_unbalanced_background_work(self):
        from schedule import precheck, match
        self.assertTrue(precheck(host(25,12)))
        self.assertFalse(precheck(host(24,8)))
        self.assertTrue(match([host(14,10),host(20,11),host(17,12)]))
        self.assertFalse(match([host(14,10),host(21,11),host(17,12)]))
        self.assertFalse(match([host(15,9),host(18,12),host(17,11)]))
        self.assertFalse(match([host(11,10),host(15,11),host(14,11)]))
        self.assertFalse(match([host(26,13),host(25,14),host(23,14.1)]))

    def test_exhausted_block_cannot_pass_or_prevent_collection(self):
        schedule = list(s.plan())[0:8:4]
        samples = []
        for kind,t,i,order in schedule:
            for attempt in range(s.ATTEMPTS if i==0 else 2):
                for arm in order:
                    pre = host()
                    ticks = [140,0,60,0] if i and attempt else [159,0,41,0]
                    h = dict(start=pre['end'],end=dict(ns=4_000_000_000,ticks=ticks,load=10),loads=[10])
                    samples.append(dict(kind=kind,turn=t,block=i,arm=arm,attempt=attempt,preflight=[pre],host=h))
        first,matched,quiet,blocks = s.extract(iter(samples),schedule)
        self.assertEqual([len(first),len(matched),len(quiet)],[4,2,0])
        self.assertEqual([b['accepted'] for b in blocks],[None,1])

    def test_each_quiet_order_is_required(self):
        blocks = [dict(kind=k,turn=t,order=o,accepted=0,quiet=True) for k,t,_,o in s.plan()]
        for block in blocks[:8]:
            block['quiet'] = False
        self.assertTrue(s.balanced(blocks,False))
        blocks[8]['quiet'] = False
        self.assertFalse(s.balanced(blocks,False))
        blocks[8]['quiet'] = True
        blocks[0]['accepted'] = None
        self.assertFalse(s.balanced(blocks,False))

    def test_july_tail_win_rate_and_other_checkpoints(self):
        a = dict(median=1450,mean=1450,p95=1500,blocks=[1450]*6)
        c = dict(median=1290,mean=1290,p95=1500)
        wins = dict(wins=5)
        info = dict(restore={736:dict(builds=dict(A=a,B=c),changes={'BA':wins})})
        self.assertFalse(s.gate(info,False)['passed'])
        c['p95']=1470
        self.assertTrue(s.gate(info,False)['passed'])
        wins['wins']=4
        self.assertFalse(s.gate(info,False)['passed'])
        wins['wins']=5
        info['window']={1:dict(builds=dict(A=dict(median=100),B=dict(median=126)))}
        self.assertFalse(s.gate(info,False)['passed'])


if __name__=='__main__':
    main()
