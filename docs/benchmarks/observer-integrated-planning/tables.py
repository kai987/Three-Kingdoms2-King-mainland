"""Generate the comparison tables from raw observations with no timing resampling."""
from statistics import median
import json
from experiment import ARMS, RAW, read, check, memory, TURNS
from blocks import analyze, host_summary, verify_sample
from attribution import verify


def table(labels,rows):
    print('| '+' | '.join(labels)+' |')
    print('|---|'+'---:|'*(len(labels)-1))
    for row in rows:
        assert len(row)==len(labels)
        print('| '+' | '.join(map(str,row))+' |')
    print()


def values(label,record):
    r=record['builds']
    return [label,*[f"{r[k]['median']:,.1f}" for k in ARMS]]


def summary(result,coverage):
    blocks=[]
    for i,part in enumerate(coverage['parts']):
        current=part['telemetry'] if i else result['screen']['blocks']
        for b in current:
            if b['accepted'] is not None:
                blocks.append(dict(b,pass_index=i))
    screen=dict(coverage,blocks=blocks)
    accepted={(b['pass_index'],b['kind'],b['turn'],b['block'],b['accepted']) for b in screen['blocks'] if b['accepted'] is not None}
    matched=[r for i,part in enumerate(coverage['parts']) for r in map(json.loads,(RAW/part['file']).read_text().splitlines())
             if (i,r['kind'],r['turn'],r['block'],r['attempt']) in accepted]
    assert len(matched)==4*len(accepted)
    print('## Full browser turns\n')
    print('The original screen accepted',coverage['parts'][0]['accepted_blocks'],'of 48 blocks. The diagnostic comparison has',len(accepted),'blocks and',
          coverage['selected_commands'],'quiet commands. All',sum(p['commands'] for p in coverage['parts']),'commands from',
          sum(p['sessions'] for p in coverage['parts']),'sessions were checked, including repeated blocks. These measurements are diagnostic.\n')
    print('Median latency in milliseconds from issuing the command until the interface update. Restores start from identical save bytes. The window rows pool individual commands over five consecutive turns.\n')
    items=[]
    for kind,records in screen['quiet'].items():
        for turn,row in records.items():
            items.append(values(kind+' '+str(turn),row)+[row['builds']['A']['n'],
                          f"{row['changes']['D']['percent']:+.2f}%"])
    table(['Checkpoint','A','B','C','D','n per arm','D vs A'],items)
    if not screen['complete']:
        print('The quiet screen is incomplete. These measurements cannot qualify a new runtime.\n')
        return
    q=screen['quiet']
    print('### July 736 restores\n')
    july=q['restore'][736]
    items=[]
    for key,v in july['builds'].items():
        from blocks import gates
        checks=gates(q,key,read('memory'))['checks'] if key!='A' else {}
        failures=', '.join(k for k,ok in checks.items() if not ok)
        items.append([key,*[f'{v[metric]:,.1f}' for metric in ('median','mean','p95','maximum')],
                      '-' if key=='A' else str(july['changes'][key]['wins'])+'/8',
                      'control' if key=='A' else failures or 'none'])
    table(['Build','Median','Mean','P95','Max','Wins','Diagnostic misses'],items)
    print('First attempts and interaction. Negative interaction means more time saved than the sum of the separate changes. Each interaction uses matched block medians in the order D − B − C + A. Values are milliseconds.\n')
    items=[]
    for t in TURNS:
        items.append(values(t,screen['first']['restore'][t])+[
            f"{q['restore'][t]['interaction']['median']:+.1f}"])
    table(['Turn','First A','First B','First C','First D','Quiet interaction'],items)
    print('### Consecutive July commands\n')
    window=q['window'][736]
    items=[values(k,v)+[v['changes']['D']['wins']] for k,v in window['positions'].items()]
    items.append(values('Session total',window['totals'])+[window['totals']['changes']['D']['wins']])
    table(['Turn','A','B','C','D','D wins out of 4'],items)
    print('### Host controls\n')
    print('Preflight and session telemetry for the matched diagnostic samples. The idle columns are system-wide percentages. Load is the peak one-minute load observed within each session.\n')
    items=[]
    for arm in ARMS:
        vv=[r for r in matched if r['arm']==arm]
        idle,loads=zip(*(host_summary(r['host']) for r in vv))
        pre=[host_summary(r['preflight'][-1])[0] for r in vv]
        items.append([arm,len(vv),*[f'{x:.2f}' for x in (min(pre),min(idle),median(idle),median(loads),max(loads))]])
    table(['Build','Sessions','Min preflight idle','Min session idle','Median idle','Median load','Max load'],items)


def costs(records,mem):
    print('## Where time went\n')
    print('Three independent instrumented workers per build started at 736. Each continued through 740. Values are medians within a build and turn. These probes add overhead. Nested function, GC and bridge times overlap. Do not add them to the phase times or substitute them for full browser latency.\n')
    labels=[('Transport scheduling (ms)','phase/transport scheduling'),('Economic planning (ms)','phase/economic planning'),
            ('Other strategic AI (ms)','phase/other strategic AI'),('Validation (ms)','phase/validation'),
            ('View construction (ms)','phase/view construction'),('Candidate enumeration (ms)','enumeration_ms'),
            ('Allocation selection (ms)','allocation_ms'),('Offer cache refresh (ms)','offer_refresh_ms'),
            ('Seasonal projection (ms)','seasonal_ms'),('Economic signature checks (ms)','basis_ms'),
            ('Forecast copies (ms)','copy_ms'),('GC overlap (ms)','gc_ms'),
            ('Python through WASM (ms)','abi_total_ms'),('Python JSON (ms)','abi_json_ms'),
            ('JS encode, buffer copy and decode (ms)','js_copy_ms'),('WASM call (ms)','kernel_ms'),
            ('Bridge calls','abi_calls'),('Request bytes','input_bytes'),('Reply bytes','output_bytes'),
            ('Full dependency checks','full_basis_checks'),('AI forecast rows','ai_rows'),
            ('Additional view rows','other/session._campaign_view'),('Supply batches','batch_reads'),
            ('Sum of lane counts before refresh','lanes_before_refresh'),('Lanes invalidated at refresh','dropped_at_refresh'),
            ('Route misses','quote_routes'),('Route hits','route_hits'),('Meal misses','quote_meals'),('Meal hits','meal_hits'),
            ('Same full key missed in both','strict_profile_overlap')]
    table(['July 736',*ARMS],[[name,*[format(records[736][arm].get(k,0),',.1f' if '(ms)' in name else ',d')
             for arm in ARMS]] for name,k in labels])
    print('July sequence, A → D. Projection counts include all callers, including meal profiles. The offer count includes the full ordered page stream.\n')
    supply=read('parity')['supply']
    items=[]
    for t,data in records.items():
        items.append([t,supply[str(t)]['A']['offers'],*[f"{data['A'][k]:.1f} → {data['D'][k]:.1f}"
                      for k in ('phase/transport scheduling','phase/economic planning','enumeration_ms','gc_ms')],
                      data['D']['quote_routes']+data['D']['quote_meals']])
    table(['Turn','Offers','Transport ms','Economy ms','Enumeration ms','GC ms','Projections'],items)
    print('## Memory over 100 turns\n')
    print('One serial browser run per arm in A, D, C, B order. Peak command RSS covers the browser process tree. Heap is Pyodide high-water capacity. Memory pass limits use ratios of 1.10 and 1.20 respectively. A single measurement does not establish a permanent change in memory use.\n')
    table(['Build','Command RSS MiB','vs A','Heap MiB','vs A','Passed'],
          [[a, f"{v['peak_rss_bytes']/2**20:.1f}",f"{v['rss_ratio']:.3f}",f"{v['high_water_capacity']/2**20:.1f}",
            f"{v['heap_ratio']:.3f}",v['passed']] for a,v in mem.items()])


if __name__=='__main__':
    result=analyze()
    check(result,'results')
    from coverage57 import audit
    coverage=audit()
    check(coverage,'coverage')
    summary(result,coverage)
    costs(verify(),memory())
