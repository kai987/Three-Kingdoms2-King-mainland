"""Compare A (accepted), D (combined) and E (new enumeration) against frozen inputs."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
RAW=HERE/'raw'
PREVIOUS=HERE.parent/'observer-integrated-planning'
sys.path.insert(0,str(PREVIOUS))
import experiment
from experiment import TURNS, changed, digest, git, PRIOR, study
import attribution

if not __debug__:
    raise RuntimeError('Assertions required')


def read(name,folder=HERE):
    return json.loads((folder/(name+'.json')).read_bytes())


def check(value,name):
    assert json.loads(json.dumps(value))==read(name),name


ARMS='ADE'
REVS=read('revisions')['builds']
study.ARMS,study.REVS=ARMS,REVS
exports, campaigns=study.exports,study.campaigns


def identity():
    a,d,e=(REVS[k] for k in ARMS)
    meta=read('revisions')
    sha=meta['protocol']
    assert git('rev-parse',e+'^')==sha and git('rev-parse',sha+'^')==a
    path=(HERE/'protocol.md').relative_to(Path(git('rev-parse','--show-toplevel')))
    assert git('show',sha+':'+str(path))==(HERE/'protocol.md').read_text().strip()
    assert all(key in (HERE/'protocol.md').read_text() for key in (a,d,meta['main']))
    assert not git('diff','--name-only',meta['main'],a,'--','source','crates','game/wasm')
    old=read('exports',PREVIOUS)
    builds=read('exports')
    assert d==old['D']['commit']
    for k in ARMS:
        row=builds[k]
        assert row['files']==5137 and row['commit']==REVS[k]
        assert row['modules_changed']==git('diff','--name-only',a,REVS[k],'--','source/remake').splitlines()
        assert all(sha==old['A']['sha256'][name] for name,sha in row['sha256'].items()
                   if name not in ('runtime/build.json','runtime/engine-manifest.json','runtime/python.zip'))
        if k!='E':
            assert old[k]['sha256']['runtime/python.zip']==row['sha256']['runtime/python.zip']
    assert set(git('diff','--name-only',d,e,'--',':!docs').splitlines())=={
        'source/remake/'+file+'.py' for file in ('regional_procurement','transport_candidates',
                                                  'supply_batch','winter_forecast')} | {
        'tests/test_remake_regional_market.py','tests/test_remake_winter_forecast.py'}


def workers():
    identity()
    counts,views,groups={},[],{}
    control=PREVIOUS/'raw'
    for t in TURNS:
        source=read(f'{t}-A',control)
        assert source['input']==read('identity',HERE.parent/'observer-negative-lane-optimization')['inputs'][str(t)]
        assert source['browser']=='156.0.8078.4' and source['runtime']['wasm']
        replay=source['replay']
        assert replay['receipts']['checkpoint']==source['input']
        receipts=replay['receipts']['rows']
        ref=read(f'work-{t}-A',control)['samples']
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
            assert read(f'recovery-{device}-{arm}',RAW)==read(f'recovery-{device}-A',control)
    shadow=read('shadow')
    scalar=read('differential')
    assert shadow==read('shadow',PREVIOUS) and scalar==read('differential',PREVIOUS)
    plans,enum,checks={}, {}, {}
    for arm in ARMS:
        plans[arm]=read('plans-'+arm,RAW)
        enum[arm]=read('enum-'+arm,RAW)
    for arm in 'DE':
        checks[arm]=read('reference-'+arm,RAW)
    assert all(len(s)==len(views) for s in [*plans.values(),*enum.values(),*checks.values(),shadow])
    work,summary={},{}
    for i,v in enumerate(views):
        turn=v['turn']
        a=plans['A'][i]
        b=enum['A'][i]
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
        assert fact['D_rows']==fact['E_rows']
        row=summary[turn]={}
        for k in 'DE':
            sample=checks[k][i]
            assert all(sample[key]==v[key] for key in ('turn','save','rng'))
            data=Counter(sample['counts'])
            data.update(enum[k][i]['work'])
            data['visits']=data['source_visits']+data['filter_visits']
            data['projections']=data['wide_projections']+data['small_projections']
            row[k]=dict(data)
    assert sum(len(r['pages']) for r in enum['A'])==total['pages']
    combined={k:sum((Counter(r[k]) for r in summary.values()),Counter()) for k in 'DE'}
    assert combined['E']['certified']>combined['E']['dated']>0 and combined['E']['fallback']>0
    assert combined['E']['visits']<combined['D']['visits'] and combined['E']['book_lookups']<combined['D']['book_lookups']
    assert summary[736]['D']['projections']==1404 and summary[736]['E']['projections']<1404
    assert sum(p['offers'] for p in read('736-E',RAW)['replay']['pages'] if p['turn']==736)==1910
    return dict(checkpoints=counts,total=total,plans=sum(map(Counter,work.values()),Counter()),economic=work,
                enumeration=summary,totals=combined,scalar=sum((Counter(x['counts']) for x in scalar),Counter()),
                recovery=['desktop','touch'])


def profiles():
    attribution.ARMS,attribution.RAW,attribution.read=ARMS,RAW,read
    return attribution.verify()


def memory():
    experiment.ARMS,experiment.RAW=ARMS,RAW
    return experiment.memory()


if __name__=='__main__':
    action=sys.argv[1]
    assert action in ('exports','campaigns','workers','memory','profiles')
    data=globals()[action](*map(Path,sys.argv[2:]))
    print(json.dumps(data,indent=2))
