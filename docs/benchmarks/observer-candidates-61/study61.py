"""Compare E (accepted) and H (candidate) against frozen inputs."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
RAW=HERE/'raw'
PREVIOUS=HERE.parent/'observer-integrated-planning'
sys.path.insert(0,str(PREVIOUS))
from zipfile import ZipFile
import experiment
from experiment import TURNS, changed, digest, git, PRIOR, study
import attribution

if not __debug__:
    raise RuntimeError('Assertions required')


def read(name,folder=HERE):
    # Earlier harnesses refer to the current control as A.
    if folder == RAW and name.endswith('-A'):
        name = name[:-1]+'E'
    return json.loads((folder/(name+'.json')).read_bytes())


def check(value,name):
    assert json.loads(json.dumps(value))==read(name),name


ARMS='EH'
REVS=read('revisions')['builds']
CONTROL=HERE.parent/'observer-transport-60'


def exports(out):
    prior = read('exports',CONTROL)
    keys = list(prior['E']['sha256'])
    entries, files, modules = {}, {}, {}
    for arm,rev in REVS.items():
        root = out/('site-'+arm)
        meta = read('runtime/build',root)
        assert meta['commit']==rev
        fs = files[arm] = {p.relative_to(root).as_posix():digest(p) for p in root.rglob('*') if p.is_file()}
        assert {k:v for k,v in fs.items() if k!='runtime/build.json'}=={k:v['sha256'] for k,v in meta['files'].items()}
        assert fs['wasm/march_core.wasm']==read('wasm/manifest',root)['sha256']
        assert read('runtime/engine-manifest',root)['build_commit']==rev
        with ZipFile(root/'runtime/python.zip') as z:
            modules[arm] = {k:sha256(z.read(k)).hexdigest() for k in z.namelist()}
        diff = git('diff','--name-only',REVS['E'],rev,'--','source/remake').splitlines()
        assert changed(modules['E'],modules[arm])==diff
        if arm!='E':
            assert changed(files['E'],fs)==['runtime/build.json','runtime/engine-manifest.json','runtime/python.zip']
        if arm=='E':
            for k in keys:
                if k not in ('runtime/build.json','runtime/engine-manifest.json'):
                    assert fs[k]==prior[arm]['sha256'][k]
        entries[arm] = dict(commit=rev,content=meta['content_sha256'],files=len(fs),
                            sha256={k:fs[k] for k in keys},modules_changed=diff,
                            pyodide=meta['pyodide_version'])
    return entries


def campaigns(out):
    expected = read('campaigns',CONTROL)['E']
    results = {}
    for arm in ARMS:
        results[arm] = study.compare(out/'years-E',out/('years-'+arm))
        assert expected==results[arm]
    return results


def identity():
    e,f=(REVS[k] for k in ARMS)
    meta=read('revisions')
    sha=meta['protocol']
    assert git('rev-parse',f+'^')==sha and git('rev-parse',sha+'^')==e
    path=(HERE/'protocol.md').relative_to(Path(git('rev-parse','--show-toplevel')))
    assert git('show',sha+':'+str(path))==(HERE/'protocol.md').read_text().strip()
    assert all(key in (HERE/'protocol.md').read_text() for key in (e,meta['main']))
    old=read('exports',CONTROL)['E']
    assert not git('diff','--name-only',old['commit'],e,'--','source','crates','game/wasm')
    builds=read('exports')
    for k in ARMS:
        row=builds[k]
        assert row['files']==old['files'] and row['commit']==REVS[k]
        assert row['modules_changed']==git('diff','--name-only',e,REVS[k],'--','source/remake').splitlines()
        assert all(h==old['sha256'][name] for name,h in row['sha256'].items()
                   if name not in ('runtime/build.json','runtime/engine-manifest.json','runtime/python.zip'))
    assert old['sha256']['runtime/python.zip']==builds['E']['sha256']['runtime/python.zip']
    assert set(git('diff','--name-only',e,f,'--',':!docs').splitlines())==set(builds['H']['modules_changed'])|{
        'tests/test_remake_'+n+'.py' for n in ('transport_coordination','winter_forecast','regional_market')}
    ref=meta['generation_reference']
    assert ref==read('revisions',CONTROL)['builds']['G'] and ref in (HERE/'protocol.md').read_text()
    assert not git('diff','--name-only',ref+'^',e,'--',':!docs')
    assert git('diff','--name-only',ref,f,'--',':!docs').splitlines()==[
        'source/remake/grain_dispatch.py','source/remake/regional_procurement.py',
        'source/remake/transport_candidates.py','tests/test_remake_regional_market.py',
        'tests/test_remake_transport_coordination.py']


def count_work(views,enum):
    records={}
    for arm in ARMS:
        for row,view,fresh in zip(read('work60-'+arm,RAW),views,enum[arm],strict=True):
            assert all(row[k]==view[k] for k in ('turn','save','rng'))
            counts=Counter(row['calls'])
            assert counts['projection']==sum(fresh['work'].get(k+'_projections',0) for k in ('wide','small'))
            assert counts['wide_calls']+counts['small_calls']==len(fresh['groups'])
            assert all(0<n<=counts[k] for k,n in row['distinct'].items())
            assert sum(sum(r[2].values()) for r in fresh['groups'])==sum(
                n for k,n in counts.items() if k.startswith('offers_'))
            records.setdefault(view['turn'],{})[arm]=row['calls']
    for by_arm in records.values():
        for key in ('wide_calls','small_calls','granary_sources','market_sources','reason_maps',
                    'offers_local','offers_ordinary','offers_regional','offers_granary'):
            assert by_arm['E'].get(key)==by_arm['H'].get(key),key
    for group in (records[736],{a:sum((Counter(r[a]) for r in records.values()),Counter()) for a in ARMS}):
        for key in ('receipt_scan','conflicts','turn_receipt_scan','turn_conflicts','projection',
                    'small_projection','physical','ration_budget','loss_profiles'):
            assert group['H'].get(key,0)<group['E'][key],(key,group)
    return records


def count_generation(views):
    # G is a separate, untimed reference. H reuses its physical route work.
    raw={arm:read('generation-'+arm,RAW) for arm in 'EGH'}
    totals={arm:Counter() for arm in raw}
    same=('groups','source_visits','pairs','granary_sources','market_sources','ordinary',
          'market_candidate','granary_candidate','offered_ordinary','offered_granary',
          'offered_local','offered_regional','lane_records','rejections')
    def reduced(per_arm):
        for k in ('donor_checks','after','ordinary_constructed','ordinary_empty','meal'):
            assert per_arm['H'][k]<per_arm['G'][k], (k,per_arm)
    for v,*rows in zip(views,*raw.values(),strict=True):
        checks={}
        for arm,row in zip(raw,rows,strict=True):
            assert all(row[k]==v[k] for k in ('turn','save','rng'))
            calls=checks[arm]=Counter(row['calls'])
            assert all(n<=calls[k] for k,n in row['unique'].items() if k!='requested_sources')
            assert calls['donor_checks']>=row['unique'].get('requested_sources',0)
            if arm=='H':
                assert calls['donor_checks']==row['unique'].get('requested_sources',0)
            totals[arm].update(calls)
        for key in same:
            assert len({r[key] for r in checks.values()})==1,(v['turn'],key,checks)
        assert checks['G']['trip']==checks['H']['trip']
        if v['turn']==736:
            reduced(checks)
    reduced(totals)
    return totals


def workers():
    identity()
    counts,views,groups={},[],{}
    control=CONTROL/'raw'
    for t in TURNS:
        source=read(f'{t}-E',control)
        assert source['input']==read('identity',HERE.parent/'observer-negative-lane-optimization')['inputs'][str(t)]
        assert source['browser']=='156.0.8078.4' and source['runtime']['wasm']
        replay=source['replay']
        assert replay['receipts']['checkpoint']==source['input']
        receipts=replay['receipts']['rows']
        ref=read(f'work-{t}-E',control)['samples']
        for v,r,item in zip(source['views'],receipts,ref,strict=True):
            assert (v['turn'],v['save'],v['rng'])==(r['turn']-1,r['save'],r['rng'])
            views.append(v)
            groups[v['turn']]=item['detail']['groups']
        fresh=[g for r in ref for g in r['detail']['groups']]
        counts[t]=dict(turns=len(receipts),actions=sum(r['order_entries'] for r in receipts),
                       pages=len(replay['pages']),offers=sum(r['offers'] for r in replay['pages']),
                       groups=len(fresh),fresh=sum(sum(g[2].values()) for g in fresh))
        for arm in ARMS:
            obs=read(f'{t}-{arm}',RAW)
            assert all(obs[k]==source[k] for k in ('browser','input','runtime','views','replay')),(t,arm)
            assert all(obs[stage]['allocator']=='malloc' for stage in ('boot','loaded','end'))
            probe=read(f'work-{t}-{arm}',RAW)
            assert probe['browser']==obs['browser'] and probe['mode']=='work'
            for sample,v in zip(probe['samples'],source['views'],strict=True):
                assert all(sample[k]==v[k] for k in ('turn','save','rng'))
                assert sample['detail']['groups']==groups[v['turn']],(arm,v['turn'])
    total=sum(map(Counter,counts.values()),Counter())
    assert total==dict(turns=20,actions=2100,pages=669,offers=6946,groups=735,fresh=2357)
    for device in ('desktop','touch'):
        for arm in ARMS:
            assert read(f'recovery-{device}-{arm}',RAW)==read(f'recovery-{device}-E',control)
    shadow=read('shadow')
    scalar=read('differential')
    assert shadow==read('shadow',CONTROL)
    # Check the scalar counterpart of every meal actually priced by the batch.
    for row,view in zip(scalar,sorted(views,key=lambda v:v['turn']),strict=True):
        assert all(row[k]==view[k] for k in ('turn','save','rng'))
    before,after=(sum((Counter(row['counts']) for row in data),Counter())
                  for data in (read('differential',CONTROL),scalar))
    assert after['batches']==before['batches']
    generation=count_generation(views)
    for arm,counts in [('G',before),('H',after)]:
        assert generation[arm]['meal']==counts['regional_meal']
    assert after.keys()==before.keys() and all(after[k]>0 for k in before)
    plans,enum,checks={}, {}, {}
    for arm in ARMS:
        plans[arm]=read('plans-'+arm,RAW)
        enum[arm]=read('enum-'+arm,RAW)
    for arm in ARMS:
        checks[arm]=read('reference-'+arm,RAW)
    assert all(len(s)==len(views) for s in [*plans.values(),*enum.values(),*checks.values(),shadow])
    previous=read('enum-G',control)
    assert len(previous)==len(views)
    work,summary={},{}
    for i,v in enumerate(views):
        turn=v['turn']
        a=plans['E'][i]
        b=enum['E'][i]
        assert all(previous[i][k]==b[k] for k in ('turn','save','rng','groups','pages','calm','reasons'))
        proof=shadow[i]
        assert sha256(''.join(p[-1] for p in a['plans']).encode()).hexdigest()==proof['plans_sha256']
        fact=work[turn]=dict(proof['counts'])
        assert len(a['plans'])==fact['plans'] and sum(p[2] for p in a['plans'])==fact['cities']
        for arm in ARMS:
            p,m=plans[arm][i],enum[arm][i]
            assert all(r[k]==v[k] for r in (p,m,proof) for k in ('turn','save','rng'))
            assert p['plans']==a['plans']
            assert all(m[k]==b[k] for k in ('groups','pages','calm','reasons')),(arm,turn)
            assert [x[:4] for x in m['groups']]==groups[turn],(arm,turn)
            fact[arm+'_rows']=p['callers']['numerical_requests']['cities']
        assert fact['H_rows']==fact['E_rows']
        row=summary[turn]={}
        for k in ARMS:
            sample=checks[k][i]
            assert all(sample[key]==v[key] for key in ('turn','save','rng'))
            data=Counter(sample['counts'])
            data.update(enum[k][i]['work'])
            data['visits']=data['source_visits']+data['filter_visits']
            data['projections']=data['wide_projections']+data['small_projections']
            row[k]=dict(data)
    assert sum(len(r['pages']) for r in enum['E'])==total['pages']
    combined={k:sum((Counter(r[k]) for r in summary.values()),Counter()) for k in ARMS}
    assert combined['E']['certified']>combined['E']['dated']>0 and combined['E']['fallback']>0
    assert combined['H']['certified']>combined['H']['dated']>0 and combined['H']['fallback']>0
    assert combined['H']['projections']<combined['E']['projections']
    for key in ('visits','book_lookups','wide_demands','small_demands','wide_offers','small_offers'):
        assert combined['H'][key]==combined['E'][key],key
    assert sum(p['offers'] for p in read('736-E',RAW)['replay']['pages'] if p['turn']==736)==1910
    return dict(generation=generation,calls=count_work(views,enum),checkpoints=counts,total=total,plans=sum(map(Counter,work.values()),Counter()),economic=work,
                enumeration=summary,totals=combined,scalar=sum((Counter(x['counts']) for x in scalar),Counter()),
                recovery=['desktop','touch'])


def profiles():
    attribution.ARMS,attribution.RAW,attribution.read=ARMS,RAW,read
    return attribution.verify()


def memory():
    import memcheck
    memcheck.RAW = memcheck.compare.RAW = memcheck.analyze.RAW = RAW
    memcheck.analyze.read=lambda name:read(name,RAW)
    data={arm:memcheck.audit(arm) for arm in ARMS}
    for record in data.values():
        assert record['turns']==100 and record['checksum']==data['E']['checksum']
        record['rss_ratio']=record['peak_rss_bytes']/data['E']['peak_rss_bytes']
        record['heap_ratio']=record['high_water_capacity']/data['E']['high_water_capacity']
        record['passed']=record['rss_ratio']<=1.10 and record['heap_ratio']<=1.20
    return data


if __name__=='__main__':
    action=sys.argv[1]
    assert action in ('exports','campaigns','workers','memory','profiles')
    data=globals()[action](*map(Path,sys.argv[2:]))
    print(json.dumps(data,indent=2))
