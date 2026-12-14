"""Render only measurements, including first-attempt data and disqualified sessions."""
import json
from statistics import median
from study59 import ARMS, RAW, read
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
    return [*[metric(item['builds'][k]['median']) for k in ARMS],f"{item['changes']['F']['percent']:+.2f}%"]


def measurements(result):
    rows=[json.loads(line) for line in (RAW/'sessions.jsonl').read_text().splitlines()]
    print('## Complete browser turns\n')
    print(f"{result['commands']:,} timed commands across {result['sessions']} completed browser sessions, including the host exclusions below. Times are in milliseconds. A restore starts each command from the same save. A window runs five consecutive commands from that checkpoint.\n")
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
                stats.append([kind.title()+' '+str(start),r['builds']['E']['n'],*pair(r),
                              *[metric(first['builds'][k]['median']) for k in ARMS]])
        table(['Turn','n per build','E median','F median','Change','First E','First F'],stats)
        key='confirm' if section=='confirmation' else 'restore'
        july=stage['quiet'].get(key,{}).get(736)
        if july:
            table(['July 736','Median','Mean','P95','Maximum','Pairs won vs E'],
                  [[a,*[metric(item[k]) for k in ('median','mean','p95','maximum')],
                    '—' if a=='E' else f"{july['changes'][a]['wins']}/{len(item['blocks'])}"]
                   for a,item in july['builds'].items()])
        if 736 in stage['quiet'].get('window',{}):
            w=stage['quiet']['window'][736]
            table(['July sequence','E median','F median','Change'],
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
    print('Native July 736 operation counts include generator resumes. Counts for the route iterator include its final exhaustion. A lookup can return an existing set. The browser timing runs had no such instrumentation.\n')
    calls=read('parity')['calls']['736']
    table(['Function','E','F'],[['\x60'+name+'\x60',f"{value:,}",f"{calls['F'][name]:,}"] for name,value in calls['E'].items()])
    print('The worker profile uses three separate restores. These medians include profiling overhead. Selected phases and nested costs overlap.\n')
    data=read('profiles')['736']
    keys=sorted(k for k in data['E'] if k.startswith('phase/'))
    keys.extend(['enumeration_ms','abi_total_ms','copy_ms'])
    table(['Worker measurement in ms','E','F'],[[key.removeprefix('phase/'),*[metric(data[a].get(key,0)) for a in ARMS]] for key in keys])
    mem=read('memory')
    print('One 100-command memory run per build with three reloads and a scenario switch and return. Values in MiB.\n')
    table(['Build','Peak command RSS','Pyodide high water','End capacity','Checks'],
          [[a,*[metric(mem[a][k]/2**20) for k in ('peak_rss_bytes','high_water_capacity','last_capacity')],
           'Pass' if mem[a]['passed'] else 'Failed'] for a in ARMS])


if __name__=='__main__':
    measurements(analyze())
    work()
