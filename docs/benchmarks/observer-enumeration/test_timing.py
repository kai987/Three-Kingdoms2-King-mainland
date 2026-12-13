from collections import Counter
from unittest import TestCase,main
import timing as b


class Design(TestCase):
    def test_every_build_and_order_balanced(self):
        for turn in b.TURNS:
            for kind in ('restore','window'):
                order=[v for label,t,_,v in b.screen() if label==kind and t==turn]
                self.assertEqual(len(set(order)),6)
                for column in zip(*order):
                    self.assertEqual(Counter(column),Counter('AADDEE'))
        self.assertEqual(Counter(v for _,_,_,v in b.confirm('E')),{'AE':4,'EA':4})

    def test_only_missing_blocks_repeat(self):
        plan=list(b.screen())[:3]
        visits=[]
        def session(key,cycle,attempt,arm):
            visits.append((key,cycle,attempt,arm))
            failure=key==plan[0] and arm=='D' and cycle==0
            start=dict(ns=0,load=8,ticks=[0]*4)
            end=dict(ns=2*10**9,load=8,ticks=[45,0,55,0])
            stop=dict(ns=6*10**9,load=8,ticks=[95,0,105,0])
            return dict(kind=key[0],turn=key[1],block=key[2],arm=arm,cycle=cycle,attempt=attempt,
                        preflight=[dict(start=start,end=end)],
                        host=dict(start=end,end=stop,loads=[12.1 if failure else 8]))
        records,first,accepted=b.collect(plan,session)
        self.assertEqual([r['accepted'] for r in records],[5,0,0])
        self.assertEqual(len(visits),3*(6+1+1))
        self.assertEqual(accepted[plan[0]][0]['cycle'],1)
        self.assertEqual(first[plan[0]][0]['cycle'],0)

    def test_joint_and_incremental_requirements(self):
        july=b.group_table({a:[[value]]*6 for a,value in zip('ADE',(1340,1260,1210))})
        q={'restore':{736:july},'window':{736:dict(july,totals=july,positions={738:july})}}
        memory={k:{'passed':True} for k in 'ADE'}
        profile={'D':{'enumeration_ms':460},'E':{'enumeration_ms':455}}
        ok=lambda arm='E':b.gates(q,arm,memory,profile)['passed']
        self.assertTrue(ok())
        profile['E']['enumeration_ms']=460
        self.assertFalse(ok())
        self.assertTrue(ok('D'))
        profile['E']['enumeration_ms']=450
        july['incremental']['wins']=3
        self.assertFalse(ok())
        july['incremental']['wins']=4
        self.assertTrue(ok())
        july['builds']['E']['p95']=1340
        self.assertFalse(ok())
        july['builds']['E']['p95']=1295
        self.assertTrue(ok())
        q['window'][736]['positions'][738]={'builds':{'A':{'median':1100},'E':{'median':1134}}}
        self.assertFalse(ok())


if __name__=='__main__':
    main()
