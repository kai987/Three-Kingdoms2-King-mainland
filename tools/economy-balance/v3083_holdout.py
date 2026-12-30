"""Run and reconcile independent, paired 3043 campaigns with timing off/on."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path

from common import ROOT
from remake.march_core import backend_status
from v3081_analysis import MEASURES, events_at, read, summarize, table
from v3081_observe import opening, run
from v308_pairs import write

CONFIG = json.loads((ROOT / 'docs/grain-timing-v3083/protocol.json').read_text())


def pair(job):
    root, scenario, seed = job
    folder = root / f'{scenario}-{seed}'
    folder.mkdir(parents=True, exist_ok=False)
    saved = opening(scenario, seed)
    write(folder / 'opening.json.gz', saved)
    for version in (0, 3083):
        run(scenario, saved, 3043, folder / str(version), turns=CONFIG['turns'], timing=version)
    return folder.name


def report(root, output):
    rows, pairs, reviews, armies = [], [], [], []
    output.mkdir(parents=True, exist_ok=True)
    for scenario in CONFIG['scenarios']:
        for seed in CONFIG['holdout_seeds']:
            folder = root / f'{scenario}-{seed}'
            arms = []
            for version in (0, 3083):
                arm = folder / str(version)
                costs, _, _, _, turns = summarize(arm)
                meta = read(arm / 'run.json')
                assert (meta['scenario'],meta['seed'],meta['version'],meta.get('grain_timing',0),meta['backend']) == (
                    scenario,seed,3043,version,'rust')
                assert not meta['audit']['city_resource_mismatches']
                count = 0
                military = defaultdict(Counter)
                with events_at(arm) as events:
                    for line in events:
                        if b'"event":"unit_meal_settled"' in line:
                            event = json.loads(line)['data']
                            if event['unit_kind']=='march':
                                military[event['owner']].update(days=1,due=event['required_grain'],
                                    paid=event['paid_grain'],missing=event['missing_grain'],
                                    hunger_days=event['hunger_day'],losses=event['losses'])
                        elif b'"event":"grain_deferred"' in line:
                            reviews.append(dict(scenario=scenario,seed=seed,**json.loads(line)['data']))
                            count += 1
                for owner, values in sorted(military.items()):
                    assert values['paid']+values['missing']==values['due']
                    armies.append(dict(scenario=scenario,seed=seed,version=version,owner=owner,**values))
                assert sum(v['losses'] for v in military.values())==costs['march_hunger_losses']
                assert version or not count
                rows.append(dict(scenario=scenario,seed=seed,version=version,deferrals=count,
                                 **{key:costs[key] for key in MEASURES}))
                arms.append((meta, turns))
            a,b = arms
            assert a[0]['opening_checksum']==b[0]['opening_checksum'] and a[0]['initial_world']==b[0]['initial_world']
            pairs.append(dict(scenario=scenario,seed=seed,opening=a[0]['opening_checksum'],
                              control_turns=len(a[1]),candidate_turns=len(b[1]),equal_world_rng=sum(
                                  x['world']==y['world'] and x['rng']==y['rng'] for x,y in zip(a[1],b[1]))))
    for name, data in [('runs',rows),('pairs',pairs),('march-meals-by-owner',armies)]:
        table(output / (name+'.csv'),data,list(data[0]))
    write(output / 'deferrals.json',reviews)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('raw',type=Path)
    p.add_argument('--report',type=Path)
    args=p.parse_args()
    if args.report:
        report(args.raw,args.report)
    else:
        assert backend_status()['engine']=='rust' and os.environ.get('PYTHONHASHSEED')=='0'
        with ProcessPoolExecutor(max_workers=5) as pool:
            for name in pool.map(pair,[(args.raw,s,z) for z in CONFIG['holdout_seeds'] for s in CONFIG['scenarios']]):
                print(name,flush=True)
