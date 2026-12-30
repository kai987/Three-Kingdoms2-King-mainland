"""Execute a single frozen V3052 case per process, with immutable inputs."""
from argparse import ArgumentParser
from datetime import datetime, timezone
import os
from pathlib import Path
import sys
from time import monotonic, process_time

from common import ROOT, to_json
from v3051_validation import case_plan, special
from v305_observe import execute_case, identity
from v305_verify import check, read_json, read_save, sha, verify_run
from v3052_probe import DOCS, frozen


def cases(plan,phase,reference,history):
    if phase=='matrix':
        return [dict(row,road_rules=3052) for row in plan['matrix'] if row['identity']=='new_run']
    if phase=='supplement':
        return [dict(row,road_rules=3051) for row in plan['matrix'] if row['group']=='B2']
    if phase in ('fixed','history','preflight'):
        return [dict(row,road_rules=3052) for row in case_plan(phase,reference/'v305',history)
                if phase=='preflight' or row['group']!='B0']
    original=case_plan('old-tail' if phase=='old-tail' else 'new-tail',reference/'v305',history)
    return original if phase=='old-tail' else [dict(row,road_rules=3052) for row in original]


def initial_equivalence(case,folder,reference,identities):
    version='v3051' if case['group']!='B0' else 'v305'
    name=case['id']
    old=reference/version/'raw'/'matrix'/name
    expected=identities[version][name]
    check(sha(old/'identity.json')==expected['identity_sha256'],old)
    check(sha(old/'opening.save.json.gz')==expected['opening_sha256'],old)
    start,_,catalog=read_save(folder/'opening.save.json.gz',case)
    archive,_,old_catalog=read_save(old/'opening.save.json.gz',case)
    check(catalog==old_catalog,name)
    allowed_versions={start['extension'].get('route_safety_rules_version'),
                      archive['extension'].get('route_safety_rules_version')}
    if 3052 in allowed_versions and 3051 in allowed_versions:
        archive['extension']['route_safety_rules_version']=3052
    check(start==archive, f'Opening differs beyond declared rule number: {name}')


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=('matrix','supplement','fixed','history','preflight','old-tail','new-tail'))
    parser.add_argument('--case')
    parser.add_argument('--reference',required=True,type=Path)
    parser.add_argument('--history',required=True,type=Path)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--list',action='store_true')
    parser.add_argument('--compare')
    parser.add_argument('--unobserved',action='store_true')
    parser.add_argument('--continuous',action='store_true')
    args=parser.parse_args()
    plan,protocol=frozen(DOCS/'protocol.json')
    rows=cases(plan,args.phase,args.reference,args.history)
    if args.list:
        print('\n'.join(row['id'] for row in rows))
        return
    case=next(row for row in rows if row['id']==args.case)
    if args.continuous:
        case=dict(case,continuous=True)
    root=args.output
    folder=root/case['id']
    check(not folder.exists(),folder)
    invocation=dict(started_utc=datetime.now(timezone.utc).isoformat(),pid=os.getpid(),platform=sys.platform,
        identity='supplemental_replay' if args.phase=='supplement' else 'new_run',
        phase=args.phase,protocol=protocol,argv=sys.argv[1:],hostname=os.uname().nodename,
        observer=not args.unobserved)
    wall,cpu=monotonic(),process_time()
    source=identity()
    if args.phase.endswith('-tail'):
        outcome=special((root,args.reference/'v305',case,source,not args.unobserved))
    else:
        outcome=execute_case((root,case,source,not args.unobserved))
    invocation.update(wall=monotonic()-wall,cpu=process_time()-cpu,source=source,
        peak_mib=outcome['peak_mib'],
        boundary='fresh process high water through opening, advancement, observation, serialization and flush')
    if args.phase in ('matrix','supplement'):
        initial_equivalence(case,folder,args.reference,plan['matrix_references'])
    if args.phase=='supplement':
        old=args.reference/'v3051'/'raw'/'matrix'/case['id']
        index=plan['matrix_references']['v3051'][case['id']]
        check(sha(old/'command-hashes.json')==index['commands_sha256'],old)
        expected=read_json(old/'command-hashes.json')
        actual=read_json(folder/'command-hashes.json')
        check(actual==expected,(case['id'],'V3051 committed state/RNG/draws changed'))
        invocation['historical_prefix_verified']=len(actual)
        invocation['historical_commands_sha256']=index['commands_sha256']
    if args.compare:
        other=Path(args.compare)/case['id']/'command-hashes.json'
        actual=read_json(folder/'command-hashes.json')
        expected=read_json(other)
        check(actual==expected,(case['id'],'paired command, state or RNG changed'))
        invocation['paired_commands']=len(actual)
        invocation['paired_commands_sha256']=sha(other)
    if not args.unobserved:
        score,_=verify_run(root,outcome)
        to_json(folder/'independent-score.json',score)
        invocation['independent_warehouse_and_road_ledger']='pass'
    to_json(folder/'execution.json',invocation)


if __name__=='__main__':
    main()
