"""Measure frozen V3052 probes with one fresh process per sample."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from contextlib import ExitStack, nullcontext
from datetime import datetime, timezone
import gzip
import json
import os
from pathlib import Path
import resource
from statistics import mean, median
import subprocess
import sys
from time import monotonic, process_time
from unittest.mock import patch

from common import to_json
from remake import logistics, logistics_strategy, route_safety, strategic_ai
from v305_observe import Recorder, identity, strategy
from v305_performance import build, probe_spec
from v305_verify import check, csv_file, events, read_save, sha
from v3051_validation import grain_only_reuse
from v3052_probe import DOCS, frozen, open_game


def specs(root,history):
    rows=[]
    for title in ('north-snow','chibi-late','legal_dispatch','rejected_candidates','shared_resource',
                  'changed_same_turn','routine'):
        for ver in (3051,3052):
            case=probe_spec(history,title,'B2')
            rows.append(dict(probe=title,version=ver,capture='counts',case=dict(case,road_rules=ver),
                             probe_class='fixed' if case.get('input') else 'active'))
    for title,scenario,ai in (('badong','208-10',211),('guangling-211','208-10',211),
                               ('guangling-212','208-10',212),('jiameng','263-05',211),
                               ('observer-transitions','208-10',211),('escort-reuse','208-10',211)):
        if title=='escort-reuse':
            path=root/'custody-rust'/'new-tail-march'/'release.save.json.gz'
            original=root/'references/v3051/raw/new-tail-rust/new-tail-march/release.save.json.gz'
            a,_,_=read_save(original)
            b,_,_=read_save(path)
            a['extension'][route_safety.FIELD]=b['extension'][route_safety.FIELD]
            check(a==b,'Escort probes require the same full legal released actor and mission history')
        elif title=='observer-transitions':
            path=root/'boundaries'/'badong'/'opening.save.json.gz'
        else:
            path=root/'boundaries'/title/'opening.save.json.gz'
        for version,capture in ((3052,'none'),(3052,'full')) if title=='observer-transitions' else (
                (3051,'counts'),(3052,'counts')):
            if title=='escort-reuse' and version==3051:
                path=original
            elif title=='escort-reuse':
                path=root/'custody-rust'/'new-tail-march'/'release.save.json.gz'
            rows.append(dict(probe=title,version=version,capture=capture,scenario=scenario,strategy=ai,
                input=str(path.absolute()),input_sha256=sha(path),probe_class='active'))
    return rows


def sample(spec,directory):
    capture=spec['capture']
    ver=spec['version']
    title=spec['probe']
    counts=Counter()

    def observe(kind,row):
        counts[kind]+=1
        if kind=='road_planner':
            counts['route_searches']+=row['searches']
            counts['candidates']+=row['candidates']
            counts['offers']+=row['viable']
            counts.update({f'reject:{key}':n for key,n in row['rejected'].items()})
        elif kind=='road_safety_decision':
            counts[f"decision:{row['action']}"]+=1
            counts['safety_options']+=row.get('considered',len(row['alternatives']))

    def opening():
        if 'case' in spec:
            return build(spec['case'])
        path=Path(spec['input'])
        check(sha(path)==spec['input_sha256'],path)
        game=open_game(spec['scenario'],path)
        if game.state.extension.get(route_safety.FIELD)!=ver:
            # Explicit laboratory arm selection: one field, same legal saved
            # snapshot and no duty/episode of the switched rule version.
            pool=game.state.extension[route_safety.POOL]
            check(not any(pool[k] for k in ('episodes','missions','history')),'Cannot switch an active duty')
            game.state.extension[route_safety.FIELD]=ver
            game.validate(game.state)
        return game

    def measure(game,capture):
        rows=[]
        stream=None
        closed=0
        with ExitStack() as stack:
            if capture=='full':
                path=directory/f'{os.getpid()}.trace.jsonl.gz'
                stream=stack.enter_context(gzip.open(path,'wt',compresslevel=3,encoding='utf-8'))
                recorder=Recorder(stream)
                stack.enter_context(recorder.installed())
                def issue():
                    recorder.command(game,'observe_turn',{})
            else:
                if capture=='counts':
                    stack.enter_context(logistics_strategy.observing(observe))
                def issue():
                    game.command('observe_turn',{},game.revision)
            for _ in range(3):
                cpu,wall=process_time(),monotonic()
                issue()
                rows.append(dict(turn=game.state.turn,cpu=process_time()-cpu,wall=monotonic()-wall))
            close_started=monotonic()
            if stream:
                check(not recorder.audit.errors,recorder.audit.errors)
        if stream:
            closed=monotonic()-close_started
            for row in events(path):
                if row['kind'].startswith('road_'):
                    observe(row['kind'],row)
            path.unlink()
        return rows,closed

    metadata=dict(pid=os.getpid(),started_utc=datetime.now(timezone.utc).isoformat(),spec=spec)
    prepare_wall=monotonic()
    with strategy(spec['case']['strategy'] if 'case' in spec else spec['strategy']):
        warm=opening()
        warm.command('observe_turn',{},warm.revision)
        del warm
        game=opening()
        prepare_wall=monotonic()-prepare_wall
        native=strategic_ai.run
        first=game.state.turn
        def reuse(campaign,state,payload):
            if state.turn==first:
                offer,prepaid,_=grain_only_reuse(campaign,state,'xindu','poyang',291)
                logistics.dispatch(campaign,state,offer,'wu',emergency_grain=prepaid)
                counts['real_escort_reuse']+=1
            return native(campaign,state,payload)
        with patch.object(strategic_ai,'run',reuse) if title=='escort-reuse' else nullcontext():
            rows,flush=measure(game,capture)
        peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(1024**2 if sys.platform=='darwin' else 1024)
        cpu,wall=process_time(),monotonic()
        exported=game.export_save(compact=True)
        length=len(json.dumps(exported,ensure_ascii=False,separators=(',',':')).encode())
    return dict(metadata,counts=dict(counts),samples=rows,preparation_and_warmup_wall=prepare_wall,
        serialization_cpu=process_time()-cpu,serialization_wall=monotonic()-wall,save_bytes=length,
        flush_close_wall=flush,peak_mib_through_advancement=peak,
        peak_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(1024**2 if sys.platform=='darwin' else 1024),
        state_checksum=exported['checksum'],rng=game.to_dict()['rng'])


def aggregate(samples,output,policy):
    grouped=defaultdict(list)
    for row in samples:
        spec=row['spec']
        grouped[spec['probe'],spec['version'],spec['capture']].append(row)
    results={}
    for (title,version,capture),rows in grouped.items():
        check(len(rows)==policy['repeats'],(title,version,capture))
        times=[t for record in rows for t in record['samples']]
        cpus=sorted(t['cpu'] for t in times)
        walls=sorted(t['wall'] for t in times)
        p95=(95*len(times)+99)//100-1
        counts=Counter()
        for line in rows:
            counts.update(line['counts'])
        classification=rows[0]['spec']['probe_class']
        results[title,version,capture]=dict(probe=title,version=version,capture=capture,probes=len(rows),
            observations=len(times),p50_cpu=median(cpus),p95_cpu=cpus[p95],max_cpu=max(cpus),mean_cpu=mean(cpus),
            p50_wall=median(walls),p95_wall=walls[p95],max_wall=max(walls),peak_mib=max(r['peak_mib'] for r in rows),
            average_setup_wall=mean(r['preparation_and_warmup_wall'] for r in rows),
            max_serialization_cpu=max(r['serialization_cpu'] for r in rows),
            max_serialization_wall=max(r['serialization_wall'] for r in rows),max_save_bytes=max(r['save_bytes'] for r in rows),
            max_flush_close_wall=max(r['flush_close_wall'] for r in rows),counts=dict(counts),
            p95_limit=policy['absolute_p95_cpu_seconds'][classification],peak_limit=policy['peak_mib'])
    for (name,version,capture),item in results.items():
        if name=='observer-transitions':
            base=results[name,3052,'none']
            if capture=='full':
                check([r['state_checksum'] for r in grouped[name,3052,'none']]==
                      [r['state_checksum'] for r in grouped[name,3052,'full']],name)
        else:
            base=results[name,3051,'counts']
        item.update(mean_percent=100*(item['mean_cpu']/base['mean_cpu']-1),
                    p95_percent=100*(item['p95_cpu']/base['p95_cpu']-1))
        item['warning_mean']=item['mean_percent']>100*policy['relative_cpu_alert_strict']
        item['warning_p95']=item['p95_percent']>100*policy['relative_cpu_alert_strict']
        item['absolute_ok']=item['p95_cpu']<=item['p95_limit'] and item['peak_mib']<=item['peak_limit']
    csv_file(output/'performance.csv',results.values())


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path)
    parser.add_argument('--history',type=Path)
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--single')
    args=parser.parse_args()
    if args.single:
        print(json.dumps(sample(json.loads(args.single),args.output)))
        return
    plan,fingerprint=frozen(DOCS/'protocol.json')
    policy=plan['performance']
    definitions=specs(args.root,args.history)
    args.output.mkdir(parents=True,exist_ok=False)
    to_json(args.output/'plan.json',dict(policy=policy,source=identity(),protocol=fingerprint,
        sampler_sha256=sha(Path(__file__)),cases=definitions,
        baseline='same machine 3051, same stored boundary, same counts capture; observer pair both 3052'))
    samples=[]
    for iteration in range(policy['repeats']):
        offset=iteration%len(definitions)
        for spec in definitions[offset:]+definitions[:offset]:
            file=args.output/f"{spec['probe']}-{spec['version']}-{spec['capture']}-{iteration+1:02d}.json"
            child=subprocess.run([sys.executable,'-B',__file__,'--single',json.dumps(spec),'--output',str(args.output)],
                                 check=True,capture_output=True,text=True)
            data=json.loads(child.stdout)
            to_json(file,data)
            samples.append(data)
        print(iteration+1,len(samples),flush=True)
    aggregate(samples,args.output,policy)


if __name__=='__main__':
    main()
