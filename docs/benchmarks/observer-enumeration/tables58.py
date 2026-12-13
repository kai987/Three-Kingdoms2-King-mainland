"""Markdown tables generated from checked raw receipts."""
from statistics import median
import json
from study58 import ARMS, RAW, TURNS, read, check, memory, profiles
from timing import analyze, host_summary, samples


def table(head,rows):
    print('| '+' | '.join(head)+' |')
    print('|---|'+'---:|'*(len(head)-1))
    for row in rows:
        assert len(row)==len(head)
        print('| '+' | '.join(map(str,row))+' |')
    print()


def ms(x):
    return f'{x:,.1f}'


def comparison(t):
    rows=[json.loads(line) for line in (RAW/'sessions.jsonl').read_text().splitlines()]
    print('## Uninstrumented browser measurements\n')
    print('Across all attempts the study checked',t['commands'],'completed commands from',t['sessions'],
          'browser sessions. Negative changes indicate lower latency. The timer starts at the observer command and includes the UI update. It excludes startup, loading the save, post-command checks and profiling.\n')
    for name in ('screen','confirmation'):
        if name not in t:
            continue
        phase=t[name]
        selected={(b['kind'],b['turn'],b['index'],b['accepted']) for b in phase['blocks'] if b['accepted'] is not None}
        accepted=[r for r in rows if (r['kind'],r['turn'],r['block'],5*r['cycle']+r['attempt']) in selected]
        arms=ARMS if name=='screen' else 'A'+t['screen']['selected']
        print('### '+name.capitalize()+'\n')
        print(len(selected),'of',len(phase['blocks']),'blocks qualified, covering',sum(len(samples(x)) for x in accepted),
              'commands. Each block used every build in its assigned order. The raw observations include every failed host check.\n')
        print('Median milliseconds. Each window pools the individual commands over five consecutive turns.\n')
        items=[]
        for kind,cases in phase['quiet'].items():
            for start,r in cases.items():
                items.append([kind+' '+str(start),r['builds']['A']['n'],
                              *[ms(r['builds'][a]['median']) for a in arms],
                              f"{r['changes'][arms[-1]]['percent']:+.2f}%"]+
                             ([f"{r['incremental']['percent']:+.2f}%"] if len(arms)==3 else []))
        table(['Checkpoint','n per arm',*arms,f'{arms[-1]} vs A']+(['E vs D'] if len(arms)==3 else []),items)
        july='confirm' if name=='confirmation' else 'restore'
        if 736 not in phase['quiet'].get(july,{}):
            continue
        r=phase['quiet'][july][736]
        print('July turn 736 distribution in milliseconds. Each win compares two session medians in the same block.\n')
        items=[]
        for arm,v in r['builds'].items():
            gates=phase.get('gates',{}).get(arm)
            outcome=('control' if arm=='A' else 'incomplete' if not gates else
                     ', '.join(k for k,b in gates['criteria'].items() if not b) or 'passed')
            wins='—' if arm=='A' else f"{r['changes'][arm]['wins']}/{len(v['blocks'])}"
            items.append([arm,*[ms(v[k]) for k in ('median','mean','p95','maximum')],wins,outcome])
        table(['Arm','Median','Mean','P95','Max','Wins vs A','Checks'],items)
        if len(arms)==3:
            print('E beat D on',r['incremental']['wins'],'of',len(r['builds']['A']['blocks']),'July blocks.\n')
        print('First attempts, before host exclusions. Restored medians in milliseconds.\n')
        table(['Turn',*arms],[[start,*[ms(r['builds'][a]['median']) for a in arms]]
                              for start,r in phase['first'][july].items()])
        if 736 in phase['quiet'].get('window',{}):
            w=phase['quiet']['window'][736]
            print('July sequence. Each position is the median at that position across sessions. The last row takes the median of complete session totals.\n')
            table(['Turn',*arms,'E vs A','E vs D'],
                  [[k,*[ms(r['builds'][a]['median']) for a in arms],ms(r['changes']['E']['ms']),ms(r['incremental']['ms'])]
                   for k,r in [*w['positions'].items(),('Total',w['totals'])]])
        print('Idle CPU percentages and one-minute load across qualifying sessions.\n')
        items=[]
        for arm in arms:
            chosen=[r for r in accepted if r['arm']==arm]
            idle,load=zip(*(host_summary(v['host']) for v in chosen))
            pre=[host_summary(v['preflight'][-1])[0] for v in chosen]
            items.append([arm,len(chosen),*[f'{x:.2f}' for x in (min(pre),min(idle),median(idle),median(load),max(load))]])
        table(['Arm','Sessions','Min preflight idle','Min session idle','Median idle','Median load','Max load'],items)


def diagnostic(data,mem):
    print('## Separate worker profiles\n')
    print('Three runs per build followed July turns 736–740. These probes include instrumentation overhead. Timers are nested and GC can overlap other work. Do not add these numbers to the uninstrumented turn times.\n')
    table(['Turn','A enumeration ms','D enumeration ms','E enumeration ms','E vs D','All E projections'],
          [[t,*[ms(v[a]['enumeration_ms']) for a in ARMS],
            f"{100*(v['E']['enumeration_ms']/v['D']['enumeration_ms']-1):+.2f}%",
            v['E']['quote_routes']+v['E']['quote_meals']] for t,v in data.items()])
    metrics={'Transport scheduling':'phase/transport scheduling','Economic planning':'phase/economic planning',
             'Other strategic AI':'phase/other strategic AI','Candidate enumeration':'enumeration_ms',
             'Offer cache refresh':'offer_refresh_ms','Allocation selection':'allocation_ms',
             'Seasonal projections':'seasonal_ms','Preparing projection inputs':'projection_inputs_ms',
             'Validation':'phase/validation','View construction':'phase/view construction',
             'Python through WASM':'abi_total_ms','WASM execution':'kernel_ms','GC overlap':'gc_ms'}
    table(['July 736 component (ms)',*ARMS],[[name,*[ms(data[736][a][key]) for a in ARMS]]
                                           for name,key in metrics.items()])
    print('## Process memory\n')
    print('One serial 100-turn run per build, in A, E, D order. Limits apply to peak command RSS for the browser process tree and to the Pyodide heap high-water mark. One trial cannot establish the long-run distribution.\n')
    table(['Arm','Peak RSS MiB','Ratio to A','Heap MiB','Ratio to A','Passed'],
          [[a,ms(r['peak_rss_bytes']/2**20),f"{r['rss_ratio']:.3f}",ms(r['high_water_capacity']/2**20),
            f"{r['heap_ratio']:.3f}",r['passed']] for a,r in mem.items()])


if __name__=='__main__':
    result=analyze()
    check(result,'results')
    comparison(result)
    diagnostic(profiles(),memory())
