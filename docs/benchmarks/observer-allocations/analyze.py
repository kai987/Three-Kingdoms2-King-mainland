"""Check raw browser outputs and recompute the two independent timing gates."""
import json
from pathlib import Path
import runpy
from statistics import median

from compare import HERE, INPUTS, RAW, TURNS, compare, read, allocations

evaluate = runpy.run_path(str(HERE.parent/'observer-prepared-cargo-evaluation/recompute.py'))['evaluate']


def windows():
    results = {}
    records = [json.loads(line) for line in (RAW/'windows.jsonl').read_text().splitlines()]
    assert len(records) == 16
    for index, turn in enumerate(TURNS):
        data = {'control': [], 'candidate': []}
        reference = read(f'{turn}-A')
        for j, record in enumerate(records[index*4:index*4+4]):
            assert record['input'] == INPUTS[str(turn)] and record['browser'] == reference['browser']
            assert record['block'] == j//2
            expected = 'candidate' if (index+j//2+j%2)%2 == 0 else 'control'
            assert record['build'] == expected
            for observed, receipt in zip(record['rows'], reference['views'], strict=True):
                assert all(observed[k] == receipt[k] for k in ('turn','save','view'))
                data[expected].append(observed['ms'])
        a,b = map(median, data.values())
        results[turn] = dict(control=a, candidate=b, saved_percent=100*(1-b/a),
                             passed=b <= a + max(25,0.03*a))
    return results


def gates():
    stages = {}
    ref = read('736-A')
    for stage in ('screen','confirm'):
        result = evaluate(RAW,stage)
        assert result == read(stage)
        for file in RAW.glob(stage+'-*-*.json'):
            session = read(file.stem)
            assert session['browser'] == ref['browser'] and session['input'] == ref['input']
            assert all(row['turn']==736 and row['checksum']==ref['views'][0]['save'] for row in session['samples'])
        stages[stage] = result
        if not result['passed']:
            break
    return stages


def memory(arm):
    trace = read('memory-'+arm)
    snapshots = trace['snapshots']
    assert trace['checksum'] == read('memory-A')['checksum']
    assert all(r['buffers'][2]==0 for r in snapshots)
    assert snapshots[-1]['label']=='restored-original'
    assert len(trace['peaks']) == len(read('memory-A')['peaks'])
    return dict(turns=len(trace['peaks']), peak_rss_bytes=max(trace['peaks']),
                high_water_capacity=max(r['heap'] for r in snapshots),
                last_capacity=snapshots[-1]['heap'], peak_js_main=max(r['jsMainUsed'] for r in snapshots),
                peak_js_worker=max(r['jsWorkerUsed'] for r in snapshots), checksum=trace['checksum'])


def summary():
    counts = compare()
    groups = windows()
    stages = gates()
    runtime = {}
    for arm in 'AB':
        trials = [read(f'{t}-{arm}') for t in TURNS]
        runtime[arm] = dict(ready_ms=median(t['ready_ms'] for t in trials),
                            boot_capacity=[t['boot']['capacity'] for t in trials],
                            five_turn_capacity=[t['end']['capacity'] for t in trials])
        for device in ('desktop','touch'):
            recovery = read(f'recovery-{device}-{arm}')
            assert recovery['restart_checksum']==trials[-1]['views'][1]['save']
            assert len(recovery['results'])==4
            for row in recovery['results']:
                assert row['checksum']==trials[-1]['views'][0]['save']
                assert row['commands']==1 and row['fullReads']==int(row['failure']!='control')
        runtime[arm]['memory'] = memory(arm)
    a, b = [runtime[arm]['memory'] for arm in 'AB']
    timing = all(w['passed'] for w in groups.values()) and stages.get('confirm',{}).get('passed',False)
    assert a['turns'] == b['turns'] == (100 if timing else 20)
    memory_passed = (a['turns'] == 100 and b['peak_rss_bytes'] <= 1.1*a['peak_rss_bytes']
                     and b['high_water_capacity'] <= 1.2*a['high_water_capacity'])
    return dict(counts=counts, allocations=allocations(), windows=groups, stages=stages,
                runtime=runtime, timing_passed=timing, memory_passed=memory_passed,
                qualified=timing and memory_passed)


if __name__=='__main__':
    print(json.dumps(summary(),indent=2))
