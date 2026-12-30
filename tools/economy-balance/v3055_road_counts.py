"""Separate road planner entries, target opportunities and repeated condition checks."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
import csv
from hashlib import file_digest, sha256
import gzip
import io
import json
from pathlib import Path, PurePosixPath
from zipfile import ZipFile


def digest(stream):
    return file_digest(stream,'sha256').hexdigest()


def analyze(rows):
    pending = defaultdict(list)
    scans, opportunities, repeat_checks = [], [], []
    actions = Counter()
    last_sequence = 0
    for row in rows:
        kind=row['kind']
        if 'sequence' not in row and not kind.startswith('road_'):
            continue
        sequence = row['sequence']
        if sequence<=last_sequence:
            raise ValueError(f'Nonmonotone road event source at {sequence}')
        last_sequence=sequence
        if kind=='road_opportunity':
            pending[row['commit'],row['owner']].append(row)
        elif kind=='road_planner':
            cohort=pending.pop((row['commit'],row['owner']),[])
            if row['opportunities']!=len(cohort) or row['viable']!=sum(r['viable']>0 for r in cohort):
                raise ValueError(f'Missing or duplicate opportunity before {sequence}')
            measures = {k:row[k] for k in ('commit','sequence','owner','opportunities','searches','candidates','viable')}
            conditions = dict(row['rejected'])
            scans.append(dict(measures,condition_evaluations=conditions))
            for opportunity in cohort:
                opportunities.append(dict(scan_sequence=sequence,
                    **{k:opportunity[k] for k in ('commit','sequence','owner','episode','unit_kind','unit_id','viable','position')}))
            # In this single-opportunity case the planner summary identifies which target saw both checks.
            # Mixed-cohort condition tallies stay attached to the entire planner call.
            if len(cohort)==1 and any(v>1 for v in conditions.values()):
                repeat_checks.append(dict(measures,episode=cohort[0]['episode'],
                    opportunity_sequence=cohort[0]['sequence'],condition_evaluations=conditions))
        elif kind in ('road_order','road_handoff','road_return'):
            actions[kind]+=1
    if pending:
        raise ValueError(f'Unclosed road opportunity cohorts: {list(pending)}')
    totals=Counter()
    condition_totals=Counter()
    for scan in scans:
        totals.update({k:scan[k] for k in ('opportunities','searches','candidates','viable')})
        condition_totals.update(scan['condition_evaluations'])
    return dict(planner_calls=len(scans),**totals,conditions=dict(condition_totals),
                evaluated_conditions=sum(condition_totals.values()),
                actual_orders=actions['road_order'], actual_handoffs=actions['road_handoff'],
                actual_returns=actions['road_return']), scans, opportunities, repeat_checks


def derive(validation, out):
    previous=validation/'v3053'
    manifest_file=previous/'bundles/v3053-matrix-B2.manifest.json'
    manifest=json.loads(manifest_file.read_bytes())
    zip_path=previous/manifest['path']
    with zip_path.open('rb') as file:
        if digest(file)!=manifest['sha256'] or zip_path.stat().st_size!=manifest['bytes']:
            raise ValueError('Original B2 package differs from manifest')
    scans, opportunities, repeats, reports = [], [], [], {}
    with ZipFile(zip_path) as archive:
        names=archive.namelist()
        if len(names)!=len(set(names)) or set(names)!=set(manifest['members']):
            raise ValueError('Archive and manifest members differ')
        for name in names:
            path=PurePosixPath(name)
            if path.is_absolute() or '..' in path.parts or '\\' in name:
                raise ValueError(f'Unsafe ZIP member {name!r}')
            if path.name!='events.jsonl.gz':
                continue
            payload=archive.read(name)
            count=manifest['members'][name]
            if sha256(payload).hexdigest()!=count['sha256'] or len(payload)!=count['bytes']:
                raise ValueError(f'Source mismatch {name}')
            case=path.parent.name
            with gzip.GzipFile(fileobj=io.BytesIO(payload)) as raw, io.TextIOWrapper(raw,encoding='utf-8') as file:
                report,a,b,c=analyze(map(json.loads,file))
            reports[case]=dict(report,member=name,member_sha256=count['sha256'])
            scans.extend(dict(run=case,**r) for r in a)
            opportunities.extend(dict(run=case,**r) for r in b)
            repeats.extend(dict(run=case,**r) for r in c)
    totals = {k:sum(run.get(k,0) for run in reports.values()) for k in
              ('planner_calls','opportunities','searches','candidates','viable','evaluated_conditions',
               'actual_orders','actual_handoffs','actual_returns')}
    conditions = Counter()
    for row in reports.values():
        conditions.update(row['conditions'])
    out.mkdir(parents=True,exist_ok=True)
    result=dict(schema='tk2-v3055-road-opportunities-v1',original_archive=manifest['sha256'],
                cases=reports,totals=totals,condition_totals=dict(conditions),
                independent_condition_evaluation=True, mutually_exclusive_partition=False,
                single_target_repeat_examples=repeats)
    (out/'road-counts.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    for path,data in (('road-planner-calls.csv',scans),('road-target-opportunities.csv',opportunities)):
        with (out/path).open('w',encoding='utf-8',newline='') as stream:
            writer=csv.DictWriter(stream,list(data[0]))
            writer.writeheader()
            for row in data:
                writer.writerow({k:json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':'))
                                 if isinstance(v,dict) else v for k,v in row.items()})
    return result


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('historical_validation',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    result=derive(a.historical_validation,a.output)
    print(json.dumps(result['totals'],indent=2))
