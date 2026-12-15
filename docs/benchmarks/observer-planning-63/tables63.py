"""Render only measurements, including first-attempt data and disqualified sessions."""
import json
from collections import Counter
from statistics import median
from study63 import ARMS, RAW, read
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
    return [*[metric(item['builds'][k]['median']) for k in ARMS],f"{item['changes']['K']['percent']:+.2f}%"]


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
                stats.append([kind.title()+' '+str(start),r['builds']['H']['n'],*pair(r),
                              *[metric(first['builds'][k]['median']) for k in ARMS]])
        table(['Turn','n per build','H median','K median','Change','First H','First K'],stats)
        key='confirm' if section=='confirmation' else 'restore'
        july=stage['quiet'].get(key,{}).get(736)
        if july:
            table(['July 736','Median','Mean','P95','Maximum','Pairs won vs H'],
                  [[a,*[metric(item[k]) for k in ('median','mean','p95','maximum')],
                    '—' if a=='H' else f"{july['changes'][a]['wins']}/{len(item['blocks'])}"]
                   for a,item in july['builds'].items()])
        if 736 in stage['quiet'].get('window',{}):
            w=stage['quiet']['window'][736]
            table(['July sequence','H median','K median','Change'],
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
    print('Untimed native replay counts. Dictionary rows count direct Python calls from simulation modules. Plan copies count dictionary copies from the budget and plan functions only. A borrowed base row is private before the result leaves the planner.\n')
    planning=read('parity')['planning']
    table(['Planning operation','July H','July K','20 turns H','20 turns K'],
          [['`'+k+'`',*[planning[d][a].get(k,0) for d in ('july','totals') for a in ARMS]]
           for k in ('plans','priced_rows','borrowed_rows','private_rows','plan_copies','dict_copies',
                     'dict_lookups','plan_lookups','eligibility_checks','roster_scans','official_checks','governor_checks','generated_ref_checks',
                     'city_defaults','march_reads','base_leg_quotes','normalization_calls')])
    generation=read('parity')['generation']
    july={a:read('generation-'+a,RAW)[0] for a in ARMS}
    assert all(v['turn']==736 for v in july.values())
    keys=('groups','source_visits','pairs','donor_passes','donor_checks','crew_selection','after','trip',
          'meal','ordinary','ordinary_constructed','ordinary_empty','market_candidate',
          'granary_candidate','lane_records','rejections')
    table(['Operation','July H','July K','20 turns H','20 turns K'],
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
    table(['Work','July H','July K','20 turns H','20 turns K'],
          [['`'+key+'`',*[str(data[arm].get(key,0)) for data in (calls,totals) for arm in ARMS]] for key in keys])
    print('The worker profile uses three separate restores. These medians include profiling overhead. Selected phases and nested costs overlap.\n')
    data=read('profiles')['736']
    keys=sorted(k for k in data['H'] if k.startswith('phase/'))
    keys.extend(['enumeration_ms','abi_total_ms','copy_ms'])
    table(['Worker measurement in ms','H','K'],[[key.removeprefix('phase/'),*[metric(data[a].get(key,0)) for a in ARMS]] for key in keys])
    mem=read('memory')
    print('One 100-command memory run per build with three reloads and a scenario switch and return. Values in MiB.\n')
    table(['Build','Peak command RSS','Pyodide high water','End capacity','Checks'],
          [[a,*[metric(mem[a][k]/2**20) for k in ('peak_rss_bytes','high_water_capacity','last_capacity')],
           'Pass' if mem[a]['passed'] else 'Failed'] for a in ARMS])


if __name__=='__main__':
    measurements(analyze())
    work()
