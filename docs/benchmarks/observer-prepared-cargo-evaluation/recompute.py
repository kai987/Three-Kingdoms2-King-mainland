"""Recompute the frozen latency gate using every serialized Chromium observation."""
import argparse
import json
import math
from pathlib import Path
from statistics import mean, median


def describe(values):
    values = sorted(values)
    return dict(n=len(values), minimum=values[0], median=median(values), mean=mean(values),
                p95=values[math.ceil(.95*len(values))-1], maximum=values[-1])


def evaluate(directory, stage):
    sequence = 'ABBA' 'BAAB' if stage == 'screen' else 'BAABABBA' 'ABBABAAB'
    samples = {'control': [], 'candidate': []}
    identities = set()
    if len(list(directory.glob(f'{stage}-[0-9]*-*.json'))) != len(sequence):
        raise ValueError('Unexpected number of fresh browser sessions')
    for i, letter in enumerate(sequence, 1):
        build = 'control' if letter == 'A' else 'candidate'
        record = json.loads((directory/f'{stage}-{i}-{build}.json').read_text())
        rows = record['samples']
        if len(rows) != 3:
            raise ValueError('Expected three restores per session')
        samples[build].append([row['ms'] for row in rows])
        identities.update((record['input'],record['browser'],row['turn'],row['checksum']) for row in rows)
    if len(identities) != 1:
        raise ValueError('Mixed checkpoints, browsers, turns or results')

    result = {}
    for build, sessions in samples.items():
        result[build] = dict(pooled=describe(sum(sessions, [])),
                             session_medians=list(map(median,sessions)),
                             position=[describe(column) for column in zip(*sessions)],
                             repeated_restores=describe([x for session in sessions for x in session[1:]]))
    control, candidate = (result[b]['pooled'] for b in samples)
    paired = [a-b for a,b in zip(result['control']['session_medians'],result['candidate']['session_medians'])]
    wins = sum(x>0 for x in paired)
    passes = (candidate['median'] <= .9875*control['median'] and candidate['mean'] < control['mean']
              and wins >= (3 if stage=='screen' else 6) and candidate['p95'] <= 1.05*control['p95']
              and (stage=='screen' or candidate['maximum'] <= 1.10*control['maximum']))
    return dict(**result, paired_savings_ms=paired, favorable_pairs=wins, passed=passes,
                median_saved_ms=control['median']-candidate['median'],
                median_saved_percent=100*(1-candidate['median']/control['median']))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path,nargs='?',default=Path(__file__).resolve().parent)
    parser.add_argument('--stage', choices=['screen','confirm'],default='screen')
    args=parser.parse_args()
    print(json.dumps(evaluate(args.directory,args.stage),indent=2))
