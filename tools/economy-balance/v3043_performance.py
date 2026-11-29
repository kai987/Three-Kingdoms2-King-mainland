"""Measure spare-book selection and active physical transport on the same host."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from contextlib import ExitStack
from copy import deepcopy
import gzip
import json
from math import ceil
import os
from pathlib import Path
import platform
import resource
from statistics import median
import subprocess
import sys
from time import perf_counter, process_time
from unittest.mock import patch

from common import Catalog, HeadlessCampaign, ROOT, TOOL_ROOT, git, to_json
from remake import grain_units, logistics_strategy, transport_infrastructure as wharf
from remake.campaign import digest
from v302_audit import Audit
from v3042_experiments import fixed_side, log, open_stream
from v3043_observe import protocol
from v3043_verify import check, csv_file, read_json, sha

sys.path.insert(0,str(TOOL_ROOT/'tests'))
from test_remake_transport_infrastructure import D2, SOURCE, TARGET, advance, current, order, world

ACTIVE_ARMS=('old_unobserved','same_rules_unobserved','same_rules_observed','new_choice_unobserved')
IDLE_ARMS=('S0','S1','S2','C0','C1','C2')
POINTS=dict(moving_and_partly_stored='partly-stored',two_chains_one_berth='berth-contention',
            warehouse_reserved_near_limit='reservation-limit',waiting_cancel_return='cancel-at-bank')


def save(path,game):
    with gzip.open(path,'wt',encoding='utf-8',compresslevel=2) as stream:
        json.dump(game.export_save(compact=True),stream,ensure_ascii=False,separators=(',',':'))


def fixtures(folder):
    folder.mkdir(parents=True,exist_ok=True)
    authored=world(transport_capacity_rules_version=303,transport_capacity_options=D2)
    payload,_=order(authored,[4000],origin=SOURCE)
    authored.command(wharf.COMMAND,payload,authored.revision)
    save(folder/'first-moving.save.json.gz',authored)
    advance(authored)
    saved=folder/'partly-stored.save.json.gz'
    # Use the distinct large outbound fixture for genuine partial storage.
    single=world()
    payload,_=order(single,[6500,6500])
    single.command(wharf.COMMAND,payload,single.revision)
    advance(single)
    check(current(single)['balances']['bank0'] and current(single)['balances']['cargo'],saved)
    save(saved,single)
    cancelled=world()
    cancelled.load_save(read_compressed(saved),cancelled.revision)
    cancelled.command(wharf.COMMAND,dict(action='cancel',id=1),cancelled.revision)
    save(folder/'cancel-at-bank.save.json.gz',cancelled)
    payload,q=order(authored,[12000],origin=TARGET)
    authored.command(wharf.COMMAND,payload,authored.revision)
    check(q['queue_days']>0 and max(wharf._reserved(authored.state,bank) for bank in q['banks'])==16000,
          'Fixture did not fill reservations')
    save(folder/'berth-contention.save.json.gz',authored)
    limit=world(transport_capacity_rules_version=303,transport_capacity_options=D2)
    for origin,load in [(SOURCE,12000),(TARGET,4000)]:
        payload,_=order(limit,[load],origin=origin)
        limit.command(wharf.COMMAND,payload,limit.revision)
        if origin==SOURCE:
            advance(limit)
    check(wharf._reserved(limit.state,'wharf-badong')==16000,'Source reservation is not at capacity')
    save(folder/'reservation-limit.save.json.gz',limit)
    return {p.name:sha(p) for p in sorted(folder.iterdir()) if p.suffix=='.gz'}


def read_compressed(path):
    with gzip.open(path,'rt',encoding='utf-8') as stream:
        return json.load(stream)


class WarehouseStream:
    def __init__(self,sink,counts):
        self.sink,self.counts=sink,counts

    def writerow(self,row):
        self.counts['warehouse_posting']+=1
        log(self.sink,'warehouse_posting',row)


def active_sample(args):
    setup=protocol()['performance']
    case=args.sample
    arm=args.arm
    raw=read_compressed(args.input)
    game=HeadlessCampaign(Catalog(ROOT/'game/data/campaigns/227-02.json'),record_journal=False)
    game.load_save(raw,0)
    if arm=='new_choice_unobserved':
        game.state.extension[wharf.FIELD]=wharf.COST_VERSION
    game.validate(game.state)
    opening_tasks=len(list(wharf.jobs(game.state)))
    warm=HeadlessCampaign(game.catalog,record_journal=False)
    warm.state=deepcopy(game.state)
    advance(warm,setup['warmup'])
    counts=Counter()
    observed=arm=='same_rules_observed'
    marks=[]
    start=perf_counter()
    before=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    search_calls=0
    # The engine's actual _travel_path entry is counted only in this
    # measurement, with identical instrumentation in all arms.
    call=HeadlessCampaign._travel_path

    def search(campaign,*params,**kw):
        nonlocal search_calls
        search_calls+=1
        return call(campaign,*params,**kw)

    def record(kind,row):
        counts[kind]+=1
        log(rows,kind,row)

    with ExitStack() as stack:
        stack.enter_context(patch.object(HeadlessCampaign,'_travel_path',search))
        audit=None
        if observed:
            rows=open_stream(stack,args.output.with_suffix('.ledger.jsonl.gz'))
            audit=Audit(WarehouseStream(rows,counts),ordered=True,channels=True)
            stack.enter_context(audit.install())
            stack.enter_context(wharf.observing(record))
            stack.enter_context(logistics_strategy.observing(record))
        for _ in range(setup['turns']):
            wall,cpu=perf_counter(),process_time()
            if audit:
                with audit.command(game,'settlement'):
                    game.state=deepcopy(game.state)
                    advance(game)
                check(audit.errors==0,'Active observer audit does not balance')
            else:
                game.state=deepcopy(game.state)
                advance(game)
            with grain_units.using(game.state):
                stats={row['id']:row['metrics'] for row in [*wharf.jobs(game.state),
                      *game.state.extension[wharf.POOL]['history']]}
            marks.append(dict(cpu=process_time()-cpu,wall=perf_counter()-wall,tasks=len(list(wharf.jobs(game.state))),
                              metrics=stats))
    serialization_start=process_time()
    terminal=game.export_save(compact=True)
    save_bytes=len(json.dumps(terminal,ensure_ascii=False,separators=(',',':')).encode())
    serialize_cpu=process_time()-serialization_start
    domain=game.to_dict()
    domain['extension'].pop(wharf.FIELD)
    after=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    peak=after if sys.platform=='darwin' else after*1024
    return dict(sample=case,arm=arm,engine=git('rev-parse','HEAD').decode().strip(),
                input_sha256=sha(args.input),save_bytes=save_bytes,serialize_cpu=serialize_cpu,
                peak_memory_bytes=peak,peak_memory_delta_bytes=max(0,after-before)*(1 if sys.platform=='darwin' else 1024),
                measured_total_wall=perf_counter()-start,turns=marks,route_search_calls=search_calls,
                opening_tasks=opening_tasks,
                counters=dict(counts),ledger_bytes=args.output.with_suffix('.ledger.jsonl.gz').stat().st_size if observed else 0,
                terminal=digest(domain),rng=domain['rng'])


def idle_sample(args):
    group=args.arm
    cfg=protocol()['groups'][group]
    row=read_json(args.manifest)
    sample=next(item for item in row if item['label']==args.sample)
    # Warm the same source paths and reset the campaign from the same file.
    variant='N3' if group.startswith('C') else 'N1'
    version=cfg['facility_version']
    path=args.input
    estimates=(sample,path,cfg['base'],0)
    fixed_side(('performance',estimates,variant,args.output.parent/'warm'),facility_version=version)
    measured=fixed_side(('performance',estimates,variant,args.output.parent/'timing'),facility_version=version)
    return dict(sample=args.sample,arm=group,engine=git('rev-parse','HEAD').decode().strip(),
                input_sha256=sha(path),route_search_calls=measured['route_search_calls'],
                candidates=measured['candidate_routes'],forecast_calls=measured['estimate_calls'],
                peak_memory_bytes=measured['peak_memory_bytes'],
                turns=[dict(cpu=cpu,wall=wall) for cpu,wall in zip(measured['cpu'],measured['wall'],strict=True)],
                terminal=measured['final'],rng=measured['final']['rng'])


def quantiles(values):
    values=sorted(values)
    return dict(p50=median(values),p95=values[ceil(len(values)*.95)-1],
                p99=values[ceil(len(values)*.99)-1],maximum=values[-1])


def test_matrix(args):
    out=args.output
    out.mkdir(parents=True,exist_ok=True)
    setup=protocol()['performance']
    inputs=out/'inputs'
    frozen=fixtures(inputs)
    references=read_json(args.archive/'summary/checks/replay-inputs.json')
    sample_files={key:inputs/(stem+'.save.json.gz') for key,stem in POINTS.items()}
    for label in setup['old_samples']:
        record=next(row for row in references if row['label']==label)
        path=args.archive/'inputs'/record['file']
        check(sha(path)==record['sha256'],record)
        sample_files[label]=path
    to_json(out/'plan.json',dict(settings=setup,host=platform.uname()._asdict() | {'node':None},
        inputs={name:sha(path) for name,path in sample_files.items()},generated=frozen,
        warmup_detail='An isolated pass of one turn for physical cases and one full replay for old checkpoints'))
    measured=[]
    for repeat in range(setup['repeats']):
        for sample,path in sample_files.items():
            active=sample in POINTS
            arms=ACTIVE_ARMS if active else IDLE_ARMS
            for arm in arms[repeat%len(arms):]+arms[:repeat%len(arms)]:
                result=out/'raw'/sample/f'{repeat:02d}-{arm}.json'
                if not result.is_file():
                    result.parent.mkdir(parents=True,exist_ok=True)
                    engine=args.old_engine if arm=='old_unobserved' else ROOT
                    env=dict(os.environ,TK2_OBSERVER_RUNTIME_ROOT=str(engine),MARCH_CORE_BACKEND='rust')
                    command=[sys.executable,'-B',__file__,'sample',str(result),'--sample',sample,'--arm',arm,
                             '--input',str(path),'--manifest',str(args.archive/'summary/checks/replay-inputs.json')]
                    subprocess.run(command,env=env,check=True)
                row=read_json(result)
                check(row['input_sha256']==sha(path),result)
                measured.append(dict(row,repeat=repeat))
        print(f"Completed performance repeat {repeat+1}/{setup['repeats']}",flush=True)
    groups=defaultdict(list)
    for row in measured:
        groups[row['sample'],row['arm']].append(row)
    sample_stats=[]
    for (sample,arm),rows in sorted(groups.items()):
        cpu=[t['cpu'] for row in rows for t in row['turns']]
        wall=[t['wall'] for row in rows for t in row['turns']]
        sample_stats.append(dict(sample=sample,arm=arm,repeats=len(rows),turn_samples=len(cpu),
            **{'cpu_'+key:v for key,v in quantiles(cpu).items()},
            **{'wall_'+key:v for key,v in quantiles(wall).items()},
            peak_memory=max(row['peak_memory_bytes'] for row in rows),
            route_search_calls=sum(row['route_search_calls'] for row in rows),
            gzip_bytes=sum(row.get('ledger_bytes',0) for row in rows),
            save_bytes=max(row.get('save_bytes',0) for row in rows)))
    pairs=[]
    for sample in sample_files:
        arms=(('old_unobserved','same_rules_unobserved'),('same_rules_unobserved','same_rules_observed'),
              ('same_rules_unobserved','new_choice_unobserved')) if sample in POINTS else (
              ('S0','S1'),('S1','S2'),('C0','C1'),('C1','C2'),('S0','C2'))
        for a,b in arms:
            old,new=(next(r for r in sample_stats if (r['sample'],r['arm'])==(sample,arm)) for arm in (a,b))
            equivalent=all((r['terminal'],r['rng'])==(t['terminal'],t['rng'])
                           for r,t in zip(groups[sample,a],groups[sample,b],strict=True))
            if sample in POINTS:
                check(equivalent,(sample,a,b,'active physical state or RNG differs'))
            p95=(new['cpu_p95']/old['cpu_p95']-1)*100
            pairs.append(dict(sample=sample,baseline=a,candidate=b,p95_change_pct=p95,
                old_cpu_p95=old['cpu_p95'],new_cpu_p95=new['cpu_p95'],equivalent=equivalent,
                warning=p95>setup['p95_warning_pct']))
    csv_file(out/'performance.csv',sample_stats)
    csv_file(out/'performance-pairs.csv',pairs)
    to_json(out/'performance-status.json',dict(status='pass',comparisons=len(pairs),
            warning_rows=sum(row['warning'] for row in pairs),cpu_p99_is_max=True))


def main():
    parser=ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest='mode',required=True)
    matrix=subs.add_parser('matrix')
    matrix.add_argument('output',type=Path)
    matrix.add_argument('--archive',type=Path,required=True)
    matrix.add_argument('--old-engine',type=Path,required=True)
    sample=subs.add_parser('sample')
    sample.add_argument('output',type=Path)
    sample.add_argument('--arm',required=True)
    sample.add_argument('--sample',required=True)
    sample.add_argument('--input',type=Path,required=True)
    sample.add_argument('--manifest',type=Path,required=True)
    args=parser.parse_args()
    if args.mode=='matrix':
        test_matrix(args)
    else:
        to_json(args.output,active_sample(args) if args.sample in POINTS else idle_sample(args))


if __name__=='__main__':
    main()
