"""Replay original V3042 checkpoints in all six V3043 groups."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
import gzip
from pathlib import Path
from zipfile import ZipFile

from common import git, to_json
from v3042_experiments import fixed_side
from v3042_checkpoint_probes import CASES, replay
import v30412_replays as replays
from v3043_observe import protocol
from v3043_verify import check, csv_file, read_json, sha

VARIANTS={'S0':'N0','S1':'N1','S2':'N1','C0':'N2','C1':'N3','C2':'N3'}


def sources(archive):
    summary=archive/'summary/checks'
    declared=protocol()['archive_source_sha256']
    for path, expected in declared.items():
        check(sha(archive/path)==expected,('original archive SHA',path))
    manifest=read_json(summary/'replay-inputs.json')
    for row in manifest:
        if row['restored']:
            check(sha(archive/'inputs'/row['file'])==row['sha256'],row)
    return manifest


def tasks(args,phase,manifest):
    selected=[]
    inputs=args.archive/'inputs'
    for group,setup in protocol()['groups'].items():
        base=setup['base']
        if phase=='fixed':
            payloads=replays.audit.fixed_tasks(inputs,manifest,[base])
        elif phase=='historical':
            payloads=[(inputs/item['file'],item['label'],base) for item in manifest
                      if item['restored'] and item['group']=='historical']
            payloads.extend((inputs/item['file'],item['name'].split('-')[1].split('.')[0],base)
                            for item in manifest if item['group']=='fixed' and item['name'] in
                            ('convoy-219.json.gz','convoy-1228.json.gz'))
        else:
            payloads=[(item,inputs/item['file'],base,0) for item in manifest
                      if item['restored'] and item['group']==phase]
        for raw in payloads:
            selected.append((group,phase,raw,args.output/phase))
    return selected


def run_task(task):
    group,phase,raw,path=task
    output=path/group
    variant=VARIANTS[group]
    version=protocol()['groups'][group]['facility_version']
    row=fixed_side((phase,raw,variant,output),facility_version=version)
    return dict(row,study_group=group,facility_version=version)


def original_results(archive):
    with ZipFile(archive/'bundles/v3042-fixed-final.zip') as packed:
        old=gzip.decompress(packed.read('raw/fixed-final/results.json.gz'))
    import json
    return {(r['variant'],r['fixture']):r for r in json.loads(old)}


def identities(row, observed=False):
    return {(r['owner'],r['city'],r['deadline']):r for r in row['consumption']
            if not observed or r['due_meal_observed']}


def grade(args,results):
    original=original_results(args.archive)
    p=protocol()['fixed']
    coverage, comparisons, missing, matches=[],[],[],[]
    rows={(r['study_group'],r['fixture']):r for r in results}
    windows=sorted({item['fixture'] for item in results})
    for group in VARIANTS:
        counts=Counter()
        for label in windows:
            row=rows[group,label]
            expected=original[VARIANTS[group],label]
            check(row['sha256']==expected['sha256'] and row['initial']==expected['initial'],row['fixture'])
            check(not any(row['safety'].values()) and not row['grain_account']['city_resource_mismatches'],row['fixture'])
            same=row['normalized_turns']==expected['normalized_turns']
            matches.append(dict(group=group,window=label,same_source_and_rng=same))
            if group in ('S0','S1','C0','C1'):
                check(same,('legacy fixed replay differs',group,label))
            all_targets=identities(expected)
            observed=identities(row,True)
            counts.update(expected_targets=len(all_targets),observed_original_targets=len(observed.keys() & all_targets.keys()),
                          return_slots=len(row['returning_sources']))
            for owner,city,turn in sorted(all_targets.keys()-observed.keys()):
                missing.append(dict(group=group,checkpoint=label,owner=owner,city=city,original_deadline=turn))
        check(counts['expected_targets']==p['expected_original_targets'] and counts['return_slots']==p['return_slots'] and
              counts['observed_original_targets']>=p['minimum_verified'][group],(group,counts))
        coverage.append(dict(group=group,**counts))
    for a,b in protocol()['pairs']:
        for label in windows:
            left,right=(identities(rows[key,label],True) for key in (a,b))
            shared=left.keys()&right.keys()
            comparisons.append(dict(control=a,candidate=b,checkpoint=label,paired_observed_targets=len(shared),
                missing_control=sorted(right.keys()-left.keys()),missing_candidate=sorted(left.keys()-right.keys()),
                control_grain_due=sum(left[k]['required'] for k in shared),
                trial_grain_due=sum(right[k]['required'] for k in shared),
                control_paid=sum(left[k]['paid'] for k in shared),trial_paid=sum(right[k]['paid'] for k in shared),
                control_gap=sum(left[k]['actual_missing'] for k in shared),trial_gap=sum(right[k]['actual_missing'] for k in shared)))
    original_repairs=[]
    for group in ('C0','C1','C2'):
        window=identities(rows[group,'chibi-long.json.gz'],True)
        for city in ('anding','donglai'):
            row=window['wei',city,401]
            check(row['actual_missing']==0,(group,city,401,row['actual_missing']))
            original_repairs.append(dict(group=group,city=city,deadline=401,missing=row['actual_missing']))
    out=args.output/'summary'
    csv_file(out/'data/fixed-coverage.csv',coverage)
    csv_file(out/'data/fixed-unobserved.csv',missing)
    csv_file(out/'data/fixed-pairs.csv',comparisons)
    csv_file(out/'data/legacy-fixed-equivalence.csv',matches)
    result=dict(status='pass',counts=coverage,windows=len(windows),unobserved=missing,original_repairs=original_repairs,
                legacy_same_state=all(r['same_source_and_rng'] for r in matches if r['group'] in ('S0','S1','C0','C1')))
    to_json(out/'checks/fixed.json',result)
    return result


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('archive',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--historical-checks',type=Path,required=True)
    parser.add_argument('--workers',type=int,default=4)
    parser.add_argument('--reuse-fixed',action='store_true')
    args=parser.parse_args()
    manifest=sources(args.archive)
    to_json(args.output/'source.json',dict(head=git('rev-parse','HEAD').decode().strip(),
            runtime_source=git('rev-parse','HEAD:source').decode().strip(),inputs=manifest))
    all_results={}
    for phase in ('fixed','south','historical'):
        run=tasks(args,phase,manifest)
        target=args.output/phase/'results.json'
        if phase=='fixed' and args.reuse_fixed:
            results=read_json(target)
            check(len(results)==len(run),('verified fixed evidence is incomplete',len(results),len(run)))
        else:
            with ProcessPoolExecutor(max_workers=args.workers) as pool:
                results=list(pool.map(run_task,run))
            to_json(target,results)
        if phase=='fixed':
            grade(args,results)
        all_results[phase]=len(results)
    probes=[dict(replay(args.archive/'inputs',args.historical_checks,args.output/'probes',case,
                        bool(version),version=version),facility_version=version)
            for case in CASES for version in (0,3042,3043)]
    for probe in probes:
        base=next(p for p in probes if p['label']==probe['label'] and p['facility_version']==0)
        check(probe['meal_totals']==base['meal_totals'] and probe['checkpoints']==base['checkpoints'],probe['label'])
    to_json(args.output/'probes/results.json',probes)
    to_json(args.output/'summary/checks/fixed-windows.json',
            dict(status='pass',completed=dict(all_results,dangerous=len(probes)),
                 blocked=protocol()['fixed']['blocked_history'],
                 reason='Six missing original saves and historically incompatible D2 for convoy 3634'))


if __name__=='__main__':
    main()
