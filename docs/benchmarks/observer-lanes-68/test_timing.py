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
                    self.assertEqual(Counter(column),Counter('KKKQQQ'))
        self.assertEqual(Counter(v for _,_,_,v in b.confirm('Q')),{'KQ':4,'QK':4})

    def test_stability_trials_are_independent_balanced_sessions(self):
        plan=list(b.screen())
        self.assertEqual(len(plan),104)
        for j,t in enumerate(b.TURNS):
            for kind,orders in [('cold',['KQ','QK','QK','KQ']*3),('continuous',['KQ','QK'])]:
                self.assertEqual([r[3] for r in plan if r[:2]==(kind,t)],
                                 [o[::-1] if j%2 else o for o in orders])

    def test_sequence_checks_every_turn_and_cold_digest(self):
        end=dict(save='0'*64,view='1'*64,rng=dict(state=1,draws=17))
        ref=dict(views=[end])
        row=dict(kind='cold',turn=736,data=dict(rows=[dict(turn=736)],end=end.copy()))
        b.verify_sequence(row,ref)
        row['data']['end']['save']='f'*64
        with self.assertRaises(AssertionError):
            b.verify_sequence(row,ref)
        row.update(kind='continuous')
        row['data']['rows']=[dict(turn=i) for i in range(736,766)]
        b.verify_sequence(row,ref)
        row['data']['rows'][21]['turn']-=1
        with self.assertRaises(AssertionError):
            b.verify_sequence(row,ref)

    def test_isolated_controls_do_not_enter_selection(self):
        import isolate68
        self.assertEqual([k[3] for k in isolate68.PLAN], ['PQ','QP','QP','PQ','PQ','QP'])
        self.assertEqual(set(k[:2] for k in isolate68.PLAN), {('restore',736)})
        self.assertTrue(all('P' not in k[3] for k in [*b.screen(),*b.confirm('Q')]))
        self.assertNotEqual(isolate68.LOG, b.RAW/'sessions.jsonl')

    def test_only_missing_blocks_repeat(self):
        plan=list(b.screen())[:3]
        visits=[]
        def session(key,cycle,attempt,arm):
            visits.append((key,cycle,attempt,arm))
            failure=key==plan[0] and arm=='Q' and cycle==0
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

    def test_failed_preflight_cannot_select_a_build(self):
        def timeout(key,cycle,attempt,arm):
            before=dict(ns=0,load=17,ticks=[0]*4)
            after=dict(ns=14400*10**9,load=14,ticks=[1,0,100,0])
            return dict(kind=key[0],turn=key[1],block=key[2],arm=arm,cycle=cycle,attempt=attempt,
                        preflight=[dict(start=before,end=after)],timeout=True)
        first=next(iter(b.screen()))
        blocked=timeout(first,0,0,first[-1][0])
        with self.assertRaises(AssertionError):
            b.evaluate(iter([blocked]),{}, {})

    def test_retention_and_goal_are_separate(self):
        july=b.group_table({a:[[value]]*6 for a,value in zip('KQ',(1230,1010))})
        q={'restore':{736:july},'window':{736:dict(july,totals=july,positions={738:july})}}
        memory={'Q':{'passed':True}}
        def judge():
            return b.gates(q,'Q',memory,{})
        self.assertTrue(judge()['passed'])
        self.assertFalse(judge()['subsecond'])
        for value,goal in [(1100,False),(1099.99,True),(1000,True)]:
            july['builds']['Q']['median']=value
            self.assertEqual(judge()['milestone'],goal)
            self.assertFalse(judge()['subsecond'])
        july['builds']['Q']['median']=999
        self.assertTrue(judge()['subsecond'])
        july['changes']['Q']['wins']=4
        self.assertFalse(judge()['passed'])
        july['changes']['Q']['wins']=5
        self.assertTrue(judge()['passed'])
        july['builds']['Q']['p95']=1230
        self.assertFalse(judge()['passed'])
        july['builds']['Q']['p95']=1010
        self.assertTrue(judge()['passed'])
        for kind in ('cold','continuous'):
            q[kind]={181:{'builds':{'K':{'median':600},'Q':{'median':626}}}}
            self.assertFalse(judge()['passed'])
            q.pop(kind)
        q['window'][736]['positions'][738]={'builds':{'K':{'median':1100},'Q':{'median':1134}}}
        self.assertFalse(judge()['passed'])


if __name__=='__main__':
    main()
