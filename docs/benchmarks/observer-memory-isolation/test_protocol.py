import unittest

from memory import gate, compare_observations, sample_rows


class Checks(unittest.TestCase):
    def test_exact_memory_boundaries(self):
        baseline = dict(peak=1000,heap=1000)
        self.assertTrue(gate(baseline, dict(peak=1100,heap=1200))['rss_ok'])
        self.assertTrue(gate(baseline, dict(peak=1100,heap=1200))['wasm_ok'])
        self.assertFalse(gate(baseline, dict(peak=1101,heap=1000))['rss_ok'])
        self.assertFalse(gate(baseline, dict(peak=1000,heap=1201))['wasm_ok'])

    def test_single_pair_regression_cannot_hide_behind_a_larger_control(self):
        rows=[]
        for arm in 'ABBABAAB':
            rows.append(dict(arm=arm,cold=10,ready=50,loaded=70,first=90,peak=100,end=95,
                             load_growth=20,command_growth=30,end_growth=25,median_peak=94,
                             last_ten=90,heap=70,main_js=30,worker_js=6,tracked_after_reload=12))
        self.assertTrue(compare_observations('memory',rows)['passed'])
        rows[0]['peak']=120
        rows[2]['peak']=111
        result=compare_observations('memory',rows)
        self.assertTrue(result['overall']['rss_ok'])
        self.assertFalse(result['comparisons'][1]['rss_ok'])
        self.assertFalse(result['passed'])
        with self.assertRaises(ValueError):
            compare_observations('memory',rows[:-1])

    def test_simultaneous_peaks_and_order(self):
        labels=['cold','ready','restored','command-1','command-1','turn-1',
                'reload-1','reload-2','reload-3','other-scenario','restored-original']
        def sample(index,label):
            a,b=(4,50) if index==4 else (30,10)
            return dict(label=label,ms=index,bytes=a+b,byType=dict(
                        browser=dict(bytes=a,count=1),renderer=dict(bytes=b,count=2)))
        rows=[sample(i,k) for i,k in enumerate(labels)]
        peak=sample_rows(rows,1)['command-1']
        self.assertEqual(peak['bytes'],54)
        self.assertEqual(peak['byType']['browser']['bytes'],4)
        with self.assertRaises(ValueError):
            sample_rows(rows[:2]+rows[3:],1)
        rows[4]['bytes']=80
        with self.assertRaises(ValueError):
            sample_rows(rows,1)


if __name__ == '__main__':
    unittest.main()
