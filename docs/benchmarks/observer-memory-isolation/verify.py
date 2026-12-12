"""Recompute results offline. Keep the Stage 4.8 decision separate."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
RAW = HERE/'raw'
LAST = HERE.parent/'observer-fresh-quotes'
sys.path.insert(0, str(HERE.parent/'observer-allocations'))
import compare
import analyze
from preflight import check_native

compare.RAW = analyze.RAW = RAW


def read(file):
    return json.loads(file.read_text())


def require(value, message):
    if not value:
        raise ValueError(message)


def parity():
    totals = compare.compare()
    for t in compare.TURNS:
        for arm in 'AB':
            saved = f'{t}-{arm}.json'
            current = read(RAW/saved)
            prior = read(LAST/'raw'/saved)
            require(all(current[k] == prior[k] for k in ('browser', 'runtime', 'input', 'replay', 'views')),
                    f'Changed observable outcome or runtime: {saved}')
    require(read(HERE/'inputs.json')['archived_native']==check_native(), 'Native archive changed')
    return totals



def log_checks(stages):
    from memory import ORDER
    rows = list(map(json.loads,(RAW/'host.jsonl').read_text().splitlines()))
    expected = []
    for name,sequence in ORDER.items():
        for i,pair in enumerate(sequence,1):
            expected.append(('preflight',f'{name}-{i}'))
            for j,arm in enumerate(pair,1):
                expected.extend((event,f'{name}-{i}-{j}-{arm}') for event in ('begin','end'))
    for name in ('windows',*stages):
        expected.extend((event,name) for event in ('preflight','begin','end'))
    for mode in ('desktop','touch'):
        for arm in 'AB':
            expected.extend((event,f'recovery-{mode}-{arm}') for event in ('begin','end'))
    sequence=[]
    for index,r in enumerate(rows):
        key = r['event'],r['label']
        if r['event']=='preflight':
            if r['load'][0]>r['cpu'] or r['available_pct']<20:
                require(index+1<len(rows) and rows[index+1]['event']=='preflight'
                        and rows[index+1]['label']==r['label'],'Missing quiet start')
                continue
        sequence.append(key)
    require(sequence==expected,'Trial order or completeness')
    return dict(preflight_waits=len(rows)-len(sequence),
                low_available_pct=min(r['available_pct'] for r in rows),
                samples=len(rows), completed=sum(r['event']=='end' for r in rows),
                load_max=max(r['load'][0] for r in rows),
                busy_ends=[r['label'] for r in rows if r['event']=='end' and r['load'][0]>r['cpu']])


def safety():
    from memory import study
    old = read(LAST/'results.json')
    require(not old['qualified'] and old['timing_passed'] and not old['memory_passed'], 'Earlier result changed')
    require(old['runtime']['A']['memory']['checksum']==old['runtime']['B']['memory']['checksum'],
            'Earlier browser runs diverged')
    start = study('startup',read(RAW/'736-A.json')['views'][0]['save'])
    memory = study('memory',old['runtime']['A']['memory']['checksum'])
    return {'startup':start, 'memory':memory}


def recovery():
    expected = read(RAW/'736-A.json')['views']
    for device in ('desktop','touch'):
        a,b=(read(RAW/f'recovery-{device}-{arm}.json') for arm in 'AB')
        require(a==b and a['device']==device and a['browser']==read(RAW/'736-A.json')['browser'],device)
        require(a['restart_checksum']==expected[1]['save'],'Worker restart')
        require([r['failure'] for r in a['results']]==['control','missing_employee','stale_catalog','unknown_version'],
                'Recovery coverage')
        for r in a['results']:
            require(r['checksum']==expected[0]['save'] and r['commands']==1 and
                    r['fullReads']==int(r['failure']!='control'),'Duplicate or incorrect recovery')
    return True


def summary():
    metrics = safety()
    windows, stages = analyze.windows(), analyze.gates()
    timing = all(x['passed'] for x in windows.values()) and stages.get('confirm',{}).get('passed',False)
    if 'confirm' not in stages:
        require(not list(RAW.glob('confirm*.json')),'Confirmation after failed screen')
    return dict(counts=parity(),**metrics, windows=windows, stages=stages, host=log_checks(stages),
                recovery=recovery(), timing_passed=timing, memory_passed=metrics['memory']['passed'],
                benchmark_passed=timing and metrics['memory']['passed'])


def main():
    if not __debug__:
        raise RuntimeError('Run without -O so the archived checks are active')
    if sys.argv[1:]==['memory']:
        print(json.dumps(dict(counts=parity(),**safety()),indent=2))
        return
    if sys.argv[1:]==['parity']:
        print(json.dumps(parity(),indent=2))
        return
    print(json.dumps(summary(), indent=2))


if __name__=='__main__':
    main()
