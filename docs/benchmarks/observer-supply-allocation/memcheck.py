"""Recreate the complete 100-turn memory comparison from per-process samples."""
import json
from collections import defaultdict

from study import RAW, read as load
from schedule import analyze as timing
import compare
import analyze
compare.RAW = analyze.RAW = RAW


def read(name):
    return load(name, RAW)


def audit(arm):
    reference=read('736-'+arm)
    trace=read('memory-'+arm)
    assert trace['device']=='desktop' and trace['browser']==reference['browser']
    rows=trace['snapshots']
    labels=['ready','restored'] + [f'turn-{i}' for i in range(1,101)]
    labels += ['reload-1','reload-2','reload-3','other-scenario','restored-original']
    assert [s['label'] for s in rows]==labels
    assert [s['turn'] for s in rows[1:102]]==list(range(736,837))
    assert [s['turn'] for s in rows[-5:]]==[836,836,836,1,836]
    samples=defaultdict(list)
    for sample in trace['processSamples']:
        assert sum(r['bytes'] for r in sample['byType'].values())==sample['bytes']>0
        samples[sample['label']].append(sample['bytes'])
    assert all(samples[r['label']]==[r['rss']] for r in rows)
    assert samples['cold']==[trace['coldRss']]
    assert [max(samples[f'command-{i}']) for i in range(1,101)]==trace['peaks']
    result=analyze.memory(arm)
    result.update(samples=len(trace['processSamples']),ready_rss=rows[0]['rss'],
                  all_samples_peak=max(max(s) for s in samples.values()))
    return result


def results():
    results = timing()
    assert results['latency_passed']
    a,b = audit('A'),audit(results['selected'])
    assert a['turns']==b['turns']==100 and a['checksum']==b['checksum']
    rss=b['peak_rss_bytes']/a['peak_rss_bytes']
    capacity=b['high_water_capacity']/a['high_water_capacity']
    return dict(A=a,selected=results["selected"],candidate=b,rss_ratio=rss,wasm_ratio=capacity,passed=rss<=1.10 and capacity<=1.20)


if __name__=='__main__':
    print(json.dumps(results(),indent=2))
