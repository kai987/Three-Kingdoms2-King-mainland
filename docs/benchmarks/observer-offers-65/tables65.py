"""Render only measurements, including first-attempt data and disqualified sessions."""
import json
from collections import Counter
from statistics import median
from study65 import ARMS, RAW, read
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
    return [*[metric(item['builds'][k]['median']) for k in ARMS],f"{item['changes']['M']['percent']:+.2f}%"]


def measurements(result):
    if not result["sessions"]:
        return
    rows=[json.loads(line) for line in (RAW/'sessions.jsonl').read_text().splitlines()]
    print('## Complete browser turns\n')
    print(f"{result['commands']:,} timed commands across {result['sessions']} completed browser sessions, including attempts excluded by the load limits. Times are in milliseconds. A restore starts each command from the same save. A window runs five consecutive commands from that checkpoint.\n")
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
        table(['Turn','n per build','K median','M median','Change','First K','First M'],stats)
        key='confirm' if section=='confirmation' else 'restore'
        july=stage['quiet'].get(key,{}).get(736)
        if july:
            table(['July 736','Median','Mean','P95','Maximum','Pairs won vs K'],
                  [[a,*[metric(item[k]) for k in ('median','mean','p95','maximum')],
                    '—' if a=='K' else f"{july['changes'][a]['wins']}/{len(item['blocks'])}"]
                   for a,item in july['builds'].items()])
        if 736 in stage['quiet'].get('window',{}):
            w=stage['quiet']['window'][736]
            table(['July sequence','K median','M median','Change'],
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
    print('J uses the feasibility checks alone on this control. M adds sharing of verified route rankings, trip and meal prices and native path summaries. Only K and M were timed. Pass trip calls include lookups that can hit an existing cache. Summary counts cover native forest output across the complete command.\n')
    isolated=read('parity')['isolation']
    table(['Operation','July K','July J','July M','20 turns K','20 turns J','20 turns M'],
          [[k,*[isolated[d][a].get(k,0) for d in ('july','totals') for a in 'KJM']]
           for k in ('paths','summaries','rankings','safe_options','trip','seasonal_meals',
                     'unit_reads','certificate_prices','projection','reason_maps')])
    facts=read('parity')['feasibility']
    first={a:read('feasibility-'+a,RAW)[0]['counts'] for a in ARMS}
    table(['Feasibility','July K','July M','20 turns K','20 turns M'],
          [[k,*[data[a].get(k,0) for data in (first,facts) for a in ARMS]]
           for k in ('distinct_trips','only_unfunded','unfunded_calls','unfunded_checked','source_rations',
                     'too_late_or_already_covered','empty_skipped','first_balance','reused_balance')])
    generation=read('parity')['generation']
    july={a:read('generation-'+a,RAW)[0] for a in ARMS}
    assert all(v['turn']==736 for v in july.values())
    keys=('groups','source_visits','pairs','donor_passes','donor_checks','crew_selection','after','trip',
          'meal','ordinary','ordinary_constructed','ordinary_empty','market_candidate',
          'granary_candidate','lane_records','rejections')
    table(['Operation','July K','July M','20 turns K','20 turns M'],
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
    table(['Work','July K','July M','20 turns K','20 turns M'],
          [['`'+key+'`',*[str(data[arm].get(key,0)) for data in (calls,totals) for arm in ARMS]] for key in keys])
    print('The worker profile uses three separate restores. These medians include profiling overhead. Selected phases and nested costs overlap.\n')
    data=read('profiles')['736']
    keys=sorted(k for k in data['K'] if k.startswith('phase/'))
    keys.extend(['enumeration_ms','abi_total_ms','copy_ms'])
    table(['Worker measurement in ms','K','M'],[[key.removeprefix('phase/'),*[metric(data[a].get(key,0)) for a in ARMS]] for key in keys])
    mem=read('memory')
    print('One 100-command memory run per build with three reloads and a scenario switch and return. Values in MiB.\n')
    table(['Build','Peak command RSS','Pyodide high water','End capacity','Checks'],
          [[a,*[metric(mem[a][k]/2**20) for k in ('peak_rss_bytes','high_water_capacity','last_capacity')],
           'Pass' if mem[a]['passed'] else 'Failed'] for a in ARMS])


if __name__=='__main__':
    measurements(analyze())
    work()
