"""Counterbalanced, sequential public turns. All completed sessions are immutable."""
from pathlib import Path
from statistics import mean,median
import json
import math
import subprocess
import sys

from verify import RAW, TURNS, INPUTS, read, compare

SEQUENCES={'screen':'ABLP PLBA LPAB BAPL','confirm':'PLBA ABLP BAPL LPAB ABLP PLBA LPAB BAPL'}
ORDERS=('ABLP','BLPA','LPAB','PABL')
DRIVER=RAW.parent.parent/'observer-pymalloc/window.mjs'
URLS={k:f'http://127.0.0.1:{18701+i}/' for i,k in enumerate('ABLP')}


def describe(sessions):
    values=sorted(t for s in sessions for t in s)
    return dict(n=len(values),median=median(values),mean=mean(values),p95=values[math.ceil(.95*len(values))-1],
                maximum=max(values),sessions=list(map(median,sessions)))


def gate(stage,arms):
    seq=SEQUENCES[stage].split()
    groups={arm:[] for arm in arms}
    assert len(list(RAW.glob(stage+'-*-*.json')))==len(seq)*len(arms)
    for i,order in enumerate(seq,1):
        for arm in order:
            if arm not in arms:
                continue
            record=read(f'{stage}-{i}-{arm}')
            ref=read(f'736-{arm}')
            assert record['browser']==ref['browser'] and record['input']==INPUTS['736']
            assert len(record['samples'])==3
            assert all(r['turn']==736 and r['checksum']==ref['views'][0]['save'] for r in record['samples'])
            groups[arm].append([r['ms'] for r in record['samples']])
    stats={k:describe(s) for k,s in groups.items()}
    decisions={}
    a,b=stats['A'],stats['B']
    for arm in arms[2:]:
        c=stats[arm]
        wins=sum(x>y for x,y in zip(a['sessions'],c['sessions']))
        checks=dict(median=c['median']<=a['median']*.95,mean=c['mean']<a['mean'],wins=wins>=len(seq)*.75,
                    p95=c['p95']<=a['p95']*1.05,maximum=c['maximum']<=a['maximum']*1.10)
        if stage=='confirm':
            checks['beats_rebuild']=c['median']<b['median']
        decisions[arm]=dict(checks=checks, wins=wins,passed=all(checks.values()),
                            saving={k:100*(1-c['median']/stats[k]['median']) for k in 'AB'})
    return dict(stats=stats,decisions=decisions)


def windows():
    results={}
    assert len(list(RAW.glob('window-*-*-*.json')))==32
    for turn,order in zip(TURNS,ORDERS):
        groups={k:[] for k in 'ABLP'}
        ref=read(f'{turn}-A')
        for i,arm in enumerate(order+order[::-1],1):
            session=read(f'window-{turn}-{i}-{arm}')
            assert ref['input']==session['input'] and ref['browser']==session['browser']
            for obs,x in zip(session['rows'],ref['views'],strict=True):
                assert all(obs[k]==x[k] for k in ('turn','view','save'))
                groups[arm].append(obs['ms'])
        m={k:median(v) for k,v in groups.items()}
        results[turn]=dict(medians=m, saving={arm:{k:100*(1-m[arm]/m[k]) for k in 'AB'} for arm in 'LP'},
                           passed={k:m[k]<=m['A']+max(25,.03*m['A']) for k in 'LP'})
    return results


def session(name,script,*args):
    file=RAW/(name+'.json')
    if file.exists():
        raise FileExistsError(name)
    print(name,flush=True)
    raw=subprocess.check_output(['node',script,*args])
    file.write_bytes(raw)
    json.loads(raw)


def remaining(screen):
    return 'AB'+''.join(k for k in 'LP' if screen['decisions'][k]['passed'])


if __name__=='__main__':
    print(compare(),flush=True)
    base=Path(sys.argv[1])
    for t,order in zip(TURNS,ORDERS):
        save=base/'735.json' if t==736 else base/'inputs'/f'{t-1:03}.json'
        for i,arm in enumerate(order+order[::-1],1):
            session(f'window-{t}-{i}-{arm}',DRIVER,URLS[arm],save)
    print(windows(),flush=True)
    arms='ABLP'
    for stage,sequence in SEQUENCES.items():
        for i,order in enumerate(sequence.split(),1):
            for arm in order:
                if arm in arms:
                    session(f'{stage}-{i}-{arm}','tools/browser-tests/measure-saved-turn.mjs',URLS[arm],base/'735.json','3')
        result=gate(stage,arms)
        print(result,flush=True)
        if stage=='screen':
            arms=remaining(result)
            if arms=='AB':
                break
