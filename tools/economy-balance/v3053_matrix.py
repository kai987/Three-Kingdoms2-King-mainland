"""Run a single preregistered V3053 matrix, fixed or historical case."""
from argparse import ArgumentParser
from datetime import datetime, timezone
from pathlib import Path
import os
from time import monotonic, process_time

from common import TOOL_ROOT, to_json
from v3051_validation import case_plan, special
from v3052_probe import frozen
from v305_observe import execute_case, identity
from v305_verify import check, check_files, read_json, read_save, sha, verify_run

PROTOCOL=TOOL_ROOT/'docs/transport-safety-v3053/protocol.json'


def cases(plan,phase,raw,history):
    if phase=='matrix':
        return [dict(row,road_rules=3053) for row in plan['cases'] if row['group']!='B0']
    if phase=='escorts':
        return [dict(row,road_rules=3053) for row in case_plan('new-tail',raw/'references/v305',history)]
    return [dict(row,road_rules=3053) for row in case_plan(phase,raw/'references/v305',history) if row['group']!='B0']


def same_natural_opening(case,folder,raw,plan):
    original=raw/'matrix'/case['id']
    checksum=plan['history_sources'][case['id']]
    check(sha(original/'opening.save.json.gz')==checksum['opening'],original)
    old,_,old_catalog=read_save(original/'opening.save.json.gz',case)
    new,_,new_catalog=read_save(folder/'opening.save.json.gz',case)
    check(old_catalog==new_catalog,case)
    check(old['extension']['route_safety_rules_version']==3052 and
          new['extension']['route_safety_rules_version']==3053,case)
    old['extension']['route_safety_rules_version']=3053
    check(old==new,('Opening differs after explicit rules comparison',case['id']))


def main():
    cli=ArgumentParser(description=__doc__)
    cli.add_argument('phase',choices=('matrix','fixed','history','escorts'))
    cli.add_argument('--raw',type=Path,required=True)
    cli.add_argument('--history',type=Path,required=True)
    cli.add_argument('--out',type=Path)
    cli.add_argument('--case')
    cli.add_argument('--list',action='store_true')
    args=cli.parse_args()
    plan,fingerprint=frozen(PROTOCOL)
    rows=cases(plan,args.phase,args.raw,args.history)
    if args.list:
        print('\n'.join(row['id'] for row in rows))
        return
    case=next(c for c in rows if c['id']==args.case)
    source=identity()
    check(source['host']['backend']=='rust',source['host'])
    check(sha(TOOL_ROOT/'build/march-core/libmarch_core.dylib')==plan['rust_native_sha256'],
          'Archive native reference changed')
    book=dict(pid=os.getpid(),started_utc=datetime.now(timezone.utc).isoformat(),source=source,protocol=fingerprint,
              execution_scope='fresh process including load, real commands, serialisation, gzip flush and verification',
              observation='committed warehouse, duty and meal events under existing Recorder')
    cpu,wall=process_time(),monotonic()
    if args.phase=='escorts':
        result=special((args.out,args.raw/'references/v305',case,source,True))
    else:
        result=execute_case((args.out,case,source,True))
    folder=args.out/case['id']
    if args.phase=='matrix':
        same_natural_opening(case,folder,args.raw,plan)
        book['initial_state_equal_except_opted_in_rule']=True
    to_json(folder/'independent-score.json',verify_run(args.out,result)[0])
    book.update(outcome=result['outcome'],actual_turns=result['completed_turns'],
                archived_record_files=check_files(folder,result['sha256']),peak_mib=result['peak_mib'],
                cpu_seconds=process_time()-cpu,wall_seconds=monotonic()-wall,
                engine_command_manifest_sha256=sha(folder/'identity.json'))
    to_json(folder/'execution.json',book)


if __name__=='__main__':
    main()
