"""Synthetic boundary tests for the acceptance logic. No browser measurements."""
from collections import Counter
from unittest import TestCase, main
import blocks as b


def counters(idle,load):
    return dict(start=dict(ns=0,ticks=[0]*4,load=load),
                end=dict(ns=2_000_000_000,ticks=[100-idle,0,idle,0],load=load))


def session(kind,t,i,order,attempt,occupied=None):
    for arm in order:
        pre=counters(50,8)
        yield dict(kind=kind,turn=t,block=i,arm=arm,attempt=attempt,preflight=[pre],
                   host=dict(start=pre['end'],end=dict(ns=5_000_000_000,ticks=[100,0,100,0],load=8),
                             loads=[14 if arm==occupied else 8]))


class Controls(TestCase):
    def test_order_and_carryover_balance(self):
        self.assertEqual(len(list(b.screen())),48)
        for turn in b.TURNS:
            for kind,n in [('restore',8),('window',4)]:
                orders=[order for k,t,i,order in b.screen() if (kind,turn)==(k,t)]
                self.assertEqual(len(orders),n)
                for column in zip(*orders):
                    self.assertEqual(Counter(column),Counter(b.ARMS*(n//4)))
                pairs=Counter(x+y for order in orders for x,y in zip(order,order[1:]))
                self.assertEqual(len(pairs),12)
                self.assertEqual(set(pairs.values()),{n//4})
        self.assertEqual(Counter(x[3] for x in b.confirm('D')),{'AD':4,'DA':4})

    def test_quiet_limits_and_matching(self):
        self.assertTrue(b.ready(counters(40,10)))
        self.assertFalse(b.ready(counters(39,8)))
        self.assertFalse(b.ready(counters(50,10.1)))
        hosts=[counters(25,12),counters(33,9)]
        self.assertTrue(b.matched(hosts))
        for other in (counters(24,12),counters(34,9),counters(25,8.9),counters(25,12.1)):
            self.assertFalse(b.matched(hosts+[other]))

    def test_fail_one_arm_rerun_all(self):
        plan=list(b.screen())[:1]
        stream=iter([*session(*plan[0],0,'B'),*session(*plan[0],1)])
        first,accepted,blocks=b.extract(stream,plan)
        self.assertEqual({s['attempt'] for s in first},{0})
        self.assertEqual([s['attempt'] for s in accepted],[1]*4)
        self.assertEqual(blocks[0]['accepted'],1)
        self.assertIsNone(next(stream,None))

    def test_interaction(self):
        samples={a:b.distribution([[value],[value+1]]) for a,value in zip('ABCD',[1400,1340,1380,1330])}
        result=b.differences(samples)
        self.assertEqual(result['interaction']['blocks'],[10,10])
        self.assertEqual(result['changes']['D']['wins'],2)

    def test_tail_and_window_regression_block_selection(self):
        pair=b.differences({a:b.distribution([[value]]*8) for a,value in zip('AD',[1400,1220])})
        check={'restore':{736:pair},'window':{736:dict(pair,totals=pair,positions={738:pair})}}
        mem={'D':dict(passed=True)}
        ok=lambda:b.gates(check,'D',mem)['passed']
        self.assertTrue(ok())
        pair['builds']['D']['p95']=1400
        self.assertFalse(ok())
        pair['builds']['D']['p95']=1350
        pair['changes']['D']['wins']=5
        self.assertFalse(ok())
        pair['changes']['D']['wins']=6
        self.assertTrue(ok())
        mem['D']['passed']=False
        self.assertFalse(ok())
        mem['D']['passed']=True
        check['window'][736]['positions'][738]={'builds':{'A':{'median':1200},'D':{'median':1237}}}
        self.assertFalse(ok())


if __name__=='__main__':
    main()
