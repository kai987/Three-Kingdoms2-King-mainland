"""Compute all intermediate observations, including stopped and unpaired runs."""
import json
from pathlib import Path
import sys

from report import ROOT, PLAN, counts, summarize, prev, ref
from replay import shortage
from extend import affected
from repair import failed


def results(root, *, partial=False):
    expected = {(c,s) for c in prev['CASES'] for s in PLAN['seeds']}
    correction = {('207-09', s) for s in PLAN['seeds']}
    cfg = json.loads((ROOT/'cash.json').read_text())
    cash = set(map(tuple, cfg['pilots']))
    required, additional = set(), set()
    def load(folder, c, s):
        path = root/folder/'budget'/str(s)/'24'/(c+'.json.gz')
        if (root/'retry'/path.relative_to(root)).exists():
            path = root/'retry'/path.relative_to(root)
        return ref['read'](path,c,s,24,PLAN['turns'])

    for case,seed in sorted(expected):
        data,stop = load('raw',case,seed)
        if not stop and shortage(data):
            required.add((case,seed))
            data,stop = load('settled',case,seed)
        if not stop and (case,seed) not in cash and affected(data):
            additional.add((case,seed))
        if stop and not partial:
            raise ValueError((case,seed,stop))
    report = {}
    for folder, wanted in (('correction', correction),('replay', required),('liquidation',cash),('extended',additional)):
        failures, rows, gaps, totals = [], [], [], [[], []]
        for c,s in sorted(wanted):
            initial = 'settled' if folder in ('liquidation','extended') and (c,s) in required else 'raw'
            base, stop = load(initial,c,s)
            new, reason = load(folder,c,s)
            if stop or reason:
                gaps.append([c,s,stop or reason])
                continue
            for values,data in zip(totals,(base,new)):
                values.append(counts(data))
            a,b = [summarize([t[-1]]) for t in totals]
            checks = ref['economic_pair'](base, new)
            rows.append(dict(case=c,seed=s,original=initial,prior=a,test=b,checks=checks))
            if folder == 'liquidation':
                for key in ('unpaid','hungry','grainGap','loss1','loss5'):
                    if b[key] > a[key]:
                        failures.append([c,s,key])
        prior, after = map(summarize,totals)
        if folder in ('liquidation','extended') and after:
            failures += [['pooled',k] for k in ('goldGap','unpaid') if after[k] >= prior[k]]
            if folder=='extended':
                failures += [['pooled',k] for k in ('grainGap','hungry','loss1','loss5') if after[k] > prior[k]]
        if not partial:
            assert folder=='replay' or not gaps
            assert len(rows)==len(list((root/folder).rglob('*.json.gz')))
        report[folder] = dict(pairs=len(rows),prior=prior,test=after,unpaired=gaps,fail=failures,rows=rows)
    if not partial:
        arrested = list(failed(root))
        assert len(arrested) == len(list((root/'retry').rglob('*.json.gz')))
        for rel,doc in arrested:
            new,reason = load(rel.parts[0],doc['case'],doc['seed'])
            assert not reason
            for a,b in zip(doc['rows'],new['rows']):
                assert a.pop('cpu') >= 0 and b.pop('cpu') >= 0
                assert a==b
            report[rel.parts[0]].setdefault('stops',[]).append(
                dict(case=doc['case'],seed=doc['seed'],finished=len(doc['rows'])-1,reason=doc['reason']))
    return report


def accepted(report):
    return all(report[k]['pairs'] and not report[k]['fail'] and not report[k]['unpaired']
               for k in ('liquidation','extended'))


if __name__ == '__main__':
    preview = '--preview' in sys.argv
    data = results(Path(sys.argv[1]), partial=preview)
    for name, sample in data.items():
        print(name, sample['pairs'], sample['fail'])
        for k in ('prior','test'):
            print(k, *(sample[k].get(key) for key in ('unpaid','goldGap','grainGap','hungry','loss1','loss5')))
    if not preview:
        (ROOT/'pilots.json').write_text(json.dumps(data, indent=2, ensure_ascii=False)+'\n')
