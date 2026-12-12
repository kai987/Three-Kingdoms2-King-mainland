"""Recalculate raw RSS, split startup and growth, and enforce the frozen ceilings."""
from itertools import groupby
import json
from pathlib import Path
from statistics import median

RAW = Path(__file__).resolve().parent/'raw'
ORDER = {'startup': ('AA','BB','BB','AA'), 'memory': ('AB','BA','BA','AB')}
BROWSER = '156.0.8078.4'


def require(value, why):
    if not value:
        raise ValueError(why)


def sample_rows(rows, count):
    """Preserve simultaneous readings and count only in-command polls for RSS."""
    expected = ['cold','ready','restored']
    for index in range(1,count+1):
        expected.extend([f'command-{index}',f'turn-{index}'])
    expected.extend(['reload-1','reload-2','reload-3','other-scenario','restored-original'])
    observed = {}
    last = -1
    for label,block in groupby(rows, key=lambda r:r['label']):
        group = list(block)
        require(label not in observed and (label.startswith('command-') or len(group)==1),label)
        for row in group:
            require(row['ms'] >= last,'Out-of-order process sample')
            last = row['ms']
            require('browser' in row['byType'] and all(v['count']>0 and v['bytes']>=0
                    for v in row['byType'].values()),'Process roles')
            total = sum(v['bytes'] for v in row['byType'].values())
            require(total == row['bytes'] and total>0, 'Process RSS sum')
        observed[label] = max(group,key=lambda r:r['bytes'])
    require(list(observed)==expected,'Unexpected sample labels')
    return observed


def reading(data, count, expected_checksum):
    require(data['browser']==BROWSER and data['device']=='desktop','Chromium version or device')
    require(len(data['peaks'])==count and data['checksum']==expected_checksum,'Campaign or round-trip checksum')
    samples = sample_rows(data['processSamples'],count)
    require(samples['cold']['bytes']==data['coldRss'],'Initial RSS changed')
    steps = [samples[f'command-{n}'] for n in range(1,count+1)]
    require([s['bytes'] for s in steps]==data['peaks'],'Raw command peaks changed')
    snapshots = data['snapshots']
    require([r['label'] for r in snapshots]==[k for k in samples if k!='cold' and not k.startswith('command-')],
            'Snapshot labels')
    turns = [None,736,*range(737,737+count),*([736+count]*3),1,736+count]
    require([r['turn'] for r in snapshots]==turns,'Turn sequence')
    for s in snapshots:
        require(s['rss']==samples[s['label']]['bytes'] and s['buffers'][2]==0, 'Stale snapshot or retained buffer')
    end = samples[f'turn-{count}']
    peak = max(steps,key=lambda r:r['bytes'])
    loaded = samples['restored']['bytes']
    ready = samples['ready']['bytes']
    by_phase = {name:samples[name]['byType'] for name in ('cold','ready','restored',peak['label'],end['label'],
                                                          'restored-original')}
    return dict(cold=data['coldRss'],ready=ready,loaded=loaded,startup_ms=data['startupMs'],
                first=steps[0]['bytes'],peak=peak['bytes'],peak_at=peak['label'],end=end['bytes'],
                load_growth=loaded-ready, command_growth=peak['bytes']-loaded,
                end_growth=end['bytes']-loaded,median_peak=median(data['peaks']),
                last_ten=median(data['peaks'][-10:]),samples=len(data['processSamples']),
                roles=by_phase,heap=max(r['heap'] for r in snapshots),
                main_js=max(r['jsMainUsed'] for r in snapshots),
                worker_js=max(r['jsWorkerUsed'] for r in snapshots),
                tracked_after_reload=snapshots[-1]['python']['tracked'],checksum=data['checksum'])


def gate(a,b):
    return dict(peak_ratio=b['peak']/a['peak'], capacity_ratio=b['heap']/a['heap'],
                rss_ok=10*b['peak']<=11*a['peak'], wasm_ok=5*b['heap']<=6*a['heap'])


def compare_observations(phase,rows):
    groups = ORDER[phase]
    require(len(rows)==8 and ''.join(r['arm'] for r in rows)==''.join(groups), 'Pair order')
    comparisons = []
    for idx,pair in enumerate(groups):
        first,second = rows[idx*2:idx*2+2]
        a,b = (second,first) if pair=='BA' else (first,second)
        diff = {k:b[k]-a[k] for k in ('cold','ready','loaded','first','peak','end','command_growth','end_growth')}
        comparisons.append(dict(pair=pair,delta=diff,**gate(a,b)))
    metrics = ('cold','ready','loaded','first','peak','end','load_growth','command_growth','end_growth',
               'median_peak','last_ten','heap','main_js','worker_js','tracked_after_reload')
    summary = {}
    for arm in 'AB':
        subset = [r for r in rows if r['arm']==arm]
        summary[arm] = dict(peak=max(r['peak'] for r in subset),heap=max(r['heap'] for r in subset),
                            medians={k:median(r[k] for r in subset) for k in metrics})
    result = dict(runs=rows, comparisons=comparisons, summary=summary)
    if phase=='memory':
        combined = gate(summary['A'],summary['B'])
        result.update(overall=combined,
                      passed=all(r['rss_ok'] and r['wasm_ok'] for r in [combined,*comparisons]))
    return result


def study(phase,checksum):
    rows = []
    for i,pair in enumerate(ORDER[phase],1):
        for j,arm in enumerate(pair,1):
            name = f'{phase}-{i}-{j}-{arm}'
            data=json.loads((RAW/(name+'.json')).read_text())
            rows.append(dict(name=name,arm=arm,**reading(data,1 if phase=='startup' else 100,checksum)))
    return compare_observations(phase,rows)
