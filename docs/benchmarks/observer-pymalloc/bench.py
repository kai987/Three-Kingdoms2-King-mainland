"""Use one Chromium process at a time, preserving every completed observation."""
from pathlib import Path
from statistics import mean,median
import json
import math
import subprocess
import sys

from verify import RAW, TURNS, INPUTS, read, compare

SEQUENCES={'screen':'ABC CBA CAB BAC','confirm':'CBA ABC BAC CAB ABC CBA CAB BAC'}
WINDOWS=('ABCCBA','BCAACB','CABBAC','ABCCBA')


def describe(sessions):
    values=sorted(t for s in sessions for t in s)
    return dict(n=len(values),median=median(values),mean=mean(values),p95=values[math.ceil(.95*len(values))-1],
                maximum=max(values),sessions=list(map(median,sessions)))


def gate(stage):
    seq=SEQUENCES[stage].split()
    groups={arm:[] for arm in 'ABC'}
    for i,triplet in enumerate(seq):
        for arm in triplet:
            record=read(f'{stage}-{i+1}-{arm}')
            ref=read(f'736-{arm}')
            assert record['browser']==ref['browser'] and record['input']==INPUTS['736']
            assert len(record['samples'])==3
            assert all(r['turn']==736 and r['checksum']==ref['views'][0]['save'] for r in record['samples'])
            groups[arm].append([r['ms'] for r in record['samples']])
    stats={k:describe(s) for k,s in groups.items()}
    a,c=stats['A'],stats['C']
    wins=sum(x>y for x,y in zip(a['sessions'],c['sessions']))
    passed=(c['median']<=a['median']*.95 and c['mean']<a['mean'] and wins>=len(seq)*.75
            and c['p95']<=a['p95']*1.05 and c['maximum']<=a['maximum']*1.10)
    return dict(stats=stats,wins=wins,passed=passed,percent_saved={k:100*(1-c['median']/stats[k]['median']) for k in 'AB'})


def windows():
    results={}
    for turn,order in zip(TURNS,WINDOWS):
        groups={k:[] for k in 'ABC'}
        ref=read(f'{turn}-A')
        for i,arm in enumerate(order,1):
            session=read(f'window-{turn}-{i}-{arm}')
            assert ref['input']==session['input'] and ref['browser']==session['browser']
            for obs,x in zip(session['rows'],ref['views'],strict=True):
                assert all(obs[k]==x[k] for k in ('turn','view','save'))
                groups[arm].append(obs['ms'])
        m={k:median(v) for k,v in groups.items()}
        results[turn]=dict(medians=m,percent_saved={k:100*(1-m['C']/m[k]) for k in 'AB'},
                           passed=m['C']<=m['A']+max(25,.03*m['A']))
    return results


def session(name,script,*args):
    file=RAW/(name+'.json')
    if file.exists():
        raise FileExistsError(name)
    print(name,flush=True)
    raw=subprocess.check_output(['node',script,*args])
    file.write_bytes(raw)
    json.loads(raw)


if __name__=='__main__':
    print(compare(),flush=True)
    base=Path(sys.argv[1])
    urls=dict(zip('ABC',sys.argv[2:],strict=True))
    for t,seq in zip(TURNS,WINDOWS):
        save=base/'735.json' if t==736 else base/'inputs'/f'{t-1:03}.json'
        for i,arm in enumerate(seq,1):
            session(f'window-{t}-{i}-{arm}',RAW.parent/'window.mjs',urls[arm],save)
    print(windows(),flush=True)
    for stage,sequence in SEQUENCES.items():
        for i,triplet in enumerate(sequence.split(),1):
            for arm in triplet:
                session(f'{stage}-{i}-{arm}','tools/browser-tests/measure-saved-turn.mjs',urls[arm],base/'735.json','3')
        result=gate(stage)
        print(result,flush=True)
        if not result['passed']:
            break
