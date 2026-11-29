"""Rebuild V3054 derivations from the read-only historical Git archive members."""

from argparse import ArgumentParser
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    cli=ArgumentParser(description=__doc__)
    cli.add_argument('archive',type=Path,help='validation/v3054')
    cli.add_argument('--output',type=Path,help='Keep the independently derived files in a new directory')
    cli.add_argument('--report',type=Path)
    opts=cli.parse_args()
    archive=opts.archive.resolve()
    prev=archive.parent/'v3053'
    helpers=prev/'summary/sources'
    sys.path.insert(1,str(helpers))
    from v3053_recompute import extract, verify_files
    from v3053_economics import build
    from v3054_verify_accounts import verify as verify_accounts
    from v305_verify import check, events, read_json, sha

    temp=None if opts.output else tempfile.TemporaryDirectory(prefix='tk2-v3054-')
    root=opts.output.resolve() if opts.output else Path(temp.name)
    if opts.output:
        root.mkdir(parents=True)
    fresh,prior,_,bundles=extract(prev,root/'raw')
    scripts=Path(__file__).resolve().parent
    correction=root/'journeys'
    last_derived=prev/'summary/data/red-cliffs-211'

    def run_module(name,*args):
        executable='import runpy,sys; sys.path[:0]=sys.argv[1:3]; sys.argv=sys.argv[3:]; runpy.run_path(sys.argv[0],run_name="__main__")'
        result=subprocess.run([sys.executable,'-B','-c',executable,str(scripts),str(helpers),
                               str(scripts/name),*map(str,args)],check=False,text=True,capture_output=True)
        check(result.returncode==0,(name,result.stderr))
        return result.stdout
    run_module('v3054_field_trace.py',prior,fresh,correction)
    oracle=json.loads(run_module('v3054_verify_journeys.py',prior,fresh,last_derived,correction))
    proof=archive/'corrections/v3053'
    check(oracle==read_json(proof/'independent-journeys.json'),'independent journey reconciliation changed')
    checked_journeys=verify_files(proof/'derived',correction)

    verified_slices={}
    fixture=read_json(scripts/'fixtures/v3054-chibi-return-slices.json')
    for layer, subset in fixture['runs'].items():
        stream=(fresh/'supplement' if layer=='B0' else prior/'matrix')/subset['run']/'events.jsonl.gz'
        check(sha(stream)==subset['raw_sha256'],stream)
        need={r['sequence']:r for r in subset['events']}
        originals={r['sequence']:r for r in events(stream) if r['sequence'] in need}
        check(need==originals,subset['run'])
        verified_slices[layer]=len(need)
    late=root/'late-chibi'
    run_module('v3054_late_chibi.py',prior,fresh,correction,late)
    checked_responsibilities=verify_files(archive/'summary/data/late-chibi',late)
    accounts=verify_accounts(prior,fresh,late)
    history=root/'matrix'
    build(prior,fresh,read_json(prev/'summary/checks/protocol.json'),history)
    checked_matrix=verify_files(prev/'summary/data/matrix',history)
    metadata=read_json(history/'simulation-manifest.json')
    check(len(metadata)==45 and all(r['completed_turns']==72 for r in metadata),'historical windows')
    derived=read_json(correction/'identity-resolution.json')
    report=dict(reused_matrix_runs=len(metadata),reused_matrix_turns=sum(r['completed_turns'] for r in metadata),
                newly_simulated_runs=0,new_game_commands=0,archive_bundles=bundles,verified_raw_slices=verified_slices,
                journey_event_records=sum(s['event_records'] for s in derived.values()),
                unchanged_economic_matrix_outputs=checked_matrix,journey_derived_outputs=checked_journeys,
                reconciled_city_and_military_outputs=checked_responsibilities,independent_journey_oracle='passed',
                independent_accounts=accounts)
    if opts.report:
        opts.report.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    else:
        print(json.dumps(report,indent=2,ensure_ascii=False))
    if temp:
        temp.cleanup()


if __name__=='__main__':
    main()
