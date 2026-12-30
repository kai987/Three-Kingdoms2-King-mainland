"""Keep actual problem receipts for every case, including deteriorations."""
from pathlib import Path
import json
from collections import Counter
import sys
from report import ref, ROOT, PLAN


def trace(root, report):
    def ledger(path, case, seed):
        data, stop = ref['read'](root/path,case,seed,24,PLAN['turns'])
        assert not stop
        money, people, food, hunger = Counter(), Counter(), Counter(), Counter()
        for row in data['rows'][1:]:
            for key, deficit in row['deficits'].items():
                name = deficit[0]+'/'+key
                people[name] += deficit[1]
                money[name] += deficit[2]
                food[name] += deficit[3]
            if row['date'][1] in (12,1,2):
                for owner, vals in row['realms'].items():
                    if vals[4]:
                        hunger[owner] += vals[4]
        return dict(people=+people, gold=+money, grain=+food, winter=hunger)
    replayed={(e['case'],e['seed']) for e in report['replayed']}
    records=[]
    for pair in report['results']:
        case,seed = pair['case'],pair['seed']
        path = Path(str(seed))/'24'/(case+'.json.gz')
        source = 'settled' if (case,seed) in replayed else 'raw'
        if [case,seed] in report['emergency']:
            source = next(f for f in ('liquidation','extended') if (root/f/'budget'/path).exists())
            if (root/'retry'/source/'budget'/path).exists():
                source = 'retry/'+source
        if [case,seed] in report.get('rear',[]):
            source = 'rear-cash' if report['emergency'] else 'rear'
        row = dict(case=case, seed=seed, source=source, base=ledger(Path('raw/base')/path,case,seed),
                   budget=ledger(Path(source)/'budget'/path,case,seed))
        for arm in ('base','budget'):
            for k,field in (('people','unpaid'),('gold','goldGap'),('grain','grainGap'),('winter','hungry')):
                assert sum(row[arm][k].values()) == pair[arm][field]
        records.append(row)
    return records


if __name__ == '__main__':
    results = json.loads((ROOT/'results.json').read_text())
    rows = trace(Path(sys.argv[1]),results)
    (ROOT/'deficits.json').write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n')
