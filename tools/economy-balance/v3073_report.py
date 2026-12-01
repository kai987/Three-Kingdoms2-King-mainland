"""Recompute the comparison directly from the sealed historical archive."""
from argparse import ArgumentParser
import json
from pathlib import Path

from v3072_evidence import frozen_member, write_json
from v3073_protocol import config, read_rows, require, shared_directory
from v3073_results import checked_arm, evaluate, original_d


def analyze(raw):
    protocol, inputs, _ = config()
    original = original_d(inputs)
    ledger = read_rows(raw/'advancement.jsonl')
    commands = protocol['history']['commands']
    require(sum(row['phase']=='entered' for row in ledger)<=protocol['history']['hard']
            and sum(row['phase']=='retried' for row in ledger)<=protocol['history']['retries'], 'History budget exceeded')
    off, trial = (checked_arm(raw, original, arm, commands, ledger) for arm in ('D0','T'))
    anchor = json.loads(frozen_member(inputs['previous_archive'],'summary/data/n3-original-task.json'))['anchor']
    anchor['owner'] = 'liu_zhang'
    result = evaluate(off,trial,anchor)
    result.update(producer=trial['producer'], history={
        arm:{phase:sum(row['arm']==arm and row['phase']==phase for row in ledger)
             for phase in ('entered','committed','sealed','failed','rolled_back','retried')}
        for arm in ('D0','T')},
        d0_equivalence=[row['equivalence'] for row in off['commands'].values()])
    return result


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--raw-root',type=Path,default=shared_directory())
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():
        parser.error('The output already exists')
    report=analyze(args.raw_root)
    write_json(args.output,report)
    small={key:report[key] for key in ('producer','history','decisions','first_entry','first_creation')}
    small['task']=report['original_task']['state']
    print(json.dumps(small,ensure_ascii=False))


if __name__=='__main__':
    main()
