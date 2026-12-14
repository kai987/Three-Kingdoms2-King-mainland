from collections import Counter
from unittest import TestCase,main
import timing as b


class Design(TestCase):
    def test_every_build_and_order_balanced(self):
        for turn in b.TURNS:
            for kind in ('restore','window'):
                order=[v for label,t,_,v in b.screen() if label==kind and t==turn]
                self.assertEqual(len(set(order)),2)
                for column in zip(*order):
                    self.assertEqual(Counter(column),Counter('EEEFFF'))
        self.assertEqual(Counter(v for _,_,_,v in b.confirm('F')),{'EF':4,'FE':4})

    def test_only_missing_blocks_repeat(self):
        plan=list(b.screen())[:3]
        visits=[]
        def session(key,cycle,attempt,arm):
            visits.append((key,cycle,attempt,arm))
            failure=key==plan[0] and arm=='F' and cycle==0
            start=dict(ns=0,load=8,ticks=[0]*4)
            end=dict(ns=2*10**9,load=8,ticks=[45,0,55,0])
            stop=dict(ns=6*10**9,load=8,ticks=[95,0,105,0])
            return dict(kind=key[0],turn=key[1],block=key[2],arm=arm,cycle=cycle,attempt=attempt,
                        preflight=[dict(start=start,end=end)],
                        host=dict(start=end,end=stop,loads=[12.1 if failure else 8]))
        records,first,accepted=b.collect(plan,session)
        self.assertEqual([r['accepted'] for r in records],[5,0,0])
        self.assertEqual(len(visits),2*(6+1+1))
        self.assertEqual(accepted[plan[0]][0]['cycle'],1)
        self.assertEqual(first[plan[0]][0]['cycle'],0)

    def test_preflight_timeout_does_not_select_on_an_incomplete_screen(self):
        def timeout(key,cycle,attempt,arm):
            before=dict(ns=0,load=17,ticks=[0]*4)
            after=dict(ns=b.TIMEOUT*10**9,load=14,ticks=[1,0,100,0])
            return dict(kind=key[0],turn=key[1],block=key[2],arm=arm,cycle=cycle,attempt=attempt,
                        preflight=[dict(start=before,end=after)],timeout=True)
        first=next(iter(b.screen()))
        blocked=timeout(first,0,0,first[-1][0])
        result=b.evaluate(iter([blocked]),{}, {})
        self.assertFalse(result['complete'])
        self.assertEqual(result['blocks'][0]['timeout'],blocked['arm'])
        self.assertIsNone(result['selected'])
        self.assertFalse(result['quiet'])

    def test_retention_and_goal_are_separate(self):
        july=b.group_table({a:[[value]]*6 for a,value in zip('EF',(1230,1010))})
        q={'restore':{736:july},'window':{736:dict(july,totals=july,positions={738:july})}}
        memory={'F':{'passed':True}}
        def judge():
            return b.gates(q,'F',memory,{})
        self.assertTrue(judge()['passed'])
        self.assertFalse(judge()['subsecond'])
        july['builds']['F']['median']=999
        self.assertTrue(judge()['subsecond'])
        july['changes']['F']['wins']=4
        self.assertFalse(judge()['passed'])
        july['changes']['F']['wins']=5
        self.assertTrue(judge()['passed'])
        july['builds']['F']['p95']=1230
        self.assertFalse(judge()['passed'])
        july['builds']['F']['p95']=1010
        self.assertTrue(judge()['passed'])
        q['window'][736]['positions'][738]={'builds':{'E':{'median':1100},'F':{'median':1134}}}
        self.assertFalse(judge()['passed'])


if __name__=='__main__':
    main()
