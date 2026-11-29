"""Measure actual safety choices and released-escort dispatch alongside the V305 probes."""
from argparse import ArgumentParser
from collections import Counter
from contextlib import ExitStack, nullcontext
import gzip
import json
from pathlib import Path
import resource
from statistics import median
import subprocess
import sys
from time import monotonic, process_time
from unittest.mock import patch

from common import ROOT, Catalog, HeadlessCampaign, to_json
from remake import logistics, logistics_strategy, strategic_ai
from v305_observe import Recorder, identity, save, strategy
from v305_verify import check, csv_file, sha
from v3051_validation import grain_only_reuse, load_opening, plan


def checkpoints(reference, out, reused_escort):
    out.mkdir(parents=True,exist_ok=True)
    roster=[]
    profiles=(('safety_jiameng',plan()['entries'][0]),('safety_guangling',plan()['entries'][2]))
    for name,spec in profiles:
        for group in ('B0','B1','B2'):
            scenario,ai=spec['scenario'],spec['ai']
            prefix=f'{group}-{scenario}-2026-{ai}'
            original=reference/'raw/matrix'/prefix/'opening.save.json.gz'
            manifest=json.loads((original.parent/'identity.json').read_bytes())
            begun=HeadlessCampaign(Catalog(ROOT/'game/data/campaigns'/f'{scenario}.json'),record_journal=False)
            with strategy(ai):
                load_opening(begun,original,manifest['sha256'][original.name],3051 if group!='B0' else None)
                while begun.state.turn<spec['tick']//10:
                    begun.command('observe_turn',{},begun.revision)
                target=out/f'{name}-{group}.save.json.gz'
                save(begun,target)
                roster.append(dict(probe=name,group=group,scenario=scenario,ai=ai,first_turn=begun.state.turn,
                    input=str(target),input_sha256=sha(target),source_sha256=sha(original),capture='counts'))
    original=reused_escort/'new-tail-march'/'release.save.json.gz'
    receipt=json.loads((original.parent/'identity.json').read_bytes())
    for group,capture in (('basic','counts'),('full_observer','full')):
        roster.append(dict(probe='reuse_escort',group=group,scenario='208-10',ai=211,first_turn=6,
            input=str(original),input_sha256=receipt['sha256'][original.name],capture=capture))
    return roster


def sample(case, output):
    counts=Counter()
    def signal(kind,row):
        if kind=='road_safety_decision':
            counts[row['action']]+=1
            counts['candidates']+=row.get('considered',len(row['alternatives']))
        elif kind in ('road_order','road_request','road_donor_filter'):
            counts[kind]+=1

    def build():
        game=HeadlessCampaign(Catalog(ROOT/'game/data/campaigns'/f"{case['scenario']}.json"),record_journal=False)
        load_opening(game,Path(case['input']),case['input_sha256'])
        return game

    samples=[]
    with strategy(case['ai']):
        warm=build()
        warm.command('observe_turn',{},warm.revision)
        del warm
        game=build()
        native=strategic_ai.run
        def choose(campaign,state,payload):
            if state.turn==case['first_turn']:
                offer,prepaid,_=grain_only_reuse(campaign,state,'xindu','poyang',291)
                logistics.dispatch(campaign,state,offer,'wu',emergency_grain=prepaid)
                counts['real_reuse']+=1
            return native(campaign,state,payload)
        hook=patch.object(strategic_ai,'run',choose) if case['probe']=='reuse_escort' else nullcontext()
        closed=0
        with ExitStack() as scope, hook:
            stream=None
            if case['capture']=='full':
                stream=scope.enter_context(gzip.open(output,'wt',compresslevel=3,encoding='utf-8'))
                recorder=Recorder(stream)
                scope.enter_context(recorder.installed())
                issue=lambda:recorder.command(game,'observe_turn',{})
            else:
                scope.enter_context(logistics_strategy.observing(signal))
                issue=lambda:game.command('observe_turn',{},game.revision)
            for _ in range(3):
                cpu,wall=process_time(),monotonic()
                issue()
                samples.append(dict(turn=game.state.turn,cpu=process_time()-cpu,wall=monotonic()-wall))
            wall=monotonic()
        closed=monotonic()-wall if stream else 0
        if stream:
            output.unlink()
        cpu,wall=process_time(),monotonic()
        outgoing=game.export_save(compact=True)
        size=len(json.dumps(outgoing,separators=(',',':')).encode())
        return dict(case=case,samples=samples,counts=counts,serial_cpu=process_time()-cpu,
            serial_wall=monotonic()-wall,terminal_bytes=size,terminal_checksum=outgoing['checksum'],flush_close_wall=closed,
            peak_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(1024**2 if sys.platform=='darwin' else 1024))


def report(output,rows):
    spec=plan()['performance']
    groups={}
    for row in rows:
        case=row['case']
        groups.setdefault((case['probe'],case['group']),[]).append(row)
    results=[]
    for (probe,group),records in groups.items():
        cpu=sorted(sample['cpu'] for record in records for sample in record['samples'])
        wall=sorted(sample['wall'] for record in records for sample in record['samples'])
        idx=(95*len(cpu)+99)//100-1
        counts=Counter()
        for record in records:
            counts.update(record['counts'])
        results.append(dict(probe=probe,group=group,samples=len(cpu),p50_cpu=median(cpu),p95_cpu=cpu[idx],
            max_cpu=cpu[-1],p50_wall=median(wall),p95_wall=wall[idx],max_wall=wall[-1],
            average_cpu=sum(cpu)/len(cpu),max_peak_mib=max(r['peak_mib'] for r in records),
            max_save_bytes=max(r['terminal_bytes'] for r in records),count=dict(counts),
            flush_close_wall=sum(r['flush_close_wall'] for r in records),
            serialize_cpu=sum(r['serial_cpu'] for r in records),serialize_wall=sum(r['serial_wall'] for r in records)))
    indexed={(row['probe'],row['group']):row for row in results}
    for row in results:
        base=indexed[row['probe'],'basic' if row['probe']=='reuse_escort' else 'B0']
        row['p95_percent_vs_control']=100*(row['p95_cpu']/base['p95_cpu']-1)
        row['mean_percent_vs_control']=100*(row['average_cpu']/base['average_cpu']-1)
        row['absolute_ok']=row['p95_cpu']<=spec['absolute_cpu']['active'] and row['max_peak_mib']<=spec['rss_mib']
    for probe in ('safety_jiameng','safety_guangling'):
        for version in ('B1','B2'):
            check(indexed[probe,version]['count'].get('start_return',0)>0,probe)
    basic=groups['reuse_escort','basic']
    full=groups['reuse_escort','full_observer']
    check(all(a['terminal_checksum']==b['terminal_checksum'] for a,b in zip(basic,full)),
          'Observation changed the defined reuse workload')
    csv_file(output/'performance-extra.csv',results)
    return results


def measure(output,reference,tail):
    settings=plan()['performance']
    captures=checkpoints(reference,output/'checkpoints',tail)
    source=identity()
    to_json(output/'plan.json',dict(source=source,policy=settings,captures=captures))
    rows=[]
    for repeat in range(settings['repeats']):
        offset=repeat%len(captures)
        for case in captures[offset:]+captures[:offset]:
            file=output/f"{case['probe']}-{case['group']}-{repeat+1:02d}.json"
            result=subprocess.run([sys.executable,'-B',__file__,'--one',json.dumps(case),
                                   '--scratch',str(file.with_suffix('.trace.gz'))],check=True,capture_output=True,text=True)
            result=json.loads(result.stdout)
            to_json(file,result)
            rows.append(result)
        print('Isolated supplementary repetition',repeat+1,flush=True)
    report(output,rows)


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--reference',type=Path)
    parser.add_argument('--tail',type=Path)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--one')
    parser.add_argument('--scratch',type=Path)
    args=parser.parse_args()
    if args.one:
        print(json.dumps(sample(json.loads(args.one),args.scratch)))
    else:
        measure(args.output,args.reference,args.tail)


if __name__=='__main__':
    main()
