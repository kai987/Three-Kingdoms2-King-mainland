"""Run or recompute the bounded V3053 same-engine performance trial."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
import json
from pathlib import Path
from statistics import mean, median
import subprocess
import sys

from v3051_verify import save
from v305_verify import check, csv_file, read_json, sha

PROBES = ('north-snow', 'chibi-late', 'guangling-211')
VERSIONS = (3052, 3053)
REPEATS = 10


def run(raw, history, output):
    from v3052_perf import sample
    from v305_performance import probe_spec
    from v305_observe import identity
    src=identity()
    check(src['host']['backend']=='rust',src['host'])
    specs=[]
    for name in PROBES:
        arm={}
        for version in VERSIONS:
            spec=dict(probe=name,version=version,capture='counts')
            if name=='guangling-211':
                opening=raw/'boundaries/guangling-211/opening.save.json.gz'
                spec.update(scenario='208-10',strategy=211,input=str(opening),
                            input_sha256=sha(opening),probe_class='active')
            else:
                case=probe_spec(history,name,'B2')
                spec.update(case=dict(case,road_rules=version),probe_class='fixed')
            arm[version]=spec
        specs.append(arm)
    output.mkdir(parents=True,exist_ok=False)
    save(output/'protocol.json',dict(source=src, arms=specs,repeats=REPEATS,
        workflow='single process at a time, warm once, reopen same snapshot, measure three commands',
        contrast='3052 and 3053 of the identical engine, same count observer and same native backend',
        flush='no workload stream in count mode; mixed save and ingestion not timed as CPU'))
    for repeat in range(REPEATS):
        for arm in specs:
            for version in VERSIONS[::1 if repeat%2==0 else -1]:
                filename=f"{arm[version]['probe']}-{version}-{repeat+1:02d}.json"
                result=subprocess.run([sys.executable,'-B',__file__,'sample',str(output),json.dumps(arm[version])],
                                      capture_output=True,text=True)
                check(result.returncode==0,(filename,result.stderr))
                save(output/filename,json.loads(result.stdout))


def summarize(raw, out):
    data=defaultdict(list)
    for path in sorted(raw.glob('*.json')):
        if path.name=='protocol.json':
            continue
        row=read_json(path)
        spec=row['spec']
        check(len(row['samples'])==3,path)
        data[spec['probe'],spec['version']].append(row)
    results={}
    unique=set()
    for name in PROBES:
        for version in VERSIONS:
            runs=data[name,version]
            check(len(runs)==REPEATS,(name,version,len(runs)))
            check(len({(r['state_checksum'],json.dumps(r['rng'],sort_keys=True)) for r in runs})==1,(name,version))
            counts=Counter()
            for r in runs:
                identity=r['pid'],r['started_utc']
                check(identity not in unique,identity)
                unique.add(identity)
                counts.update(r['counts'])
            check(sum(counts.values())>0,(name,version,'inactive probe'))
            if name=='guangling-211':
                check(counts['decision:start_return']>=REPEATS,(version,counts))
            cpu=sorted(s['cpu'] for r in runs for s in r['samples'])
            wall=sorted(s['wall'] for r in runs for s in r['samples'])
            nearest_rank=(95*len(cpu)+99)//100-1
            limit=10 if runs[0]['spec']['probe_class']=='active' else 3
            item=dict(probe=name,version=version,processes=len(runs),turns=len(cpu),
                mean_cpu=mean(cpu),p50_cpu=median(cpu),p95_cpu=cpu[nearest_rank],max_cpu=max(cpu),
                mean_wall=mean(wall),p50_wall=median(wall),p95_wall=wall[nearest_rank],max_wall=max(wall),
                max_rss_mib=max(r['peak_mib'] for r in runs),max_save_bytes=max(r['save_bytes'] for r in runs),
                max_serialization_cpu=max(r['serialization_cpu'] for r in runs),
                max_serialization_wall=max(r['serialization_wall'] for r in runs),
                compression_flush_close_wall=None,flush_scope='count-only; no compressed trace produced',
                counts=dict(counts),p95_cpu_limit=limit)
            item['absolute_ok']=item['p95_cpu']<=limit and item['max_rss_mib']<=512
            results[name,version]=item
    for key,v in results.items():
        old=results[key[0],3052]
        for column in ('mean_cpu','p95_cpu'):
            ratio=100*(v[column]/old[column]-1)
            v[column+'_change_percent']=ratio
            v[column+'_strict_warning']=ratio>30
    out.mkdir(parents=True,exist_ok=True)
    csv_file(out/'performance.csv',results.values())
    save(out/'performance.json',list(results.values()))


def main():
    cli=ArgumentParser(description=__doc__)
    modes=cli.add_subparsers(dest='action',required=True)
    runner=modes.add_parser('run')
    for name in ('historical','fixtures','output'):
        runner.add_argument(name,type=Path)
    report=modes.add_parser('summarize')
    report.add_argument('raw',type=Path)
    report.add_argument('output',type=Path)
    one=modes.add_parser('sample')
    one.add_argument('output',type=Path)
    one.add_argument('spec',type=json.loads)
    args=cli.parse_args()
    if args.action=='sample':
        from v3052_perf import sample
        print(json.dumps(sample(args.spec,args.output)))
    elif args.action=='run':
        run(args.historical,args.fixtures,args.output)
    else:
        summarize(args.raw,args.output)


if __name__=='__main__':
    main()
