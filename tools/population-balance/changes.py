"""Rebuild the transfer, appointment and replay audit without loading the game."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import gzip
import json
import sys

from report import ARCHIVE, PLAN, CASES, read, economic_pair, stats, write_csv


def assess(root, dst):
    def load(group, case, seed, arm):
        key = Path(str(seed))/str(arm)/(case+'.json.gz')
        path = root/group/key
        doc, reason = read(path,case,seed,arm,PLAN['turns'])
        assert not reason, (path,reason)
        return doc

    def compare(before, after, label):
        def describe(doc):
            summary = stats(doc)
            return dict(peak=summary['peak'],city=summary['city'],unpaid=summary['unpaid'],
                        lost=summary['lost'],hungry=summary['hungryCities'],
                        crowded=sum(row['peak'][0]>=90 for row in doc['rows'][1:]))
        assert before['rows'][0]==after['rows'][0]
        return dict(trial=label,case=before['case'],seed=before['seed'],arm=before['arm'],
                    **describe(before),**{'new_'+k:v for k,v in describe(after).items()},
                    **economic_pair(before,after))

    comparisons, coverage, unadjusted = [], [], []
    flagged = set()
    for case in CASES:
        for seed in PLAN['seeds']:
            ref = load('observe',case,seed,22)
            for stage in (23,24):
                final = load('observe',case,seed,stage)
                if stage == 23 and economic_pair(ref,final)['arrearsPoints']>PLAN['economic']['arrearsPoints']:
                    flagged.add((case,seed))
                key = Path(str(seed))/str(stage)/(case+'.json.gz')
                repeated = (root/'crowding'/key).exists()
                base = load('crowding',case,seed,stage) if repeated else final
                peak = max(row['peak'][0] for row in base['rows'])
                # The observer's history resolution before AI can transfer
                # one scholar (Xu You). Recheck one below the first trigger.
                assert repeated == (peak>=59), (case,seed,stage,peak)
                coverage.append(dict(case=case,seed=seed,arm=stage,originalPeak=peak,
                                     replayed=int(repeated),sameRows=int(final['rows']==base['rows'])))
                if repeated:
                    comparisons.append(compare(base,final,'garrison'))
                for group in ('office','fixed','second'):
                    if (root/group/key).exists():
                        other = load(group,case,seed,stage)
                        comparisons.append(compare(other,base,'office') if group=='office'
                                           else compare(base,other,group))
                unadjusted.append(dict(case=case,seed=seed,arm=stage,**economic_pair(ref,base)))
                ref = base
    write_csv(dst/'replay.csv',coverage)
    write_csv(dst/'before-transfer-pairs.csv',unadjusted)
    write_csv(dst/'changes.csv',comparisons)
    low=[]
    for case,seed,stage in json.loads((ARCHIVE/'low-trigger.json').read_text())['subset']:
        base = load('observe',case,seed,stage)
        trial = load('low',case,seed,stage)
        check = compare(base,trial,'low')
        check['continue'] = int(check['new_unpaid']<check['unpaid'] and
                                all(check['new_'+k]<=check[k] for k in ('peak','lost','hungry')))
        low.append(check)
    write_csv(dst/'low-trigger.csv',low)
    backends = []
    for path in sorted((root/'reference').glob('*/*/*.json.gz')):
        candidate = json.load(gzip.open(path))
        official = load('observe',candidate['case'],candidate['seed'],candidate['arm'])
        assert candidate['status']=='complete' and candidate['rows']==official['rows']
        backends.append(dict(path=str(path.relative_to(root/'reference')),sameRecords=True,
                             sameDigest=official['save']==candidate['save']))
    assert len(backends)==6
    (dst/'backends.json').write_text(json.dumps(backends,indent=2)+'\n')
    records=[]
    evidence = set()
    for path in sorted(root.glob('*traces/*.json.gz')):
        trace = json.load(gzip.open(path))
        case,seed,arm = trace['case'],trace['seed'],trace['arm']
        original = path.parent.name=='traces' and arm==23
        doc = load('crowding' if original else 'observe',case,seed,arm)
        assert sha256(json.dumps(doc,sort_keys=True,separators=(',',':')).encode()).hexdigest()==trace['verified']
        if arm==23 and doc['rows']==load('observe',case,seed,arm)['rows']:
            evidence.add((case,seed))
        high = max(trace['peaks'],key=lambda row: row[3])
        amounts = Counter()
        cities = Counter()
        for _,key,owner,short in trace['shortfalls']:
            amounts.update(short)
            cities[owner+'/'+key]+=sum(value for k,value in short.items() if k.endswith('Short'))
        total = stats(doc)
        assert sum(cities.values())==total['unpaid']
        assert amounts['gold']==total['gold']-total['gold_paid']
        assert amounts['grain']==total['grain']-total['grain_paid']
        records.append(dict(case=case,seed=seed,arm=arm,trial=path.parent.name,firstPeak=high,shortfalls=dict(cities),
                            missed={k:amounts[k] for k in ('officerShort','spouseShort','clerkShort',
                                                          'childShort','gold','grain')}))
    assert len(list((root/'traces').glob('*.json.gz')))==4 and flagged <= evidence
    (dst/'attribution.json').write_text(json.dumps(records,indent=2)+'\n')


if __name__=='__main__':
    assess(Path(sys.argv[1]), Path(sys.argv[2]))
