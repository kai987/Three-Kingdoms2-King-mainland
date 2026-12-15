"""Render only measurements, including first-attempt data and disqualified sessions."""
import json
from collections import Counter
from statistics import median
from study66 import ARMS, RAW, read
from timing import analyze, host_summary, samples


def table(head,rows):
    def row(values):
        print('| '+' | '.join(map(str,values))+' |')
    row(head)
    row(['---']+['---:']*(len(head)-1))
    for values in rows:
        assert len(values)==len(head)
        row(values)
    print()


def metric(value):
    return f'{value:,.2f}'


def pair(item):
    return [*[metric(item['builds'][k]['median']) for k in ARMS],f"{item['changes']['N']['percent']:+.2f}%"]


def measurements(result):
    if not result["sessions"]:
        return
    rows=[json.loads(line) for line in (RAW/'sessions.jsonl').read_text().splitlines()]
    print('## Complete browser turns\n')
    print(f"{result['commands']:,} timed commands across {result['sessions']} completed browser sessions, including attempts excluded by the load limits. Times are in milliseconds. A restore starts each command from the same save. A window runs five consecutive commands with checks between turns. Cold uses one command per fresh browser. Continuous runs 30 turns with a single final check.\n")
    for label,section in [('Screen','screen'),('Fresh July confirmation','confirmation')]:
        if section not in result:
            continue
        stage=result[section]
        blocks=stage['blocks']
        accepted={(b['kind'],b['turn'],b['index'],b['accepted']) for b in blocks if b['accepted'] is not None}
        clean=[r for r in rows if (r['kind'],r['turn'],r['block'],5*r['cycle']+r['attempt']) in accepted]
        print('### '+label+'\n')
        print(len(accepted),'of',len(blocks),'pairs qualified, covering',sum(len(samples(x)) for x in clean),
              'commands. The first-attempt columns include complete first attempts even when host load disqualified the pair.\n')
        stats=[]
        for kind,cases in stage['quiet'].items():
            for start,r in cases.items():
                first=stage['first'][kind][start]
                stats.append([kind.title()+' '+str(start),r['builds']['K']['n'],*pair(r),
                              *[metric(first['builds'][k]['median']) for k in ARMS]])
        table(['Turn','n per build','K median','N median','Change','First K','First N'],stats)
        key='confirm' if section=='confirmation' else 'restore'
        july=stage['quiet'].get(key,{}).get(736)
        if july:
            table(['July 736','Median','Mean','P95','Maximum','Pairs won vs K'],
                  [[a,*[metric(item[k]) for k in ('median','mean','p95','maximum')],
                    '—' if a=='K' else f"{july['changes'][a]['wins']}/{len(item['blocks'])}"]
                   for a,item in july['builds'].items()])
        if 736 in stage['quiet'].get('window',{}):
            w=stage['quiet']['window'][736]
            table(['July sequence','K median','N median','Change'],
                  [[k,*pair(r)] for k,r in [*w['positions'].items(),('Five-turn total',w['totals'])]])
        if clean:
            quality=[]
            for arm in ARMS:
                chosen=[r for r in clean if r['arm']==arm]
                idle,load=zip(*(host_summary(r['host']) for r in chosen))
                pre=[host_summary(r['preflight'][-1])[0] for r in chosen]
                quality.append([arm,len(chosen),*map(metric,(min(pre),min(idle),median(idle),median(load),max(load)))])
            table(['Build','Sessions','Min preflight idle %','Min idle %','Median idle %','Median load','Peak load'],quality)


def work():
    print('## Separate diagnostics\n')
    generation=read('parity')['generation']
    july={a:read('generation-'+a,RAW)[0] for a in ARMS}
    assert all(v['turn']==736 for v in july.values())
    keys=('groups','source_visits','pairs','donor_passes','donor_checks','crew_selection','after','trip',
          'meal','ordinary','ordinary_constructed','ordinary_empty','market_candidate',
          'granary_candidate','lane_records','rejections')
    table(['Operation','July K','July N','20 turns K','20 turns N'],
          [['`'+key+'`',*[july[a]['calls'].get(key,0) for a in ARMS],
            *[generation[a].get(key,0) for a in ARMS]] for key in keys])
    print('Counts from separate supply replays. The two rows prefixed with `turn_` include all callers. Other rows count work inside fresh offer groups. No counters ran in the latency sessions.\n')
    calls=read('parity')['calls']['736']
    totals={a:Counter() for a in ARMS}
    for row in read('parity')['calls'].values():
        for a in ARMS:
            totals[a].update(row[a])
    keys=('wide_calls','small_calls','batches','projection','small_projection','certificate_prices',
          'safe_options','physical','loss_profiles','meal','ration_budget','turn_receipt_scan',
          'turn_conflicts','reason_maps','granary_sources','market_sources','offers_local',
          'offers_ordinary','offers_granary','offers_regional')
    table(['Work','July K','July N','20 turns K','20 turns N'],
          [['`'+key+'`',*[str(data[arm].get(key,0)) for data in (calls,totals) for arm in ARMS]] for key in keys])
    print('The worker profile uses three separate restores. These medians include profiling overhead. Selected phases and nested costs overlap.\n')
    data=read('profiles')['736']
    keys=sorted(k for k in data['K'] if k.startswith('phase/'))
    keys.extend(['enumeration_ms','abi_total_ms','copy_ms'])
    table(['Worker measurement in ms','K','N'],[[key.removeprefix('phase/'),*[metric(data[a].get(key,0)) for a in ARMS]] for key in keys])
    mem=read('memory')
    print('One 100-command memory run per build with three reloads and a scenario switch and return. Values in MiB.\n')
    table(['Build','Peak command RSS','Pyodide high water','End capacity','Checks'],
          [[a,*[metric(mem[a][k]/2**20) for k in ('peak_rss_bytes','high_water_capacity','last_capacity')],
           'Pass' if mem[a]['passed'] else 'Failed'] for a in ARMS])


def diagnostics():
    diag=read('diagnostics')
    print('## Startup and collection traces\n')
    table(['Preview layout','K','N'],[
        [name,*[f'{read("layout-"+arm, RAW)[key]:,}' for arm in ARMS]]
        for key,name in [('containers','Distinct preview lists and dictionaries'),
                         ('fresh_on_second','New preview containers in a second encoded view')]])
    print('July command GC time in milliseconds, averaged at each position over two instrumented sessions. Restore requests a save between commands. Nosave only exports after the last restored command. Continuous loads once and advances through 740. The last column includes collection time during load and save.\n')
    rows=[]
    for k,modes in diag['arms'].items():
        for mode,r in modes.items():
            pos=r['by_position_gc_ms']
            rows.append([k.replace('_paired',' paired'),mode,*map(metric,pos),*(['—'] if len(pos)==4 else []),
                         metric(r['mean_total_gc_ms'])])
    table(['Build','Mode','1','2','3','4','5','Session GC'],rows)
    print('K paired and N ran in alternating order after the two earlier experiments. The remaining trace tables use only these two builds. Nested spans overlap. Worker time includes execution, allocation, garbage collection and conversion. Outside covers the rest of the complete browser command. Startup measures the start click through the first usable view.\n')
    rows=[]
    for arm in ('K_paired','N'):
        for mode,v in diag['arms'][arm].items():
            obs=v['replicates']
            rows.append([arm[0],mode,metric(median(r['ready_ms'] for r in obs)),
                         *[metric(median(r['operations'][k]['worker_ms']/r['operations'][k]['count'] for r in obs))
                           for k in ('/api/load','/api/save')],
                         *[metric(v['medians'][k]) for k in ('worker_ms','encode_ms','convert_ms','outside_ms')]])
    table(['Arm','Mode','Start','Load','Save','Worker','Encode','Convert','Outside'],rows)
    rows=[]
    for arm in ('K_paired','N'):
        runs=[r for v in diag['arms'][arm].values() for r in v['replicates']]
        rows.append([arm[0],*[metric(fn(r[k]/2**20 for r in runs)) for k,fn in [
            ('start_capacity',median),('heap_growth',max),('in_use_start',median),
            ('in_use_high_sample',max),('in_use_end',median)]],
            metric(sum(r['operations']['/api/command']['js_gc_ms'] for r in runs)),
            metric(sum(sum(r['js_gc_ms']) for r in runs))])
    print('Heap values in MiB. Allocator samples bracket requests and exclude any intervening peak. JS totals cover MajorGC and MinorGC events on their marked threads in the 26 command intervals per build.\n')
    table(['Arm','Start capacity','Max growth','Start in use','Max sampled','End in use','Worker JS GC ms','Page JS GC ms'],rows)


def continuity():
    result=analyze()
    rows=[]
    for k,r in result['screen']['quiet']['continuous'].items():
        rows.append([k,*[metric(r['builds'][arm][name]) for name in ('median','p95','maximum') for arm in ARMS]])
    print('## Uninterrupted spectating\n')
    print('Two sessions per build and starting point. Each advances 30 turns with one load and one final digest. These distributions cover different game dates, including July 736 when starting at 721.\n')
    table(['First turn','K median','N median','K P95','N P95','K max','N max'],rows)


if __name__=='__main__':
    measurements(analyze())
    continuity()
    diagnostics()
    work()
