"""Report paired CPU, memory and observation costs from the actual isolated probes."""
from argparse import ArgumentParser
from collections import defaultdict
from csv import DictReader
from pathlib import Path
from statistics import mean
import json


def table(path):
    with path.open(newline='',encoding='utf-8') as source:
        return list(DictReader(source))


def main(evidence, destination):
    original=evidence/'performance-original'
    extra=evidence/'performance-extra'
    base=table(original/'performance-summary.csv')
    additional=table(extra/'performance-extra.csv')
    means=defaultdict(list)
    for path in original.glob('*.json'):
        row=json.loads(path.read_bytes())
        if 'samples' in row:
            case=row['case']
            means[case['id'],case['group']].extend(sample['cpu'] for sample in row['samples'])
    settings=json.loads((original/'performance-status.json').read_bytes())
    items=[]
    for row in base+additional:
        name,group=row['probe'],row['group']
        cost=(float(row['mean_percent_vs_control']) if 'mean_percent_vs_control' in row
              else 100*(mean(means[name,group])/mean(means[name,'B0'])-1))
        rel=float(row.get('rel_p95_pct',row.get('p95_percent_vs_control')))
        items.append(dict(probe=name,group=group,samples=int(row['samples']),P95=float(row['p95_cpu']),
                          RSS=float(row['max_peak_mib']),mean_change_percent=cost,p95_change_percent=rel,
                          absolute_ok=row['absolute_ok']=='True'))
    normal=[row for row in items if row['group']!='full_observer']
    overhead=next(row for row in items if row['group']=='full_observer')
    alerts=[row for row in normal if row['mean_change_percent']>30 or row['p95_change_percent']>30]
    body=dict(
        absolute_ok=all(row['absolute_ok'] for row in items),
        normal_performance_alerts=alerts,
        aggregate_status='pass' if not alerts and all(row['absolute_ok'] for row in items) else 'warning',
        measured_turns=sum(row['samples'] for row in items),
        max_RSS_MiB=max(row['RSS'] for row in items),
        real_planning=settings['real_planning'],
        observer_overhead=overhead,
        probes=items,
    )
    destination.write_text(json.dumps(body,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({key:value for key,value in body.items() if key!='probes'},ensure_ascii=False))


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('evidence',type=Path)
    parser.add_argument('destination',type=Path)
    args=parser.parse_args()
    main(args.evidence,args.destination)
