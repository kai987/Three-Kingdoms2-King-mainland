"""Compare K (accepted) and M (candidate) against frozen inputs."""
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


ARMS='KM'
REVS=read('revisions')['builds']
CONTROL=HERE.parent/'observer-phase-64'


def exports(out):
    prior = read('exports',CONTROL)
    keys = list(prior['K']['sha256'])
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
    assert set(git('diff','--name-only',e,f,'--',':!docs').splitlines())==set(builds['M']['modules_changed'])|{
        'tests/test_remake_'+n+'.py' for n in ('regional_market','supply_route_batch','transport_coordination','winter_forecast')}
    assert not git('diff','--name-only',meta['main'],e,'--','source','crates')
    assert builds['M']['modules_changed']==['source/remake/'+n+'.py' for n in (
        'granary_planning','logistics','regional_procurement','supply_batch','supply_sources',
        'transport_candidates','transport_capacity','travel','winter_forecast')]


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
            assert by_arm['K'].get(key)==by_arm['M'].get(key),key
    for group in (records[736],{a:sum((Counter(r[a]) for r in records.values()),Counter()) for a in ARMS}):
        for key in ('projection','seasonal_meals','unit_reads','trip','safe_options'):
            assert group['M'].get(key,0)<group['K'][key],(key,group)
    return records


def count_generation(views):
    raw={arm:read('generation-'+arm,RAW) for arm in ARMS}
    totals={arm:Counter() for arm in raw}
    same=('groups','source_visits','pairs','donor_checks','crew_selection','granary_sources','market_sources','ordinary',
          'market_candidate','granary_candidate','offered_ordinary','offered_granary',
          'offered_local','offered_regional','lane_records','rejections')
    def reduced(per_arm):
        for k in ('ordinary_constructed','ordinary_empty','trip'):
            assert per_arm['M'][k]<per_arm['K'][k], (k,per_arm)
    for v,*rows in zip(views,*raw.values(),strict=True):
        checks={}
        for arm,row in zip(raw,rows,strict=True):
            assert all(row[k]==v[k] for k in ('turn','save','rng'))
            calls=checks[arm]=Counter(row['calls'])
            assert all(n<=calls[k] for k,n in row['unique'].items() if k!='requested_sources')
            assert calls['donor_checks']>=row['unique'].get('requested_sources',0)
            if arm=='M':
                assert calls['donor_checks']==row['unique'].get('requested_sources',0)
            totals[arm].update(calls)
        for key in same:
            assert len({r[key] for r in checks.values()})==1,(v['turn'],key,checks)
        assert checks['M']['trip']<=checks['K']['trip']
        if v['turn']==736:
            reduced(checks)
    reduced(totals)
    return totals


def feasibility(views):
    facts={a:read('feasibility-'+a,RAW) for a in ARMS}
    for a in ARMS:
        for v,r,g in zip(views,facts[a],read('generation-'+a,RAW),strict=True):
            assert all(v[k]==r[k] for k in ('turn','save','rng'))
            c,f=Counter(r['counts']),Counter(g['calls'])
            assert c['escort_checks']==f['crew_selection']
            assert c['ordinary_checks']==f['ordinary']
            assert c['batch_trip_calls']==f['trip']
            assert c['distinct_trips']<=f['trip']
            assert c['unfunded_checked']==c['too_late_or_already_covered']+c['source_rations']
            if a=='M':
                assert c['unfunded_calls']==c['fallback']
                assert f['ordinary_empty']==0
    for h,j in zip(facts['K'],facts['M'],strict=True):
        x,y=Counter(h['counts']),Counter(j['counts'])
        assert x['unfunded_calls']==y['unfunded_calls']+y['unfunded_checked']
        assert x['batch_trip_calls']==y['batch_trip_calls']+y['unfunded_checked']
        assert x['distinct_trips']-x['only_unfunded']==y['distinct_trips']-y['only_unfunded']
    totals={a:sum((Counter(i['counts']) for i in rows),Counter()) for a,rows in facts.items()}
    assert totals['M']['distinct_trips']<totals['K']['distinct_trips']
    assert totals['M']['roster_sorts']<totals['K']['minimum_scans']
    assert totals['M']['reused_balance']>0
    return totals


def bounds():
    totals=Counter()
    for t,row in zip(TURNS,read('bounds'),strict=True):
        assert row['turn']==t and row['input']==read(f'{t}-K',RAW)['input']
        c=row['counts']
        assert c['directions']==c['bounded_by_proof']+c['fallback']
        assert c['projections']==14*c['bounded_by_proof']>0
        totals.update(c)
    return totals


def isolate(views):
    # J is a fresh, untimed replay on K with just the feasibility patch.
    # No browser timing, executable or receipt from the earlier release is substituted.
    intermediate = read('revisions')['intermediate']
    assert intermediate['base'] == REVS['K']
    assert intermediate['source_patch'] == git('rev-parse', '39f20cc5')
    for path, blob in read('patch-blobs').items():
        assert git('rev-parse', intermediate['source_patch']+':'+path) == blob
        assert git('rev-parse', intermediate['source_patch']+'^:'+path) == git('rev-parse', REVS['K']+':'+path)
    totals = {a:Counter() for a in 'KJM'}
    july = {}
    all_data = {arm:{kind:read(kind+'-'+arm, RAW) for kind in
                     ('fresh','work60','generation','enum','feasibility')} for arm in totals}
    assert all(len(rows) == len(views) for data in all_data.values() for rows in data.values())
    for index, v in enumerate(views):
        t = v['turn']
        sample = {}
        for arm, data in all_data.items():
            for rows in data.values():
                assert all(rows[index][k] == v[k] for k in ('turn','save','rng'))
            fresh = data['fresh'][index]
            for key in ('groups','pages','calm','reasons'):
                assert data['enum'][index][key] == all_data['K']['enum'][index][key], (arm,t,key)
            for key in ('rankings','paths'):
                assert fresh['receipts'].get(key) == all_data['K']['fresh'][index]['receipts'].get(key)
            f,g = data['feasibility'][index],data['generation'][index]
            assert f['counts'].get('batch_trip_calls',0) == g['calls'].get('trip',0)
            c = sample[arm] = Counter(data['work60'][index]['calls'])
            c.update(fresh['counts'])
            assert c['safe_options'] == g['calls'].get('rank_routes',0)
            assert c['rankings'] == g['calls'].get('choices',0)
            if arm == 'M':
                assert c['meals'] >= c['seasonal_meals']
                assert f['proof'] == all_data['J']['feasibility'][index]['proof']
                assert f['counts'] == all_data['J']['feasibility'][index]['counts']
            totals[arm].update(c)
        for key in ('rankings','paths','reason_maps','batches','granary_sources','market_sources'):
            assert len({row[key] for row in sample.values()}) == 1, (t,key)
        for key in ('safe_options','trip','seasonal_meals','summaries'):
            assert sample['M'][key] <= sample['J'][key], (t,key)
        if t == 736:
            july = sample
    for group in (july, totals):
        for key in ('safe_options','trip','seasonal_meals','summaries'):
            assert 0 < group['M'][key] < min(group[a][key] for a in 'KJ'), key
    return dict(july=july, totals=totals)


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
            assert read(f'recovery-{device}-{arm}',RAW)==read(f'recovery-{device}-K',control)
    shadow=read('shadow')
    scalar=read('differential')
    assert shadow==read('shadow',CONTROL)
    # Check the scalar counterpart of every meal actually priced by the batch.
    for row,view in zip(scalar,sorted(views,key=lambda v:v['turn']),strict=True):
        assert all(row[k]==view[k] for k in ('turn','save','rng'))
    generation = count_generation(views)
    previous_charges, charges = (sum((Counter(row['counts']) for row in rows), Counter())
                                 for rows in (read('differential', CONTROL), scalar))
    for arm, ledger in [('K',previous_charges), ('M',charges)]:
        assert generation[arm]['meal'] == ledger['regional_meal']
        assert generation[arm]['trip'] == ledger['trip'] + ledger['strict_trip']
    assert charges.keys() == previous_charges.keys() and all(value > 0 for value in charges.values())
    assert charges['batches'] == previous_charges['batches']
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
        assert fact['M_rows']==fact['K_rows']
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
    assert combined['M']['certified']>combined['M']['dated']>0 and combined['M']['fallback']>0
    assert combined['M']['projections'] < combined['K']['projections']
    for key in ('visits','book_lookups','wide_demands','small_demands','wide_offers','small_offers'):
        assert combined['M'][key]==combined['K'][key],key
    assert sum(p['offers'] for p in read('736-K',RAW)['replay']['pages'] if p['turn']==736)==1910
    return dict(bounds=bounds(), feasibility=feasibility(views), isolation=isolate(views), generation=generation, calls=count_work(views, enum),
                checkpoints=counts, total=total, plans=sum(map(Counter,work.values()),Counter()), economic=work,
                enumeration=summary,totals=combined,scalar=charges,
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
