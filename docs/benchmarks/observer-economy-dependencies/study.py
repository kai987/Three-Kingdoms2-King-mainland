"""Stage 5.6 identity, actual build, exact-replay and cost checks."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
RAW = HERE/'raw'
PRIOR = HERE.parent/'observer-supply-isolation'
sys.path.insert(0, str(PRIOR))
from parity import TURNS
from check_campaigns import compare
from builds import changed, digest

if not __debug__:
    raise RuntimeError('Assertions must be enabled')


def read(name, folder=HERE):
    return json.loads((folder/(name+'.json')).read_bytes())


def git(*args):
    return subprocess.check_output(['git',*args],text=True).strip()


def check(value,name):
    assert json.loads(json.dumps(value))==read(name),name


ARMS = 'AB'
REVS = read('revisions')['builds']


def validated(arm):
    if arm=='A':
        return REVS[arm]
    assert arm=='B'
    fix = read('inventory')
    rev = fix['corrected']
    assert git('rev-parse',rev+'^')==REVS['B']==fix['measured']
    path = 'tools/ci/test-groups.json'
    assert git('diff','--name-only',REVS['B'],rev)==path
    before,after = (json.loads(git('show',v+':'+path)) for v in (REVS['B'],rev))
    missing = fix['missing_module']
    assert missing=='tests/test_remake_economic_dependencies.py'
    assert git('show',rev+':'+missing)
    assert after['modules'].pop(missing)==dict(tier='related',groups=['economy','logistics','people','map','save'])
    assert before==after and fix['conclusion']=='failure' and fix['failures']
    return rev


def exports(out):
    prior = read('builds',PRIOR)['builds']
    keys = list(prior['A']['sha256'])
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
        diff = git('diff','--name-only',REVS['A'],rev,'--','source/remake').splitlines()
        assert changed(modules['A'],modules[arm])==diff
        if arm!='A':
            assert changed(files['A'],fs)==['runtime/build.json','runtime/engine-manifest.json','runtime/python.zip']
        if arm=='A':
            for k in keys:
                if k not in ('runtime/build.json','runtime/engine-manifest.json'):
                    assert fs[k]==prior[arm]['sha256'][k]
        entries[arm] = dict(commit=rev,content=meta['content_sha256'],files=len(fs),
                            sha256={k:fs[k] for k in keys},modules_changed=diff,
                            pyodide=meta['pyodide_version'])
    return entries


def campaigns(out):
    expected = read('campaigns',PRIOR)['A']
    results = {}
    for arm in ARMS:
        results[arm] = compare(out/'years-A',out/('years-'+arm))
        assert expected==results[arm]
    return results


def verify_workers():
    totals = {}
    inputs = read('identity', HERE.parent/'observer-negative-lane-optimization')['inputs']
    reference = []
    for turn in TURNS:
        a = read(f'{turn}-A',PRIOR/'raw')
        assert a['input']==inputs[str(turn)] and a['browser']=='156.0.8078.4'
        assert a['runtime']['wasm']
        replay = a['replay']
        rows = replay['receipts']['rows']
        assert replay['receipts']['checkpoint']==a['input'] and len(rows)==5
        for v,row in zip(a['views'],rows,strict=True):
            assert v['turn']==row['turn']-1 and v['save']==row['save'] and v['rng']==row['rng']
        groups = read(f'work-{turn}-A',PRIOR/'raw')['samples']
        all_groups = [g for row in groups for g in row['detail']['groups']]
        totals[turn] = dict(turns=len(rows),actions=sum(row['order_entries'] for row in rows),
                            pages=len(replay['pages']),offers=sum(p['offers'] for p in replay['pages']),
                            groups=len(all_groups),fresh=sum(sum(g[2].values()) for g in all_groups))
        reference.extend(a["views"])
        for arm in ARMS:
            receipt = read(f'{turn}-{arm}',RAW)
            for key in ('browser','input','runtime','replay','views'):
                assert receipt[key]==a[key],(key,turn,arm)
            assert all(receipt[stage]['allocator']=='malloc' for stage in ('boot','loaded','end'))
            probe = read(f'work-{turn}-{arm}',RAW)
            assert probe['browser']==a['browser'] and probe['mode']=='work'
            samples = probe['samples']
            for obs,ref,v in zip(samples,groups,a['views'],strict=True):
                assert all(obs[k]==v[k] for k in ('turn','save','rng'))
                detail = obs['detail']
                assert detail['groups']==ref['detail']['groups'],(arm,turn,'ordered fresh offers')
                for size in ('wide','small'):
                    for k in ('unique_trips','unique_capacity','unique_directed','Pass._ordinary',
                              'logistics_rules.minimum_shipment','Network.shipment','Pass._search_routes',
                              'Planner.options','Planner._source_offer','regional_procurement._meal'):
                        assert detail[size].get(k,0)==ref['detail'][size].get(k,0),(arm,turn,size,k)
    assert [sum(t[k] for t in totals.values()) for k in ('turns','actions','pages','offers','groups','fresh')]==[
        20,2100,669,6946,735,2357]
    pages = [p for p in read('736-B',RAW)['replay']['pages'] if p['turn']==736]
    assert len(pages)==70 and sum(p['offers'] for p in pages)==1910
    for device in ('desktop','touch'):
        for arm in ARMS:
            assert read(f'recovery-{device}-{arm}',RAW)==read(f'recovery-{device}-A',PRIOR/'raw')
    profiles = [read('plans-'+a,RAW) for a in ARMS]
    shadow = read('shadow')
    work = {}
    for view, a, b, proof in zip(reference,*profiles,shadow,strict=True):
        for row in (a,b,proof):
            assert all(row[k]==view[k] for k in ('turn','rng','save'))
        assert a['plans']==b['plans']
        assert proof['plans_sha256']==sha256(''.join(p[-1] for p in a['plans']).encode()).hexdigest()
        plans = sum(p[2] for p in a['plans'])
        assert (proof['counts']['plans'],proof['counts']['cities'])==(len(a['plans']),plans)
        callers = [dict(row['callers']) for row in (a,b)]
        requests = [row.pop('numerical_requests') for row in callers]
        assert callers[0]==callers[1] and requests[0]['plans']==requests[1]['plans']
        counts = dict(proof['counts'])
        for arm,row,req in zip(ARMS,(a,b),requests,strict=True):
            counts[arm+'_rows'] = req['cities']
            for name in ('military_budget.budgets','faction_economy.capacity','city_economy.absent_troops',
                         'city_economy.monthly_income','facilities.emergency_quote'):
                counts[arm+'_'+name] = sum(n for fn,n,*_ in row['calls_own_total_us'] if fn==name)
        work[view['turn']] = counts
    return dict(checkpoints=totals,work=work,total=sum(map(Counter,work.values()),Counter()),
                recovery=['desktop','touch'],july_first_offers=1910)


if __name__=='__main__':
    target = sys.argv[1]
    if target=='parity':
        result = verify_workers()
    elif target in ('campaigns','exports'):
        result = globals()[target](Path(sys.argv[2]))
    else:
        raise SystemExit('Choose exports, campaigns or parity')
    print(json.dumps(result,indent=2))
