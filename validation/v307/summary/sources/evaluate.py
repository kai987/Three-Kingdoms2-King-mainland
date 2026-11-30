"""Recompute V3.0.7 gates from ordered engine records, without running a turn."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory


def read(path):
    return json.loads(path.read_bytes())


def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf8')


def pinned_tool(root, reference, path, temp):
    data = subprocess.check_output(['git','-C',str(root),'show',f"{reference['commit']}:{reference['root']}/{path}"])
    if sha256(data).hexdigest() != reference['members'][path]:
        raise ValueError(f'Pinned audit tool differs: {path}')
    file = temp / Path(path).name
    file.write_bytes(data)
    spec = spec_from_file_location(file.stem, file)
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def identity(owner, started, officers, source, target, path, kind):
    return owner, started, tuple(sorted(map(str, officers))), source, target, tuple(path), kind


def window(track, settings):
    opening, terminal = track['opening'], track['terminal']
    tasks, ledger = {}, track['legacy']
    start_tick, end_tick = (opening['turn']-1)*10, (terminal['turn']-1)*10
    totals = Counter(track['counts'])
    clock, streak, previous_phase = {}, {}, {}
    originally_arrived = set()
    for unit in opening['units']:
        if unit['kind'] != 'march':
            continue
        key = (unit['owner'], unit['id'])
        tasks[key] = dict(identity=unit['original_identity'], carried=True, history=[], retreat=[],
                          physical=[], received=[], returned=[], returned_physical=[],
                          affected=[], actual_return_meals=[], transitions=[], initial_status=unit['start_phase'])
        stage = unit['journeys'][-1]
        clock[key, stage['start']] = stage['tick']
        streak[key, stage['start']] = stage['previous_zero_days']
        previous_phase[key, stage['start']] = unit['start_phase']
        if stage['reached']:
            if unit['start_phase'] == 'returning':
                tasks[key]['returned_physical'].append(stage['physical_tick'])
            else:
                tasks[key]['physical'].append(stage['physical_tick'])
                originally_arrived.add((key,stage['start']))
    terminal_map = {(r['owner'], r['id']):r for r in terminal['units'] if r['kind']=='march'}
    handoffs = []
    for row in ledger:
        kind = row['kind']
        if kind == 'relief_handoff':
            handoffs.append(dict(row))
        if kind == 'node_wait_decision' and row['decision'] in ('wait','return_started','received_here','no_exit'):
            key = (row['owner'],row['unit_id'])
            if key not in tasks:
                raise ValueError(f'Missing original task: {key}')
            tasks[key]['affected'].append(row)
        if kind != 'road_march_transition':
            continue
        key, action = (row['owner'],row['unit_id']),row['action']
        if action in ('departed', 'battle_return_departed'):
            ident = identity(row['owner'],row['clock'],[p['id'] for p in row['people']],
                             row['source'],row['original_target'],row['path'],
                             row['mission_kind'] if 'mission_kind' in row else
                             track['created_kinds'].get(key, 'battle_return' if action == 'battle_return_departed' else None))
            if ident[-1] is None or key in tasks:
                raise ValueError(f'Missing or repeated creation: {key}')
            tasks[key] = dict(identity=ident, carried=False, history=[], retreat=[],
                              physical=[], received=[], returned=[], returned_physical=[],
                              affected=[], actual_return_meals=[], transitions=[], initial_status=action)
            totals['new_tasks'] += action == 'departed'
        if key not in tasks:
            raise ValueError(f'Missing transition origin: {key}')
        task = tasks[key]
        task['transitions'].append(row)
        if action == 'return_successor':
            task['history'].append(row)
        elif action == 'retreat_received' or (action == 'city_received' and
                                              (row['journey_index'] or row.get('journey_status')=='returning' or
                                               task['initial_status'] in ('returning','battle_return_departed'))):
            task['returned'].append(row)
        elif action in ('city_received','settlement_founded'):
            task['received'].append(row)
    for bill,event in track['meals']:
        if bill['unit_kind'] != 'march':
            continue
        key = bill['owner'],bill['unit']
        task = tasks[key]
        j = key, bill['start']
        if bill['retreat_after'] and not bill['retreat_before']:
            task['retreat'].append(bill['tick'])
        if bill['status'] == 'returning':
            task['actual_return_meals'].append(dict(tick=bill['tick'],paid=bill['paid'],missing=event['missing_grain'],
                                                   lost=event['losses'],moved=bill['moved']))
            if event['reached_route_endpoint']:
                task['returned_physical'].append(bill['tick'])
        if bill['status'] != 'outbound':
            previous_phase[j] = bill['status']
            continue
        if j in originally_arrived:
            continue
        prior = streak.get(j,0) if previous_phase.get(j)=='outbound' else 0
        if prior and bill['tick'] != clock[j]+1:
            raise ValueError(f'Missing zero-motion day at {key}, {bill["tick"]}')
        streak[j] = 0 if bill['moved'] else prior+1
        clock[j], previous_phase[j] = bill['tick'], 'outbound'
        totals['outbound_stagnation'] += streak[j]>=settings['policy']['stagnation_from_day']
        totals['outbound_fed_zero'] += not bill['moved'] and not bill['missing_scaled']
        totals['outbound_movement'] += bool(bill['moved'])
        if event['reached_route_endpoint']:
            task['physical'].append(bill['tick'])
            originally_arrived.add(j)
            totals['outbound_physical'] += 1
    groups = dict(handoff_validated=[], early_open=[], unknown_terminal=[])
    for key,task in tasks.items():
        task['open'] = terminal_map.get(key)
        task['closed_as'] = (task['transitions'][-1]['action'] if task['transitions'] else None)
        ordinary = task['identity'][-1] in ('attack','transfer') and task['initial_status']!='battle_return_departed'
        totals['outbound_received'] += bool(ordinary and task['received'])
        for decision in task['affected']:
            if decision['decision'] in ('return_started','received_here') and not task['returned']:
                groups['early_open'].append(dict(key=key,tick=decision['tick']))
            if decision['decision'] in ('return_started','received_here') and task['returned']:
                receipt = task['returned'][-1]
                if receipt['tick'] < decision['tick']:
                    raise ValueError(f'Early return links to an earlier receipt: {key}')
            if decision['decision']=='wait':
                for handoff in handoffs:
                    if (handoff['army']==key[1] and handoff['convoy']==decision['chosen_convoy']
                            and handoff['tick']>decision['tick'] and handoff['city']==decision['city']):
                        groups['handoff_validated'].append(dict(key=key,decision=decision['tick'],handoff=handoff))
        actual = [r['tick'] for r in task['received'] + task['returned']]
        task['responsibility'] = dict(from_tick=start_tick if task['carried'] else task['identity'][1],
            to_tick=max(actual) if actual else end_tick, right_censored=not actual and task['open'] is not None)
        if (task['open'] is None and task['closed_as'] in (None,'departed','return_successor')
                and not terminal['open_battle']):
            groups['unknown_terminal'].append(key)
    totals['retreat_requests'] = sum(len(t['retreat'])+sum(d['decision'] in ('return_started','received_here')
                                      for d in t['affected']) for t in tasks.values())
    totals['return_started'] = sum(len(t['history']) for t in tasks.values())
    totals['return_physical'] = sum(len(t['returned_physical']) for t in tasks.values())
    totals['return_received'] = sum(len(t['returned']) for t in tasks.values())
    totals['active_factions'] = len(terminal['live_factions'])
    totals['convoy_cargo_loss'] = totals['cargo_grain_lost']
    return dict(costs=dict(totals),cities={k:dict(v) for k,v in track['city_totals'].items()},
                city_rows=track['city_rows'],tasks=list(tasks.values()),**groups,audit=track['audit'],
                carried_requests=opening['observed_open_requests'],
                relief_events=[r for r in ledger if r['kind'] in ('relief_handoff','relief_cancelled','relief_replanned',
                         'military_request','military_close','request_status') or 'military_grain' in r['kind']])


def task_pairs(control, candidate):
    def grouped(rows):
        out = defaultdict(list)
        for row in rows:
            out[identity(*row['identity'])].append(row)
        return out
    left, right = grouped(control['tasks']), grouped(candidate['tasks'])
    pairs = []
    for key,rows in left.items():
        if not any(t['physical'] or t['received'] for t in rows):
            continue
        matches = right.get(key,[])
        if len(rows)!=1 or len(matches)>1:
            pairs.append(dict(identity=key,status='ambiguous'))
        elif not matches:
            pairs.append(dict(identity=key,status='missing'))
        else:
            old,new = rows[0],matches[0]
            good = (not old['physical'] or new['physical']) and (not old['received'] or new['received'])
            pairs.append(dict(identity=key,status='matched' if good else 'incomplete',
                              reference=old['responsibility'],candidate=new['responsibility']))
    return pairs


def compare(settings, tracks, control, natural=False):
    regressions, improvements, city_gain, missing = [], [], [], []
    pairs = {}
    for case, options in settings['cases'].items():
        old, new = tracks[case][control], tracks[case]['D']
        for name in settings['metrics']['costs']:
            a, b = (t['costs'].get(name,0) for t in (old,new))
            if b>a:
                regressions.append([case,name,a,b])
            if b<a and name in settings['metrics']['strict_march']:
                improvements.append([case,name,a,b])
        for city in sorted(old['cities'].keys() | new['cities'].keys()):
            for name in settings['metrics']['per_city']:
                a,b = (t['cities'].get(city,{}).get(name,0) for t in (old,new))
                if b>a:
                    regressions.append([case,city,name,a,b])
                elif b<a and city==options['target']:
                    city_gain.append([case,city,name,a,b])
        if natural:
            for name in settings['metrics']['natural_activity']:
                a,b = (t['costs'].get(name,0) for t in (old,new))
                if b<a:
                    regressions.append([case,name,a,b])
        pairs[case] = task_pairs(old,new)
        for pair in pairs[case]:
            if pair['status']=='ambiguous':
                missing.append([case,pair['identity'],'ambiguous'])
            elif pair['status']!='matched':
                regressions.append([case,pair['identity'],pair['status']])
        for responsibility in new['early_open']:
            missing.append([case,'new open retreat',responsibility])
        for arm in (old,new):
            if arm['unknown_terminal']:
                missing.append([case,'unexplained terminal identity',arm['unknown_terminal']])
    if not improvements:
        regressions.append(['no strict actual military improvement'])
    if control=='P' and improvements and not any(
            task['returned'] and any(d['decision'] in ('received_here','return_started') for d in task['affected'])
            for case in tracks.values() for task in case['D']['tasks']):
        missing.append(['no recorded 307 effect, execution and legal reception chain'])
    if control=='B' and not natural and not city_gain:
        regressions.append(['no strict Fufeng/Jiameng improvement'])
    return dict(status='rejected' if regressions else 'inconclusive' if missing else 'passed',
                regressions=regressions,unresolved=missing,strict_improvements=improvements,target_city_gains=city_gain,
                tasks=pairs,
                closure='inconclusive' if any(tracks[k]['D']['early_open'] for k in tracks) else 'passed')


def timing(settings, data, sha):
    limits = settings['performance']
    out={}
    for case in settings['cases']:
        by_arm={}
        for arm in ('P','D'):
            row=read(data/'performance'/case/f'{arm}.json')
            samples=[s for s in row['samples'] if not s['warmup']]
            if (row['status']!='complete' or row['protocol_sha256']!=sha or
                    len(row['samples'])!=limits['warmups']+limits['samples'] or len(samples)!=limits['samples'] or
                    len({s['world'] for s in samples})!=1):
                raise ValueError(f'Unsealed performance samples: {case} {arm}')
            by_arm[arm]=dict(cpu_median=median(s['cpu'] for s in samples),max_rss=max(s['rss_bytes'] for s in samples),
                             samples=samples)
        ratio=by_arm['D']['cpu_median']/by_arm['P']['cpu_median']
        rss=by_arm['D']['max_rss']-by_arm['P']['max_rss']
        out[case]=dict(status='passed' if ratio*100<=limits['cpu_median_max_ratio_percent']
                       and rss<=limits['rss_max_delta_bytes'] else 'rejected',cpu_ratio=ratio,rss_delta_bytes=rss,
                       arms=by_arm)
    return out


def evaluate(repo, data, output, stage):
    protocol = Path(__file__).with_name('protocol.json')
    settings=read(protocol)
    protocol_sha=sha256(protocol.read_bytes()).hexdigest()
    sys.path.insert(0,str(repo/'tools/economy-balance'))
    from v305_verify import read_save
    sys.path.insert(0,str(Path(__file__).parent))
    from v307_observation_format import frozen_tracks
    with TemporaryDirectory() as tmp:
        reference = settings['archives']['v3062']
        audit = pinned_tool(repo,reference,'summary/sources/evaluate_v3062.py',Path(tmp))
        tracks = frozen_tracks(audit,read_save,repo,data,settings,protocol_sha,stage)
    reports = {case:{arm:window(track,settings) for arm,track in arms.items()} for case,arms in tracks.items()}
    timing_report = timing(settings,data,protocol_sha) if stage=='local' else None
    control = ('P','B') if stage=='local' else ('B',)
    results = {arm:compare(settings,reports,arm,natural=stage=='natural') for arm in control}
    admissible=all(r['status']=='passed' and r['closure']=='passed' for r in results.values())
    if timing_report:
        admissible &= all(row['status']=='passed' for row in timing_report.values())
    output.mkdir(parents=True,exist_ok=True)
    write(output/f'{stage}-window.json',reports)
    write(output/f'{stage}-gates.json',
          dict(protocol_sha256=protocol_sha,stage=stage,data='passed',comparisons=results,performance=timing_report,
               natural_allowed=admissible if stage=='local' else None))


if __name__ == '__main__':
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('repo',type=Path)
    cli.add_argument('data',type=Path)
    cli.add_argument('output',type=Path)
    cli.add_argument('--stage',choices=['local','natural'],default='local')
    args=cli.parse_args()
    evaluate(args.repo.resolve(),args.data.resolve(),args.output.resolve(),args.stage)
