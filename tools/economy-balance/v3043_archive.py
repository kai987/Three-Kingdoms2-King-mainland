"""Stage V3043 admission evidence and portable raw bundles."""
from argparse import ArgumentParser
from collections import Counter
import csv
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

from common import ROOT, git, to_json
from v3043_observe import PROTOCOL, identity, protocol
from v3043_verify import check, check_files, csv_file, read_json, safe_path, sha, verify

TOOLS=Path(__file__).parent
PART_LIMIT=90*1024*1024


def passed(path, text):
    return path.is_file() and text in path.read_text(encoding='utf-8',errors='replace')


def gate(build):
    early=read_json(build/'preflight-verification/checks/independent-recompute.json')
    current=identity()
    for key in ('source_tree','game_tree','protocol_sha256'):
        check(current[key]==early['source'][key], (key,'preflight runtime or input differs'))
    for key,expected in early['source']['implementation'].items():
        check(current['implementation'][key]==expected, ('observational code changed',key))
    fixed=build/'checkpoints/summary/checks'
    history=read_json(fixed/'fixed-windows.json')
    controlled=read_json(build/'mechanism/controlled-reconciliation.json')
    built=read_json(build/'web-build.log')
    tests={
        'wharf-unit-python':passed(build/'wharf-python.log','OK'),
        'wharf-unit-rust':passed(build/'wharf-unit.log','OK'),
        'catalogs':passed(build/'catalogs.log','"catalogs": 29'),
        'rulers':passed(build/'rulers.log','"check": true'),
        'web-build':all(git('rev-parse',f"{built['commit']}:{tree}").decode().strip()==current[tree+'_tree']
                       for tree in ('source','game')),
        'node':passed(build/'node24.log','fail 0'),
        'wasm':passed(build/'wasm.log','Python reference vectors passed'),
        'pyodide':passed(build/'pyodide.log','"ok":true'),
        'desktop_touch':passed(build/'wharf-browser.log','2 passed'),
        'rust_crate':passed(build/'rust-crate.log','test result: ok.') and
            (build/'rust-format.log').is_file() and not (build/'rust-format.log').stat().st_size,
    }
    check(all(tests.values()),tests)
    check(history['status']==read_json(fixed/'fixed.json')['status']==controlled['status']==early['status']=='pass',
          'Complete the controlled, fixed and ordered-account preflight')
    result=dict(technical='pass',fixed='pass',ledger_preflight='pass',tests=tests,source=current,
                historical_coverage=history,preflight_identity=early['source'],controlled=controlled,build=built)
    to_json(build/'matrix-gate.json',result)


def csv_rows(path):
    with path.open(encoding='utf-8',newline='') as stream:
        return list(csv.DictReader(stream))


def legacy_comparison(completed,prior,output):
    reference=read_json(prior/'summary/checks/quick-completed.json')
    groups=dict(S0='N0',S1='N1',C0='N2',C1='N3')
    legacy=[]
    for run in completed:
        case=run['case']
        group=case['group']
        if group not in groups:
            continue
        match=next(x for x in reference if x['variant']==groups[group] and all(
            x['case'][key]==case[key] for key in ('scenario','seed','strategy')))
        same=run['terminal_checksum']==match['terminal_checksum']
        legacy.append(dict(run=run['id'],previous_group=groups[group],full_save_equal=same,
                           opening_equal=run['opening']['domain_sha256']==match['opening']['domain_sha256'],
                           reference_checksum=match['terminal_checksum'],actual_checksum=run['terminal_checksum']))
    csv_file(output,legacy)
    check(len(legacy)==18 and all(r['full_save_equal'] and r['opening_equal'] for r in legacy),
          'V3042 controls disagree with the previous archived engine')
    return len(legacy)


def grade(build,prior,summary):
    actual=build/'matrix'
    completed=read_json(actual/'completed.json')
    scores=csv_rows(summary/'data/scenario-scores.csv')
    alerts=csv_rows(summary/'data/balance-alerts.csv')
    checked=read_json(summary/'checks/independent-recompute.json')
    legacy=legacy_comparison(completed,prior,summary/'data/legacy-natural-equivalence.csv')
    funnels=[]
    for row in scores:
        for field,count in row.items():
            if field.startswith(('faction_turn:','route:','city_turn:','bid:','quote_limit:')) and count:
                scope,metric=field.split(':',1)
                funnels.append(dict(run=row['id'],group=row['group'],scope=scope,metric=metric,count=int(count)))
    csv_file(summary/'data/natural-trigger-funnel.csv',funnels)
    for phase,name in [('south','southern-replay'),('historical','historical-convoy-replay'),('probes','dangerous-window')]:
        rows=read_json(build/f'checkpoints/{phase}/results.json')
        to_json(summary/f'checks/{name}.json',rows)
        if phase=='south':
            csv_file(summary/'data/southern-replay.csv',[{k:row[k] for k in
                ('study_group','checkpoint','city','missing','shortages','checkpoint_sha256')} for row in rows])
    passing={}
    for before,after in [('S1','S2'),('C1','C2'),('S0','S2'),('C0','C2'),('S0','C2')]:
        relevant=[a for a in alerts if a['baseline']==before and a['candidate']==after]
        cohort=[r for r in scores if r['group']==after]
        landed=sum(int(r['relay_received']) for r in cohort)
        full=checked['full_horizon']==checked['planned']
        passing[before+'-'+after]=dict(status='pass' if full and landed and not relevant else 'fail',
            landed=landed,blocking_warning_rows=len(relevant),complete=full,requires_real_landing=True)
    stage=dict(G0=dict(status='pass',protocol_sha256=sha(PROTOCOL),run_engine=completed[0]['source']['head']),
        G1=dict(status='pass',checks='technical-checks.json'),
        G2=dict(status='pass',windows='fixed-windows.json',historical_blocked=protocol()['fixed']['blocked_history']),
        G3=dict(run_status='pass' if checked['full_horizon']==checked['planned'] else 'fail',
                evidence_status=checked['status'],economic_admission=passing,
                node_admission='pass' if all(passing[k]['status']=='pass' for k in ('S0-S2','C0-C2')) else 'fail',
                combination_admission=passing['S0-C2']['status'],warning_rows=len(alerts)),
        G4=dict(status='not_run',reason='V3043 scope ends at 24 months'),
        G5=dict(status='not_run',seeds=[2047,2048],reason='No long-run freeze or seed testing in this scope'),
        defaults=dict(facility=0,coordination=0,D2=False),
        follow_up=dict(V305_base='stable main',freeze=False))
    to_json(summary/'checks/stage-status.json',stage)
    to_json(summary/'checks/simulation-manifest.json',dict(plan=read_json(actual/'plan.json'),runs=completed))
    review(summary,stage,scores,checked,legacy,funnels,build)


def review(summary,stage,scores,checked,legacy,funnels,build):
    parts=stage['G3']
    by_reason=Counter()
    for row in funnels:
        if row['scope']=='route':
            by_reason[row['metric']]+=row['count']
    by_group=[]
    for group in protocol()['groups']:
        arms=[r for r in scores if r['group']==group]
        fields=('quote_attempts','confirmed','relay_received','city_food_missing','march_hunger_losses')
        counts=[str(sum(int(r.get(field) or 0) for r in arms)) for field in fields]
        by_group.append('| '+' | '.join([group,str(len(arms)),*counts])+' |')
    explanation='、'.join(f'{key} {amount:,}' for key,amount in by_reason.most_common())
    group_table='\n'.join(by_group)
    perf=read_json(build/'performance/performance-status.json')
    one,_,two=csv_rows(build/'mechanism/controlled-lines.csv')
    text=f"""# V3.0.4.3 实际验收

正式采集完成 {checked['full_horizon']}／{checked['planned']} 局，每局 72 旬。独立复算核对 {checked['city_grain_rows']:,} 笔粮、{checked['city_gold_rows']:,} 笔金、{checked['ownership_rows']:,} 项归属变动和 {checked['city_accounts']:,} 个城市账户期末。旧策略及关闭设施的 {legacy} 局完整存档与 V3042 归档一致。[复算结果](../checks/independent-recompute.json) · [旧引擎对照](../data/legacy-natural-equivalence.csv)

## 真实地图与成本

R05 在同一 227 年开局用同一押运者从涪陵实际发往巴东。手动发运两侧以取得完整实绩。两侧在原期限前实收 {int(one['delivery']):,}／{int(two['delivery']):,} 粮，分别在第 {one['last_delivery_day']}／{two['last_delivery_day']} 日交割、第 {one['actual_return_tick']}／{two['actual_return_tick']} 日归队、第 {one['reusable_tick']}／{two['reusable_tick']} 日可再押运。实际口粮 {one['waiting_and_travel_rations']}／{two['waiting_and_travel_rations']}、途耗 {one['route_loss']}／{two['route_loss']}、命令书 {one['books']}／{two['books']}、武将日 {one['officer_days']}／{two['officer_days']}、运位日 {one['slot_days']}／{two['slot_days']}。R03 受控救急于第 17 日交割 786 粮，直运预测第 20 日已到原期限。[R05 成本与 SHA-256](../data/controlled-lines.csv) · [R03 复放](../../raw/mechanism/automatic-gate.json)

## 自然观战及准入

| 组别 | 局数 | 开始报价 | 实际发运 | 接驳实收粮 | 城市缺口 | 行军饥损 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
{group_table}

线路候选主要状态包括 {explanation}。命令书、城主或来源政策已拦截的线路，后续需求与人选为未评估。势力旬入口和线路候选采用各自分母。[逐局统计](../data/scenario-scores.csv) · [触发诊断](../data/natural-trigger-funnel.csv)

节点经济准入 {parts['node_admission']}，组合经济准入 {parts['combination_admission']}。{parts['warning_rows']} 条为逐指标警戒。长期实验和保留种子未执行。V3.0.5 可从稳定基线独立推进。六份缺原档案例、3634 的纯并发对照以及 1860 的实际撤离限制沿用历史证据。[配对](../data/pairwise.csv) · [警戒](../data/balance-alerts.csv) · [阶段判定](../checks/stage-status.json)

## 活跃性能与复算范围

同机性能有 {perf['comparisons']} 组比较，P95 超线 {perf['warning_rows']} 项。CPU／墙钟每臂 30 旬，P99 在该样本量等于最大值。复算覆盖城池金粮、设施批次、相关命令书与人员占用，并重新计算居民、驻军、行军已记录的实际扣粮、军粮请求和收据。[性能](../data/performance-pairs.csv) · [原始文件索引](../../bundle-index.json)
"""
    (summary/'docs').mkdir(parents=True,exist_ok=True)
    (summary/'docs/v3043-review.md').write_text(text,encoding='utf-8')


def pack(root,name,source,prefix):
    path=root/f'bundles/{name}.zip'
    path.parent.mkdir(parents=True,exist_ok=True)
    indexed={}
    with ZipFile(path,'x',compression=ZIP_DEFLATED,compresslevel=4) as archive:
        for file in sorted(p for p in source.rglob('*') if p.is_file()):
            key=(Path(prefix)/file.relative_to(source)).as_posix()
            archive.write(file,key,compress_type=ZIP_STORED if file.suffix=='.gz' else ZIP_DEFLATED)
            indexed[key]=dict(bytes=file.stat().st_size,sha256=sha(file))
    check(path.stat().st_size<PART_LIMIT,('Bundle exceeds size limit',path))
    with ZipFile(path) as archive:
        check(archive.testzip() is None and set(archive.namelist())==set(indexed),path)
    m=path.with_suffix('.manifest.json')
    to_json(m,dict(zip=path.name,sha256=sha(path),files=indexed))
    return dict(zip=str(path.relative_to(root)),manifest=str(m.relative_to(root)),
                sha256=sha(path),bytes=path.stat().st_size,files=len(indexed))


def extract(root,output):
    for bundle in read_json(root/'bundle-index.json'):
        path=safe_path(root,bundle['zip'])
        index=read_json(safe_path(root,bundle['manifest']))
        check(sha(path)==bundle['sha256']==index['sha256'],path)
        with ZipFile(path) as archive:
            check(set(archive.namelist())==set(index['files']),path)
            for name,record in index['files'].items():
                dest=safe_path(output,name)
                check(not dest.exists(),('duplicate extracted path',name))
                dest.parent.mkdir(parents=True,exist_ok=True)
                with archive.open(name) as member,dest.open('xb') as target:
                    shutil.copyfileobj(member,target)
                check(dest.stat().st_size==record['bytes'] and sha(dest)==record['sha256'],dest)


def index_files(root):
    files={p.relative_to(root).as_posix():sha(p) for p in sorted(root.rglob('*')) if p.is_file()}
    (root/'SHA256SUMS.txt').write_text(''.join(f'{h}  {n}\n' for n,h in files.items()),encoding='utf-8')
    return files


def archive(build,prior,destination):
    destination.mkdir(parents=True,exist_ok=False)
    summary=destination/'summary'
    verify(build/'matrix',protocol(),summary)
    grade(build,prior,summary)
    checks=summary/'checks'
    to_json(checks/'technical-checks.json',read_json(build/'matrix-gate.json'))
    for file in (build/'checkpoints/summary/checks').glob('*.json'):
        shutil.copy2(file,checks/file.name)
    for file in (build/'checkpoints/summary/data').glob('*.csv'):
        shutil.copy2(file,summary/'data'/file.name)
    for file in ('performance.csv','performance-pairs.csv'):
        shutil.copy2(build/'performance'/file,summary/'data'/file)
    for file in ('performance-status.json','plan.json'):
        shutil.copy2(build/'performance'/file,checks/('performance-plan.json' if file=='plan.json' else file))
    for file in ('controlled-lines.csv','map-directions.csv'):
        shutil.copy2(build/'mechanism'/file,summary/'data'/file)
    for name in ('github-ci.json','browser-worker-performance.json'):
        source=build/name
        if source.is_file() and source.stat().st_size:
            shutil.copy2(source,checks/name)
    shutil.copy2(PROTOCOL,checks/'protocol.json')
    raw=destination/'raw'
    shutil.copytree(build/'mechanism',raw/'mechanism')
    shutil.copytree(prior/'inputs',destination/'inputs/original-v3042')
    with TemporaryDirectory(prefix='tk2-v3043-packs-') as temp:
        staging=Path(temp)
        bundles=[]
        for group in protocol()['groups']:
            folder=staging/group
            folder.mkdir()
            for item in sorted((build/'matrix').glob(group+'-*')):
                shutil.copytree(item,folder/item.name)
            bundles.append(pack(destination,'v3043-matrix-'+group,folder,'raw/matrix'))
        for stem in ('fixed','south','historical','probes'):
            bundles.append(pack(destination,'v3043-'+stem,build/'checkpoints'/stem,'raw/checkpoints/'+stem))
        bundles.append(pack(destination,'v3043-performance',build/'performance','raw/performance'))
        for name in ('preflight','preflight-ordered','preflight-linked','preflight-final'):
            if (build/name).is_dir():
                bundles.append(pack(destination,'v3043-'+name,build/name,'raw/'+name))
        shutil.copy2(build/'matrix/plan.json',checks/'matrix-plan.json')
        shutil.copy2(build/'matrix/completed.json',checks/'matrix-completed.json')
        to_json(destination/'bundle-index.json',bundles)
        sources=summary/'sources'
        sources.mkdir()
        for name in ('v3043_verify.py','v3042_verify.py','v3043_observe.py','v3043_fixed.py',
                     'v3043_mechanism.py','v3043_performance.py','v3043_archive.py'):
            shutil.copy2(TOOLS/name,sources/name)
        for name in ('README','evidence'):
            shutil.copy2(ROOT/f'docs/transport-infrastructure-v3043/{name}.md',summary/'docs'/
                         ('rules.md' if name=='README' else 'evidence.md'))
        (destination/'README.md').write_text("""# V3.0.4.3 验收文件

[实际验收报告](summary/docs/v3043-review.md) · [数据表](summary/data/) · [阶段状态](summary/checks/stage-status.json) · [分包索引](bundle-index.json)

各 ZIP 可以独立解压到同一个空目录。六个 matrix 分包解压后位于 raw/matrix/。然后把 summary/checks/matrix-plan.json 和 matrix-completed.json 分别复制为该目录的 plan.json 和 completed.json。使用 Python 3.11 或以上从验收根目录执行以下命令。

    python3 -B summary/sources/v3043_verify.py RAW_ROOT/raw/matrix summary/checks/protocol.json REVIEW_OUTPUT

复算程序只需要 Python 标准库。使用 SHA256SUMS.txt 检查下载内容。preflight 和 preflight-ordered 是修正导出前的批次，preflight-linked 和 preflight-final 通过独立复算。

原 R01 至 R04 见 [V3042 验收分支](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/df4e9be6c2e9c9d515753fca0dec96f2afb41e86/validation/v3042)。
""",encoding='utf-8')
        files=index_files(destination)
        raw_verify=staging/'extracted'
        extract(destination,raw_verify)
        matrix=raw_verify/'raw/matrix'
        shutil.copy2(checks/'matrix-plan.json',matrix/'plan.json')
        shutil.copy2(checks/'matrix-completed.json',matrix/'completed.json')
        output=staging/'recompute'
        verify(matrix,protocol(),output)
        for table in ('scenario-scores.csv','pairwise.csv','balance-alerts.csv'):
            check(sha(summary/'data'/table)==sha(output/'data'/table),('restored recompute differs',table))
        check_files(destination,files)


def main():
    parser=ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest='mode',required=True)
    gates=subs.add_parser('gate')
    gates.add_argument('build',type=Path)
    collect=subs.add_parser('archive')
    collect.add_argument('build',type=Path)
    collect.add_argument('prior',type=Path)
    collect.add_argument('output',type=Path)
    args=parser.parse_args()
    if args.mode=='gate':
        gate(args.build)
    else:
        archive(args.build,args.prior,args.output)


if __name__=='__main__':
    main()
