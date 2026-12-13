"""Tests for the study harness, using boundary conditions and no live latency inputs."""
import itertools
import unittest
from unittest.mock import patch

import analysis as a


def counter(start, idle, load=8):
    return dict(ns=start,ticks=[100-idle,0,idle,0],load=load)


def interval(idle=50, load=8):
    return dict(start=dict(ns=0,ticks=[0,0,0,0],load=8),
                end=counter(2_000_000_000,idle,load))


class Gates(unittest.TestCase):
    def test_design(self):
        expected = set(itertools.permutations(a.ARMS,2))
        for t in a.TURNS:
            orders = [s for k,turn,i,s in a.screen_plan() if turn==t and k=='restore']
            self.assertEqual(len(orders),4)
            self.assertEqual(set(pair for s in orders for pair in zip(s,s[1:])),expected)
            self.assertTrue(all(set(column)==set(a.ARMS) for column in zip(*orders)))
            one,two = [s for k,turn,i,s in a.screen_plan() if turn==t and k=='window']
            self.assertEqual(one[::-1],two)

    def test_guard(self):
        self.assertTrue(a.ready(interval(40,10)))
        self.assertFalse(a.ready(interval(39,10)))
        self.assertFalse(a.ready(interval(80,10.01)))
        self.assertTrue(a.qualified(interval(25,12)))
        self.assertFalse(a.qualified(interval(24,12)))
        self.assertFalse(a.qualified(dict(interval(),loads=[12.01])))

    @patch('analysis.verify_sample')
    def test_only_a_whole_block_can_be_repeated(self,verify):
        plan = [next(a.screen_plan())]
        kind,t,i,order = plan[0]
        sessions = []
        for trial in range(2):
            for arm in order:
                pre = interval()
                host = dict(start=pre['end'],end=dict(ns=3_000_000_000,ticks=[100,0,100,0],load=8))
                sessions.append(dict(kind=kind,turn=t,block=i,attempt=trial,arm=arm,
                                     host=host,preflight=[pre]))
        sessions[2]['host']['loads']=[13]
        kept,dropped,reason = a.extract(iter(sessions),plan)
        self.assertEqual(verify.call_count,8)
        self.assertIsNone(reason)
        self.assertEqual((kept,dropped),(sessions[4:],sessions[:4]))
        sessions[-1]['host']['loads']=[13]
        kept,dropped,reason = a.extract(iter(sessions),plan)
        self.assertTrue(reason)
        self.assertEqual((kept,dropped),([],sessions))

    def test_faster_median_does_not_override_tail(self):
        control = a.distribution([[1400]*3]*4)
        equal_tail = a.distribution([[1200,1200,1400]]*4)
        self.assertFalse(a.july(control,equal_tail)['passed'])
        self.assertTrue(a.july(control,a.distribution([[1300]*3]*4))['passed'])
        self.assertFalse(a.july(control,a.distribution([[1351]*3]*4))['passed'])


if __name__=='__main__':
    unittest.main()
