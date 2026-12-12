"""Derived readouts only. Gate logic stays in memory.py and the historical latency evaluator."""
from pathlib import Path
from statistics import median
import json
from verify import HERE, RAW, read, require


def components(row, label):
    if label=='peak':
        label=row['peak_at']
    roles=row['roles'][label]
    parts={k:roles.get(k,{}).get('bytes',0) for k in ('browser','renderer','GPU')}
    parts['other']=sum(r['bytes'] for k,r in roles.items() if k not in parts)
    parts['total']=sum(parts.values())
    return parts


def roles(a,b):
    result={}
    for label in ('ready','restored','peak','restored-original'):
        left,right=(components(row,label) for row in (a,b))
        delta={k:right[k]-v for k,v in left.items()}
        require(delta['total']==sum(delta[k] for k in ('browser','renderer','GPU','other')), label)
        result[label]=dict(A=left,B=right,delta=delta)
    return result


def growth(r):
    raw=read(RAW/(r['name']+'.json'))
    samples=raw['snapshots']
    require(len(samples)==107,'Expected 100 turns')
    paid=[x for x in samples if x['label'].startswith('turn-')]
    return dict(first_ten_rss=median(x['rss'] for x in paid[:10]),
                last_ten_rss=median(x['rss'] for x in paid[-10:]),
                tracked_start=samples[1]['python']['tracked'],tracked_end=paid[-1]['python']['tracked'],
                js_end=paid[-1]['jsWorkerUsed'],js_start=samples[1]['jsWorkerUsed'],
                max_ten_turn_blocks=[max(raw['peaks'][i:i+10]) for i in range(0,100,10)])


def analysis(report):
    runs=report['memory']['runs']
    startup=report['startup']['runs']
    differences=[]
    for i in range(0,len(runs),2):
        a,b=sorted(runs[i:i+2],key=lambda r:r['arm'])
        differences.append(roles(a,b))
    per_role={}
    for label in ('ready','restored','peak','restored-original'):
        per_role[label]={k:[row[label]['delta'][k] for row in differences]
                         for k in ('browser','renderer','GPU','other','total')}
    changes={}
    for k in ('peak','command_growth','loaded','ready'):
        deltas=[item['delta'][k] for item in report['memory']['comparisons']]
        groups={order:[x['delta'][k] for x in report['memory']['comparisons'] if x['pair']==order]
                for order in ('AB','BA')}
        changes[k]=dict(paired=deltas,median=median(deltas),
                        order_medians={k:median(v) for k,v in groups.items()},
                        same_build_absolute=[abs(startup[i+1][k]-startup[i][k]) for i in range(0,len(startup),2)])
    return dict(role_delta=per_role, rss=changes, growth={r['name']:growth(r) for r in runs})


if __name__=='__main__':
    print(json.dumps(analysis(read(HERE/'memory-results.json')),indent=2))
