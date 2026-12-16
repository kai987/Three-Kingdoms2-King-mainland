"""Compare K (accepted) and Q (candidate) against frozen inputs."""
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
        name = name[:-1]+'K'
    return json.loads((folder/(name+'.json')).read_bytes())


def check(value,name):
    assert json.loads(json.dumps(value))==read(name),name


ARMS='KQ'
REVS=read('revisions')['builds']
CONTROL=HERE.parent/'observer-scheduling-67'
ISOLATED=read('revisions')['isolated']


def exports(out):
    prior = read('exports',CONTROL)
    keys = list(prior['K']['sha256'])
    entries, files, modules = {}, {}, {}
    for arm,rev in (REVS | ISOLATED).items():
        root = out/('site-'+arm)
        meta = read('runtime/build',root)
        assert meta['commit']==rev
        fs = files[arm] = {p.relative_to(root).as_posix():digest(p) for p in root.rglob('*') if p.is_file()}
        assert {k:v for k,v in fs.items() if k!='runtime/build.json'}=={k:v['sha256'] for k,v in meta['files'].items()}
        assert fs['wasm/march_core.wasm']==read('wasm/manifest',root)['sha256']
        assert read('runtime/engine-manifest',root)['build_commit']==rev
        with ZipFile(root/'runtime/python.zip') as z:
            modules[arm] = {k:sha256(z.read(k)).hexdigest() for k in z.namelist()}
        diff = git('diff','--name-only',REVS['K'],rev,'--','source/remake').splitlines()
        assert changed(modules['K'],modules[arm])==diff
        if arm!='K':
            assert changed(files['K'],fs)==['runtime/build.json','runtime/engine-manifest.json','runtime/python.zip']
        if arm=='K':
            for k in keys:
                if k not in ('runtime/build.json','runtime/engine-manifest.json'):
                    assert fs[k]==prior[arm]['sha256'][k]
        entries[arm] = dict(commit=rev,content=meta['content_sha256'],files=len(fs),
                            sha256={k:fs[k] for k in keys},modules_changed=diff,
                            pyodide=meta['pyodide_version'])
    assert entries['P']==prior['P']
    return entries


def campaigns(out):
    expected = read('campaigns',CONTROL)['K']
    results = {}
    for arm in ARMS:
        results[arm] = study.compare(out/'years-K',out/('years-'+arm))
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
    old=read('exports',CONTROL)['K']
    assert not git('diff','--name-only',old['commit'],e,'--','source','crates','game/wasm')
    builds=read('exports')
    for k in ARMS:
        row=builds[k]
        assert row['files']==old['files'] and row['commit']==REVS[k]
        assert row['modules_changed']==git('diff','--name-only',e,REVS[k],'--','source/remake').splitlines()
        assert all(h==old['sha256'][name] for name,h in row['sha256'].items()
                   if name not in ('runtime/build.json','runtime/engine-manifest.json','runtime/python.zip'))
    assert old['sha256']['runtime/python.zip']==builds['K']['sha256']['runtime/python.zip']
    assert set(git('diff','--name-only',e,f,'--',':!docs').splitlines())==set(builds['Q']['modules_changed'])|{
        'tests/test_remake_economic_dependencies.py','tests/test_remake_transport_coordination.py'}
    assert ISOLATED=={'P':read('revisions',CONTROL)['builds']['P']}
    assert ISOLATED['P'] in (HERE/'protocol.md').read_text()
    assert builds['P']==read('exports',CONTROL)['P']
    assert set(git('diff','--name-only',ISOLATED['P'],f,'--',':!docs').splitlines())=={
        'source/remake/transport_candidates.py','source/remake/transport_offer_cache.py',
        'tests/test_remake_transport_coordination.py'}
    assert not git('diff','--name-only',meta['main'],e,'--','source','crates','game/wasm','game/browser-engine-worker.js')
    assert git('diff','--name-only',meta['main'],e,'--','game').splitlines()==[
        'game/build_web.py','game/cloud-save-ui.js','game/config/cloud-save-public.json']
    assert builds['Q']['modules_changed']==['source/remake/'+n+'.py' for n in (
        'granary_planning','regional_procurement','supply_sources',
        'transport_candidates','transport_offer_cache')]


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
        for key in by_arm['K'].keys() | by_arm['Q'].keys():
            k,p=(by_arm[arm].get(key,0) for arm in ARMS)
            if key in ('granary_sources','market_sources'):
                assert p<=k
            else:
                assert p==k,key
    return records


# The Stage 6.1 probe counts reasons returned by the regional source helper
# only when called. The full failure ledger must still match in every page.
CLASSIFIERS=('donor_checks','granary_sources','market_sources')
VARIABLE=set(CLASSIFIERS) | {
    'donor_passes','eligibility','crew_selection','granary_exclusions','market_escorts',
    'market_sources_eligible','market_no_ration_stock','no_escorts','source_demand',
    'source_gold','source_policy','source_stock','source_transport_busy'}


def count_generation(views):
    generations={arm: read('generation-'+arm,RAW) for arm in ARMS}
    assert generations['K']==read('generation-K',CONTROL/'raw')
    totals={arm:Counter() for arm in ARMS}
    for v,left,right in zip(views,*generations.values(),strict=True):
        a,b=(Counter(x['calls']) for x in (left,right))
        assert b<=a and set(a-b)<=VARIABLE, v['turn']
        for arm,row in zip(ARMS,(left,right),strict=True):
            assert all(row[k]==v[k] for k in ('turn','save','rng'))
            calls=Counter(row['calls'])
            assert all(n<=calls[k] for k,n in row['unique'].items() if k!='requested_sources')
            requested=row['unique'].get('requested_sources',0)
            assert calls['donor_checks']<=requested
            if arm=='K':
                assert calls['donor_checks']==requested
            totals[arm].update(calls)
    july={arm:Counter(generations[arm][0]['calls']) for arm in ARMS}
    assert views[0]['turn']==736
    for counts in (july,totals):
        for key in (*CLASSIFIERS,'crew_selection','eligibility'):
            assert 0<counts['Q'][key]<counts['K'][key],key
    return totals


def reprice(views,counts):
    rows=read('reprice-K',RAW)
    assert rows==read('reprice-Q',RAW)
    totals,actions=Counter(),Counter()
    for view,row in zip(views,rows,strict=True):
        assert all(view[k]==row[k] for k in ('turn','rng','save'))
        assert len(row['signature'])==64
        totals.update({k:row[k] for k in ('groups','pairs','offers','rejected')})
        actions.update(row['actions'])
    assert totals['groups']==counts['groups']
    assert totals['offers']==counts['fresh']
    assert totals['pairs']==counts['pairs']
    assert totals['rejected']==counts['rejections']
    return dict(totals=totals,actions=actions)


def lanes(views,counts):
    original=read('lanes-K',RAW)
    assert original==read('lanes-P',RAW)
    totals=Counter()
    for view,ref,trial in zip(views,original,read('lanes-Q',RAW),strict=True):
        assert all(view[k]==ref[k]==trial[k] for k in ('turn','save','rng'))
        assert trial['signature']==ref['signature']
        a,b=Counter(ref['counts']),Counter(trial['counts'])
        assert a['pages']==b['pages'] and a['emitted']==b['emitted']
        assert b['individual_reads']==0
        assert b['empty_visits_avoided']<=a['individual_reads']
        if view['turn']==736:
            assert 0<b['signatures']<b['empty_visits_avoided']<a['individual_reads']
            assert b['emitted']==1910
        totals.update(b)
        totals['flat_reads']+=a['individual_reads']
    assert totals['pages']==counts['pages']
    assert totals['emitted']==totals['offers_replayed']+counts['fresh']
    assert totals['signatures']<totals['empty_visits_avoided']<totals['flat_reads']
    return totals


def workers():
    identity()
    counts,views,groups={},[],{}
    control=CONTROL/'raw'
    for t in TURNS:
        source=read(f'{t}-K',control)
        assert source['input']==read('identity',HERE.parent/'observer-negative-lane-optimization')['inputs'][str(t)]
        assert source['browser']=='156.0.8078.4' and source['runtime']['wasm']
        replay=source['replay']
        assert replay['receipts']['checkpoint']==source['input']
        receipts=replay['receipts']['rows']
        ref=read(f'work-{t}-K',control)['samples']
        for v,r,item in zip(source['views'],receipts,ref,strict=True):
            assert (v['turn'],v['save'],v['rng'])==(r['turn']-1,r['save'],r['rng'])
            views.append(v)
            groups[v['turn']]=item['detail']['groups']
        fresh=[g for r in ref for g in r['detail']['groups']]
        counts[t]=dict(turns=len(receipts),actions=sum(r['order_entries'] for r in receipts),
                       pages=len(replay['pages']),offers=sum(r['offers'] for r in replay['pages']),
                       groups=len(fresh),fresh=sum(sum(g[2].values()) for g in fresh))
        for arm in 'KPQ':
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
        for arm in 'KPQ':
            assert read(f'recovery-{device}-{arm}',RAW)==read(f'recovery-{device}-K',control)
    shadow=read('shadow')
    scalar=read('differential')
    assert shadow==read('shadow',CONTROL)
    # Check the scalar counterpart of every meal actually priced by the batch.
    for row,view in zip(scalar,sorted(views,key=lambda v:v['turn']),strict=True):
        assert all(row[k]==view[k] for k in ('turn','save','rng'))
    before,after=(sum((Counter(row['counts']) for row in data),Counter())
                  for data in (read('differential',HERE.parent/'observer-candidates-61'),scalar))
    # The scalar oracle runs every time a helper is called. Source reuse
    # removes some calls. Replay both revisions a second time with no
    # cross-order source rows and require the complete historical ledger.
    original=read('scalar-fresh-K',CONTROL/'raw')
    assert scalar==read('differential',CONTROL)
    assert original==read('differential',HERE.parent/'observer-candidates-61')
    for arm in ARMS:
        assert read('scalar-fresh-'+arm,RAW)==original
    classifications={r['turn']:r['calls'] for r in read('generation-Q',RAW)}
    for k,p in zip(original,scalar,strict=True):
        assert all(k[key]==p[key] for key in ('turn','save','rng'))
        a,b=Counter(k['counts']),Counter(p['counts'])
        assert b<=a and set(a-b)<={'policy','unstaged','donor','ordered_exclusions','price'}
        calls=Counter(classifications[k['turn']])
        assert b['donor']==calls['granary_sources']
        assert b['ordered_exclusions']==calls['granary_exclusions']
    generation=count_generation(views)
    assert generation['Q']==read('parity',CONTROL)['generation']['P']
    for arm,ledger in [('K',before),('Q',after)]:
        assert generation[arm]['meal']==ledger['regional_meal']
    assert after.keys()==before.keys() and all(after[k]>0 for k in before)
    plans,enum,checks={}, {}, {}
    for arm in ARMS:
        plans[arm]=read('plans-'+arm,RAW)
        enum[arm]=read('enum-'+arm,RAW)
    for arm in ARMS:
        checks[arm]=read('reference-'+arm,RAW)
    assert all(len(s)==len(views) for s in [*plans.values(),*enum.values(),*checks.values(),shadow])
    previous=read('enum-K',control)
    assert len(previous)==len(views)
    work,summary={},{}
    for i,v in enumerate(views):
        turn=v['turn']
        a=plans['K'][i]
        b=enum['K'][i]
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
        assert fact['Q_rows']==fact['K_rows']
        row=summary[turn]={}
        for k in ARMS:
            sample=checks[k][i]
            assert all(sample[key]==v[key] for key in ('turn','save','rng'))
            data=Counter(sample['counts'])
            data.update(enum[k][i]['work'])
            data['visits']=data['source_visits']+data['filter_visits']
            data['projections']=data['wide_projections']+data['small_projections']
            row[k]=dict(data)
    assert sum(len(r['pages']) for r in enum['K'])==total['pages']
    combined={k:sum((Counter(r[k]) for r in summary.values()),Counter()) for k in ARMS}
    assert combined['K']['certified']>combined['K']['dated']>0 and combined['K']['fallback']>0
    assert combined['Q']['certified']>combined['Q']['dated']>0 and combined['Q']['fallback']>0
    assert combined['Q']==combined['K']
    for key in ('visits','book_lookups','wide_demands','small_demands','wide_offers','small_offers'):
        assert combined['Q'][key]==combined['K'][key],key
    assert sum(p['offers'] for p in read('736-K',RAW)['replay']['pages'] if p['turn']==736)==1910
    return dict(generation=generation, calls=count_work(views, enum),lanes=lanes(views,total),
                fresh=reprice(views, dict(total, **generation['K'])),
                checkpoints=counts, total=total, plans=sum(map(Counter,work.values()),Counter()), economic=work,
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
        assert record['turns']==100 and record['checksum']==data['K']['checksum']
        record['rss_ratio']=record['peak_rss_bytes']/data['K']['peak_rss_bytes']
        record['heap_ratio']=record['high_water_capacity']/data['K']['high_water_capacity']
        record['passed']=record['rss_ratio']<=1.10 and record['heap_ratio']<=1.20
    return data


if __name__=='__main__':
    action=sys.argv[1]
    assert action in ('exports','campaigns','workers','memory','profiles')
    data=globals()[action](*map(Path,sys.argv[2:]))
    print(json.dumps(data,indent=2))
