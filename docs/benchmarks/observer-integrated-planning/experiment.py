"""Build identities and exact behavioral checks for the four-way experiment."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
RAW = HERE/'raw'
COST = HERE.parent/'observer-economy-dependencies'
SUPPLY = HERE.parent/'observer-supply-allocation'
sys.path.insert(0,str(COST))
import study
from study import git, TURNS, PRIOR, digest, changed

if not __debug__:
    raise RuntimeError('Assertions required')


def read(name, folder=HERE):
    return json.loads((folder/(name+'.json')).read_bytes())


def check(value, name):
    assert json.loads(json.dumps(value))==read(name), name


ARMS = 'ABCD'
REVS = read('revisions')['builds']
# Use the existing byte-level exporter and 900-turn archive verifier.
study.ARMS, study.REVS = ARMS, REVS
exports, campaigns = study.exports, study.campaigns


def identities():
    a,b,c,d = (REVS[k] for k in ARMS)
    meta = read('revisions')
    protocol = meta['protocol']
    name = str((HERE/'protocol.md').relative_to(Path(git('rev-parse','--show-toplevel'))))
    assert git('rev-parse',d+'^')==protocol and git('rev-parse',protocol+'^')==a
    assert git('show',protocol+':'+name)==(HERE/'protocol.md').read_text().strip()
    assert all(x in (HERE/'protocol.md').read_text() for x in (a,b,c,meta['main']))
    assert not git('diff','--name-only',meta['main'],a,'--','source','crates','game/wasm')
    diff = lambda rev:set(git('diff','--name-only',a,rev,'--',':!docs').splitlines())
    supply,economy = diff(b),diff(c)
    assert not supply & economy and diff(d)==supply | economy
    extra = 'tests/test_remake_economic_dependencies.py'
    for rev,paths in ((b,supply),(c,economy)):
        assert all(p.startswith(('source/remake/','tests/')) or p=='tools/ci/test-groups.json' for p in paths)
        assert not git('diff','--name-only',rev,d,'--',*sorted(paths-{extra}))
    assert git('show',d+':'+extra).startswith(git('show',c+':'+extra)+'\n')
    assert 'test_recovery_after_a_real_dispatch' in git('show',d+':'+extra)
    builds=read('exports')
    for arm,rev in REVS.items():
        build=builds[arm]
        assert build['commit']==rev and build['files']==5137
        assert build['modules_changed']==sorted(k for k in diff(rev) if k.startswith('source/'))
        assert all(v==builds['A']['sha256'][k] for k,v in build['sha256'].items() if k not in
                   ('runtime/python.zip','runtime/engine-manifest.json','runtime/build.json'))
    for arm,folder,prior in (('A',COST,'A'),('B',SUPPLY,'C'),('C',COST,'B')):
        assert builds[arm]['sha256']['runtime/python.zip']==read('exports',folder)[prior]['sha256']['runtime/python.zip']


def workers():
    """Compare ordered worker receipts including rejected pages, and actual offers before allocation."""
    identities()
    counts, views, july = {}, [], {}
    pinned=read('identity',HERE.parent/'observer-negative-lane-optimization')['inputs']
    for t in TURNS:
        baseline=read(f'{t}-A',COST/'raw')
        assert baseline['input']==pinned[str(t)] and baseline['runtime']['wasm']
        assert baseline['browser']=='156.0.8078.4'
        replay=baseline['replay']
        rows=replay['receipts']['rows']
        assert len(rows)==5 and replay['receipts']['checkpoint']==baseline['input']
        inputs=read(f'work-{t}-A',COST/'raw')['samples']
        groups=[g for row in inputs for g in row['detail']['groups']]
        counts[t]=dict(turns=len(rows),actions=sum(r['order_entries'] for r in rows),pages=len(replay['pages']),
                       offers=sum(p['offers'] for p in replay['pages']),groups=len(groups),
                       fresh=sum(sum(g[2].values()) for g in groups))
        for v,r in zip(baseline['views'],rows,strict=True):
            assert (v['turn'],v['rng'],v['save'])==(r['turn']-1,r['rng'],r['save'])
        views.extend(baseline['views'])
        for arm in ARMS:
            x=read(f'{t}-{arm}',RAW)
            for key in ('browser','input','runtime','views','replay'):
                assert x[key]==baseline[key],(t,arm,key)
            assert all(x[p]['allocator']=='malloc' for p in ('boot','loaded','end'))
            probe=read(f'work-{t}-{arm}',RAW)
            assert probe['mode']=='work' and probe['browser']==baseline['browser']
            for sample,ref,v in zip(probe['samples'],inputs,x['views'],strict=True):
                assert all(sample[k]==v[k] for k in ('turn','save','rng'))
                assert sample['detail']['groups']==ref['detail']['groups'],(arm,v['turn'])
                if t==736:
                    turn=v['turn']
                    counters=Counter(sample['detail']['wide'])+Counter(sample['detail']['small'])
                    july.setdefault(turn,{})[arm]=dict(
                        offers=sum(row['offers'] for row in replay['pages'] if row['turn']==turn),
                        groups=len(sample['detail']['groups']),
                        fresh=sum(sum(g[2].values()) for g in sample['detail']['groups']),
                        estimates=counters['winter_forecast.estimate'],
                        projections=counters['winter_forecast._project'])
    total=sum(map(Counter,counts.values()),Counter())
    assert total==dict(turns=20,actions=2100,pages=669,offers=6946,groups=735,fresh=2357)
    assert july[736]['D']['offers']==1910
    for device in ('desktop','touch'):
        for arm in ARMS:
            assert read(f'recovery-{device}-{arm}',RAW)==read(f'recovery-{device}-A',COST/'raw')
    proof=read('shadow')
    scalar=read('differential')
    assert proof==read('shadow',COST) and scalar==read('differential',SUPPLY)
    checks=sum((Counter(r['counts']) for r in scalar),Counter())
    assert all(checks[name]>0 for name in ('trip','strict_trip','scalar_limit','shipment','policy','donor','price'))
    for x,y in zip(scalar,sorted(views,key=lambda v:v['turn']),strict=True):
        assert all(x[k]==y[k] for k in ('turn','save','rng'))
    economic={}
    for v,audit,aa,bb,cc,dd in zip(views,proof,*(read('plans-'+arm,RAW) for arm in ARMS),strict=True):
        assert all(audit[k]==v[k] for k in ('turn','save','rng'))
        assert sha256(''.join(p[-1] for p in aa['plans']).encode()).hexdigest()==audit['plans_sha256']
        fact=economic[v['turn']]=dict(audit['counts'])
        assert (len(aa['plans']),sum(p[2] for p in aa['plans']))==(fact['plans'],fact['cities'])
        for arm,row in zip(ARMS,(aa,bb,cc,dd),strict=True):
            assert all(row[k]==v[k] for k in ('turn','save','rng'))
            assert row['plans']==aa['plans']
            callers={k:r for k,r in row['callers'].items() if k!='numerical_requests'}
            assert callers=={k:r for k,r in aa['callers'].items() if k!='numerical_requests'}
            fact[arm+'_rows']=row['callers']['numerical_requests']['cities']
        assert fact['A_rows']==fact['B_rows'] and fact['C_rows']==fact['D_rows']
    return dict(checkpoints=counts,total=total,supply=july,economic=economic,
                plans=sum(map(Counter,economic.values()),Counter()),scalar_checks=checks,recovery=['desktop','touch'])


def memory():
    import memcheck
    memcheck.RAW = memcheck.compare.RAW = memcheck.analyze.RAW = RAW
    data={arm:memcheck.audit(arm) for arm in ARMS}
    for record in data.values():
        assert record['turns']==100 and record['checksum']==data['A']['checksum']
        record['rss_ratio']=record['peak_rss_bytes']/data['A']['peak_rss_bytes']
        record['heap_ratio']=record['high_water_capacity']/data['A']['high_water_capacity']
        record['passed']=record['rss_ratio']<=1.10 and record['heap_ratio']<=1.20
    return data


if __name__=='__main__':
    command=sys.argv[1]
    assert command in ('workers','memory','campaigns','exports')
    fn=globals()[command]
    value=fn(Path(sys.argv[2])) if len(sys.argv)>2 else fn()
    print(json.dumps(value,indent=2))
