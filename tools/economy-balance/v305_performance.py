"""Time real observer commands in isolated processes on frozen rescue workloads."""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path
import resource
from statistics import median
import subprocess
import sys
from time import monotonic, process_time

from common import TOOL_ROOT, to_json
from remake import domestic, grain_units, logistics, logistics_strategy, march_supply, route_safety, treasures
from v305_observe import identity, prepare, protocol, read, strategy
from v305_verify import csv_file, sha


def probe_spec(archive, name, group):
    case=dict(id=name,group=group,scenario='208-10',seed=2026,strategy=211)
    if name in protocol()['performance']['fixed']:
        row=protocol()['performance']['fixed_inputs'][name]
        path=archive/row['file']
        if sha(path)!=row['sha256']:
            raise ValueError(f'Frozen performance input changed: {name}')
        raw=read(path)
        case.update(scenario=raw['scenario'].removeprefix('mainland'),seed=raw['state']['seed'],
            strategy=raw['state']['extension']['ai_logistics_strategy_version'],
            start=raw['state']['turn'],input=str(path),input_sha256=row['sha256'])
    return case


def build(case):
    name=case['id']
    if case.get('input') or name=='routine':
        return prepare(case)[0]
    sys.path.insert(0,str(TOOL_ROOT/'tests'))
    from test_remake_transport_safety import MARCH_DONOR, MARCH_ORIGIN, OWNER, start
    game,_=start('march','observer',mode=protocol()['arms'][case['group']],weather=23,
                 version=case.get('road_rules',305))
    state=game.state
    home=state.cities[MARCH_DONOR]
    source=state.cities[MARCH_ORIGIN]
    with grain_units.using(state):
        if name=='rejected_candidates':
            state.cities['wujun'].grain+=home.grain
            home.grain=0
        elif name=='shared_resource':
            actor=logistics._eligible(game,state,source)[0]
            source.grain,home.grain=home.grain,source.grain
            game._queue_march(state,source,home,[actor],'transfer','land')
            row=state.extension['travel']['marches'][-1]
            book=row['supply']
            end=row['quote']['days']*route_safety.WORK//2
            weight=route_safety._scope(game,state,row['quote'],0,end,True)[1]
            loaded=route_safety._amount(state,march_supply.ration_units(state,[actor]),weight)+2
            home.grain+=source.grain+book['loaded']-loaded
            source.grain=0
            book.update(loaded=loaded,remaining=loaded)
        elif name=='changed_same_turn':
            if route_safety.mode(state)=='full':
                planner=route_safety.Planner(game,state)
                kind,row=planner.targets[0]
                if not planner.offers(kind,row,automatic=False):
                    raise ValueError('Expected a feasible offer before committing ordinary transport')
            actor=logistics._eligible(game,state,home)[0]
            logistics.dispatch(game,state,dict(source=MARCH_DONOR,target='jianan',officers=[actor],
                route_mode='land',cargo=dict(gold=0,grain=100,reserves=0)),OWNER)
    with grain_units.using(state):
        domestic.synchronize(game,state)
        treasures.synchronize(game,state)
        game.validate(state)
    return game


def sample(case):
    plan=protocol()['performance']
    audit=Counter()
    def receive(kind,row):
        if kind=='road_planner':
            audit.update(objects=row['opportunities'],route_searches=row['searches'],
                         candidates=row['candidates'],feasible=row['viable'])
            audit.update({f'reject_{key}':val for key,val in row['rejected'].items()})
        elif kind in ('road_order','road_cancel','road_handoff','road_evacuation','road_safety_decision'):
            audit[kind]+=1
            if kind=='road_safety_decision':
                audit['reception_candidates']+=row.get('considered',len(row['alternatives']))
                audit[row['action']]+=1
    with strategy(case['strategy']):
        warm=build(case)
        for _ in range(plan['warmup_turns']):
            warm.command('observe_turn',{},warm.revision)
        del warm
        game=build(case)
        draws=game.state.rng.draws
        samples=[]
        for _ in range(plan['turns_per_probe']):
            cpu,wall=process_time(),monotonic()
            with logistics_strategy.observing(receive):
                game.command('observe_turn',{},game.revision)
            samples.append(dict(turn=game.state.turn,cpu=process_time()-cpu,wall=monotonic()-wall))
        cpu,wall=process_time(),monotonic()
        state=game.export_save(compact=True)
        length=len(json.dumps(state,ensure_ascii=False,separators=(',',':')).encode())
        return dict(case=case,samples=samples,counts=dict(audit),rng_before=draws,rng_after=game.state.rng.draws,
            peak_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(1024**2 if sys.platform=='darwin' else 1024),
            serial_cpu=process_time()-cpu,serial_wall=monotonic()-wall,terminal_bytes=length,
            terminal_checksum=state['checksum'])


def measure(path,archive,*,repeats=None,road_rules=None):
    report=protocol()['performance']
    repeats=report['repeats'] if repeats is None else repeats
    source=identity()
    path.mkdir(parents=True,exist_ok=True)
    to_json(path/'plan.json',dict(source=source,settings=report,repeats=repeats,road_rules=road_rules))
    names=report['fixed']+report['active']
    groups=list(protocol()['arms'])
    results=[]
    for i in range(repeats):
        order=groups[i%3:]+groups[:i%3]
        for name in names:
            for group in order:
                case=probe_spec(archive,name,group)
                if road_rules is not None:
                    case['road_rules']=road_rules
                spec=path/f'{name}-{group}-{i+1:02d}.json'
                if spec.exists():
                    item=json.loads(spec.read_bytes())
                    if item['source']!=source or item['case']!=case:
                        raise ValueError(f'Original performance specimen differs: {spec}')
                else:
                    completed=subprocess.run([sys.executable,'-B',__file__,'--one',json.dumps(case)],
                                             check=True,capture_output=True,text=True)
                    item=dict(json.loads(completed.stdout),source=source,repetition=i+1)
                    to_json(spec,item)
                results.append(item)
        print('Completed isolated repetition',i+1,flush=True)
    lines=[]
    for name in names:
        for group in groups:
            launched=[r for r in results if (r['case']['id'],r['case']['group'])==(name,group)]
            cpu=sorted(s['cpu'] for r in launched for s in r['samples'])
            wall=sorted(s['wall'] for r in launched for s in r['samples'])
            counts=Counter()
            for r in launched:
                counts.update(r['counts'])
            idx=(95*len(cpu)+99)//100-1
            lines.append(dict(probe=name,group=group,samples=len(cpu),p50_cpu=median(cpu),p95_cpu=cpu[idx],
                max_cpu=cpu[-1],p50_wall=median(wall),p95_wall=wall[idx],max_wall=wall[-1],
                max_peak_mib=max(r['peak_mib'] for r in launched),
                max_save_bytes=max(r['terminal_bytes'] for r in launched),
                serialize_cpu=sum(r['serial_cpu'] for r in launched),
                serialize_wall=sum(r['serial_wall'] for r in launched),
                **dict.fromkeys(('objects','route_searches','candidates','feasible','road_order','road_cancel'),0)|dict(counts)))
    index={(row['probe'],row['group']):row for row in lines}
    for row in lines:
        ratio=row['p95_cpu']/index[row['probe'],'B0']['p95_cpu']-1
        limit=report['p95_budget_seconds']['fixed' if row['probe'] in report['fixed'] else 'active']
        row.update(rel_p95_pct=round(ratio*100,3),warning=ratio*100>report['probe_p95_warning'],
                   absolute_ok=row['max_peak_mib']<=report['peak_mib'] and row['p95_cpu']<=limit)
    csv_file(path/'performance-summary.csv',lines)
    if repeats==report['repeats']:
        legal=index['legal_dispatch','B2']
        check=legal['road_order']>0 and all(index[name,'B2']['route_searches']>0
            for name in ('legal_dispatch','rejected_candidates','shared_resource','changed_same_turn'))
        to_json(path/'performance-status.json',dict(measured=True,real_planning=check,
            absolute=all(row['absolute_ok'] for row in lines),
            relative_warnings=[dict(probe=row['probe'],group=row['group'],delta=row['rel_p95_pct'])
                               for row in lines if row['warning']]))


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path,nargs='?')
    parser.add_argument('--archive',type=Path)
    parser.add_argument('--road-rules',type=int,choices=(305,3051))
    parser.add_argument('--one')
    args=parser.parse_args()
    if args.one:
        print(json.dumps(sample(json.loads(args.one)),separators=(',',':')))
    elif args.output is not None and args.archive is not None:
        measure(args.output,args.archive,road_rules=args.road_rules)
    else:
        parser.error('Output and original archive are required')


if __name__=='__main__':
    main()
