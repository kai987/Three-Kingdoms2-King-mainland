"""Stage 5.5 identity, actual build, exact-replay and cost checks."""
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


ARMS = 'ARC'
REVS = read('revisions')['builds']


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
        if arm in 'AR':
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


def call_counts(row):
    result = Counter()
    for name,_,func,n,own,total in row['rows']:
        assert n>=0 and total>=own>=0
        result[name[:-3]+'.'+func] += n
    return result


def cache_history(arm, original):
    # The native scout examines 736,721,181,1 in one process. Chromium
    # restores a fresh worker per checkpoint. Verify the difference explicitly.
    result = {}
    for mode in ('fresh','warm','clear'):
        probe = read(f'route-181-{arm}-{mode}', RAW)
        row = probe['result']
        assert probe['mode']==mode
        assert all(row[k]==original[k] for k in ('save','turn','rng'))
        result[mode] = dict(projections=call_counts(row)['winter_forecast._project'],
                            hits=probe['after']['hits']-probe['before']['hits'],
                            misses=probe['after']['misses']-probe['before']['misses'])
        assert bool(probe['before']['currsize'])==(mode=='warm')
    fresh,warm = result['fresh'],result['warm']
    assert fresh==result['clear']
    assert warm['projections']==call_counts(original)['winter_forecast._project']
    assert fresh['projections']-warm['projections']==warm['hits']-fresh['hits']==fresh['misses']-warm['misses']
    return result


def verify_workers():
    totals, probes, work, history = {}, {}, {}, {}
    inputs = read('identity', HERE.parent/'observer-negative-lane-optimization')['inputs']
    for arm in ARMS:
        scout = read('scout-'+arm, RAW)
        assert [row['turn'] for row in scout]==list(TURNS)
        probes[arm] = {row['turn']:row for row in scout}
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
        work[turn] = {}
        for arm in ARMS:
            receipt = read(f'{turn}-{arm}',RAW)
            for key in ('browser','input','runtime','replay','views'):
                assert receipt[key]==a[key],(key,turn,arm)
            assert all(receipt[stage]['allocator']=='malloc' for stage in ('boot','loaded','end'))
            stats = probes[arm][turn]
            assert all(stats[k]==a['views'][0][k] for k in ('turn','save','rng'))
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
            first = Counter(samples[0]['detail']['wide']) + Counter(samples[0]['detail']['small'])
            calls = call_counts(stats)
            if turn==181:
                history[arm] = cache_history(arm,stats)
                calls['winter_forecast._project'] = history[arm]['fresh']['projections']
            for name in ('transport_capacity.loading','logistics._eligible','logistics._safe_options',
                         'winter_forecast._project','transport_capacity.physical','logistics_rules.minimum_shipment'):
                assert first[name]==calls[name],(arm,turn,name,first[name],calls[name])
            work[turn][arm] = dict(browser=first, native={k:calls[k] for k in (
                'granary_planning._eligible','granary_planning.profile','transport_capacity.ai_policy',
                'market_pricing.snapshot','transport_capacity.effective_cargo','supply_batch.cargo_limit',
                'logistics_rules._build_plan','supply_batch.nominal','staging_supply.active')})
        by_build = [x['native'] for x in work[turn].values()]
        assert len({v['transport_capacity.effective_cargo'] for v in by_build})==1
        for arm in ARMS:
            v = work[turn][arm]
            assert v['native']['transport_capacity.effective_cargo']==(
                v['browser'].get('transport_capacity.loading',0)+v['native']['supply_batch.cargo_limit'])
    assert [sum(t[k] for t in totals.values()) for k in ('turns','actions','pages','offers','groups','fresh')]==[
        20,2100,669,6946,735,2357]
    pages = [p for p in read('736-C',RAW)['replay']['pages'] if p['turn']==736]
    assert len(pages)==70 and sum(p['offers'] for p in pages)==1910
    for device in ('desktop','touch'):
        for arm in ARMS:
            assert read(f'recovery-{device}-{arm}',RAW)==read(f'recovery-{device}-A',PRIOR/'raw')
    diffs = read('differential')
    expected = [v for t in sorted(TURNS) for v in read(f'{t}-A',RAW)['views']]
    for x,y in zip(diffs,expected,strict=True):
        assert all(x[k]==y[k] for k in ('turn','rng','save'))
    costs = sum((Counter(r['counts']) for r in diffs),Counter())
    for name in ('physical','shipment','trip','strict_trip','regional_meal','donor','ordered_exclusions',
                 'price','policy','unstaged','outlook','scalar_limit','nominal'):
        assert costs[name]>0,name
    return dict(checkpoints=totals,first_turn_work=work,scalar_checks=costs,route_cache_181=history,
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
