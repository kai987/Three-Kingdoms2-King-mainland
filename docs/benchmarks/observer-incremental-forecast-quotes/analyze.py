"""Recalculate the Stage 2.1 evidence and verify the acceptance anchors."""
from collections import Counter
from importlib.util import module_from_spec,spec_from_file_location
import json
from pathlib import Path
from statistics import median
import sys

HERE=Path(__file__).resolve().parent
RAW=HERE/'raw'
def get(name):return json.loads((RAW/(name+'.json')).read_bytes())
def write(name,data):
    destination=(Path(sys.argv[1]) if len(sys.argv)>1 else HERE)
    destination.mkdir(parents=True,exist_ok=True)
    (destination/(name+'.json')).write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')
def totals(rows,key):
    out=Counter()
    for r in rows:out.update(r[key])
    return out
def med(rows):
    return {k:median(row.get(k,0) for row in rows) for k in sorted(set().union(*rows))}
def samples(name):return get(name)['samples']
def same(a,b):
    if a!=b:raise ValueError('Mismatch in replay receipts')
def by_generation(name):return [s['generations'] for s in samples(name)]
env=json.loads((HERE/'environment.json').read_bytes())
official=get('baseline-offers')['receipts']
row=official['receipts']['rows'][0]
expected_sha='8e34b6a671fbb52490955bbbfd29324d374b27a3d89d903307ec4c01b95d5846'
expected_view='12b8556eca4c0c11d72a3fa8dfb7d31f5545fe18248dfdede4957a11439fe6ed'
same([row['save'],row['view'],row['rng'],row['order_entries'],len(official['pages']),row['considered'],row['reused']],
     [expected_sha,expected_view,{'state':344408182,'draws':59116},107,70,1910,1470])
old=json.loads((HERE.parent/'observer-native-faction-recovery/candidate-receipts.json').read_bytes())
same(old['receipts'],official)
same(get('python-offers')['receipts'],official)
events=samples('baseline-boundaries')[0]['boundaries']
same(events,samples('python-boundaries')[0]['boundaries'])
phase=samples('baseline-phases')[0]
anchors=dict(phases=len(phase['phases']),guards=sum(x['calls'] for x in phase['guards']),boundaries=len(events),
             orders=sum(len(x['orders']) for x in phase['phases']),receipt=row,pages=len(official['pages']))
same([anchors[k] for k in ('phases','guards','boundaries','orders')],[12,60,221,22])
a=samples('baseline-view')
for name in ('python-view','native-C','native-D'):
    for x,y in zip(a,samples(name),strict=True):same([x[k] for k in ('save','turn','rng','byte_count','view')],[y[k] for k in ('save','turn','rng','byte_count','view')])
spec=spec_from_file_location('rubric',HERE.parent/'observer-prepared-cargo-evaluation/recompute.py')
rubric=module_from_spec(spec);spec.loader.exec_module(rubric)
screen=rubric.evaluate(RAW,'screen');same(screen,get('screen'))
for name in ('forecast-control','lanes','provider-cost','assembly','python-shadow','cost-A','cost-B','gross-A','quote-witnesses','cross-phase',
             'interface-json','interface-binary-1','interface-binary-2','interface-json-2','interface-full-json','interface-full-binary'):
    for s in samples(name):same([s['save'],s['rng']],[expected_sha,row['rng']])
for x in samples('baseline-turns'):same(x['checksum'],expected_sha)
write('baseline',dict(environment='environment.json',initial_ms=[x['ms'] for x in samples('baseline-turns')],anchors=anchors,
    public_views_by_restore_position=[x['view'] for x in a],input_sha256=env['input_sha256'],matched_control=screen['control'],
    previous_full_ci='https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/48729574914'))

F=by_generation('forecast-control');S=by_generation('python-shadow');detail=by_generation('assembly')
generations=[];path_counts=Counter();schedule_counts=Counter()
for i,f in enumerate(F[0]):
    paths=Counter(f['paths'].values());sched=Counter(f['schedules'].values())
    path_counts.update(paths);schedule_counts.update(sched)
    direct=[k for k,v in f['changes'].items() if v[0]];indirect=[k for k,v in f['changes'].items() if v[1]]
    result=dict(owner=f['owner'],phase=f['phase'],generation=f['generation'],requested=f['requested'],previous=f['previous'],
          direct=direct,indirect=indirect,indirect_only=sorted(set(indirect)-set(direct)),changes=f['changes'],
          no_tracked_change=f['previous']-len(f['changes']),actually_equal_forecasts=detail[0][i]['unchanged_forecasts'],
          actually_equal_budgets=detail[0][i]['unchanged_budgets'],validated_reuse=dict(paths),schedule=dict(sched),
          shallow_forecast_containers_bytes=f['forecast_containers_bytes'],timing_ms=med([s[i]['ms'] for s in F]),
          assembly_ms=med([s[i]['ms'] for s in detail]),cold_full_scalar_ms=median(s[i]['full_scalar_ms'] for s in S))
    for group in (F,S,detail):
        for s in group:same(tuple(s[i][k] for k in ('owner','phase','generation')),tuple(f[k] for k in ('owner','phase','generation')))
    generations.append(result)
write('forecast-refresh-profile',dict(generations=generations,paths=path_counts,schedules=schedule_counts,
    aggregate_ms=med([totals(s,'ms') for s in F]),aggregate_assembly_ms=med([totals(s,'ms') for s in detail]),
    cold_full_scalar_ms=[sum(r['full_scalar_ms'] for r in s) for s in S],source='raw/forecast-control.json; raw/assembly.json; raw/python-shadow.json',
    interpretation='Direct and indirect lists overlap. Signatures cover exact numeric input, not every change to a wallet. Full scalar includes eliminating pre-existing memoization. Shallow sizes count result shells and containers including shared ones, not RSS.'))

lanes=by_generation('lanes')
flat=[r for g in lanes[0] for r in g['fresh']]
cross=samples('cross-phase')[0]['offers'];witness=samples('quote-witnesses')[0]
same(len(flat),440);same(len(cross),len(witness['offers']));same(len(cross),len(flat))
prices=by_generation('provider-cost')
channel_ms=[]
for gs in prices:
    costs=totals(gs,'ms');c=Counter()
    for k,v in costs.items():c[k.split('.')[0] if '.' in k else k]+=v
    channel_ms.append(c)
channels={}
for key in ('ordinary','granary','regional','local'):
    fresh=[o for o in flat if o['channel']==key]
    repeats=[o for o in cross if o['channel']==key and o['prior_phase'] is not None]
    channels[key]=dict(fresh=len(fresh),reused=sum(g['reused'].get(key,0) for g in lanes[0]),
      reasons=dict(Counter(w for o in fresh for w in o['why'])),prior_same_key=len(repeats),
      equal_across_phases=sum(o['exact'] and o['phase']!=o['prior_phase'] for o in repeats),
      named_provider_ms_per_replay=[x[key] for x in channel_ms])
    same(len(fresh),row['fresh_city'][key])
same(sum(c['reused'] for c in channels.values()),1470)
for i,(x,y,z) in enumerate(zip(flat,cross,witness['offers'],strict=True)):
    same([x[k] for k in ('source','target','channel')],[y[k] for k in ('source','target','channel')])
    same([y['owner'],y['phase'],x['why']],[z['owner'],z['phase'],z['why']])
bound=samples('route-witness')[0]
same(bound['save'],expected_sha);same(bound['rng'],row['rng'])
for x,y in zip(witness['offers'],bound['offers'],strict=True):
    same((x['key'],x['owner'],x['phase']),(y['key'],y['owner'],y['phase']))
physical=[b for b in bound['offers'] if b['channel']!='local']
same(len(physical),430)
assert all(b['actual']['all_traversed_cities_permitted'] for b in physical)
write('quote-channel-profile',dict(channels=channels,
    final_route_witness='raw/route-witness.json',bound_physical_pairs=len(physical),bound_trip_hits=sum(b['trip_cache_hit'] for b in physical),
    corrected_capacity_witness='raw/quote-witnesses.json uses active_count, dispatch_count and dispatch_blocker; preliminary v1 used the wrong lookup key for concurrency and its capacity field must be ignored.',exclusive_ms=med([totals(s,'ms') for s in prices]),
    exclusive_calls=totals(prices[0],'calls'),route_eligibility_calls_by_parent=totals(prices[0],'safe_by_parent'),
    existing_trip_hits=sum(g['trip_hits'] for g in lanes[0]),existing_trip_misses=sum(g['trip_misses'] for g in lanes[0]),
    hit_lanes=witness['hit_lanes'],miss_lanes=witness['miss_lanes'],fresh_witnesses='raw/quote-witnesses.json',
    before_after_quote_digests='raw/cross-phase.json',replay_costs=channel_ms,
    route_basis=Counter(o['trip_evidence'] for o in witness['offers']),
    interpretation='Exclusive labels include unsuccessful and batched provider work; shared travel, capacity and cached-lane iteration remain separate. Retrospective equality does not establish safe reuse.'))

A=by_generation('cost-A');B=by_generation('cost-B');gross=by_generation('gross-A')
decomp=[]
for old,new,marked in zip(A,B,gross,strict=True):
    a_ms=totals(old,'ms');b_ms=totals(new,'ms')
    gross_skipped=totals(marked,'ms')['would_reuse']
    extra=b_ms['shortage_cache_and_assembly']+b_ms['rebase']
    numeric_delta=(a_ms['numeric_batch']-b_ms['numeric_batch'])
    decomp.append(dict(gross_skipped_scalar_demand_ms=gross_skipped,numeric_path_delta_before_rebase_ms=numeric_delta,
         added_rebase_and_cache_ms=extra,modeled_net_ms=gross_skipped+numeric_delta-extra,
         observed_slice_delta_ms=sum(a_ms.values())-sum(b_ms.values()),A_exclusive=a_ms,B_exclusive=b_ms))
target=screen['control']['pooled']['median']*.95
same(totals(B[0],'counts')['shortage_hit'],1304)
memory=samples('cache-footprint')[0]
same(memory['save'],expected_sha)
write('python-incremental-probe',dict(cache_peak_entries=max(x['entries'] for x in memory['memory']),
   cache_peak_shallow_bytes=max(x['table_and_pair_bytes']+x['shallow_demand_bytes'] for x in memory['memory']),prototype=env['experimental_commit'],per_restore=decomp,counts=totals(B[0],'counts'),
   shadow_complete_plans=len(generations)*len(S),shadow_city_comparisons=sum(r['requested'] for r in generations)*len(S),
   screen=screen,stage2_target_ms=target,shortfall_to_target_ms=screen['candidate']['pooled']['median']-target,
   note='Component deltas match the same restore position across separate diagnostic runs. The net complete-turn estimate is the counterbalanced public-command comparison. No shadow work was timed in that comparison.'))

formats={}
for name,suffixes in [('json',['json','json-2']),('binary',['binary-1','binary-2'])]:
    runs=[get('interface-'+suffix) for suffix in suffixes]
    wire=[];stages=[];full=[]
    for run in runs:
        for s in run['samples']:
            wire.append(totals([{'v':r} for r in s['wire']],'v'))
            frames=[r for p in s['phases'] for r in p['frames']]
            totals_={k:sum(r.get(k,0) for r in frames) for k in ('projection_ms','delta_ms','encode_ms','roundtrip_ms','reconstruction_ms','shadow_ms','verified_cities')}
            totals_['id_map_ms']=sum(p['id_map_ms'] for p in s['phases'])
            totals_['frames']=len(frames)
            stages.append(totals_)
    for s in samples('interface-full-'+name):
        frames=[r for p in s['phases'] for r in p['frames'] if r['kind']!='close']
        cleanup=sum(p['cleanup_ms'] for p in s['phases'])
        maps=sum(p['id_map_ms'] for p in s['phases'])
        overall=maps+cleanup+sum(f['required_ms'] for f in frames)
        py=sum(f['python_same_outputs_ms'] for f in frames)
        full.append(dict(id_mapping_ms=maps,cleanup_ms=cleanup,
            python_reference_ms=py,required_interface_ms=overall,net_ms=py-overall,
            checked_city_rows=sum(f['verified_cities'] for f in frames),apply_ms=sum(f['apply_ms'] for f in frames)))
    formats[name]=dict(payload=med([{k:v for k,v in x.items() if k!='memory'} for x in wire]),
      phase_components=med(stages),complete_cost_pairs=full,init_ms=[r['init_ms'] for r in runs],
      linear_capacity=max(f['memory'] for run in runs for s in run['samples'] for f in s['wire']),
      wasm_bytes=runs[0]['wasm_bytes'],wasm_sha256=runs[0]['wasm_sha256'])
write('compact-interface-probe',dict(formats=formats,recovery=get('interface-recovery'),
    scope='Primitive custody, garrison, stock and reservation columns; outputs never authorize or propose a purchase/dispatch. Gross inbound is not a reliable dated forecast.',
    timing='Full costs include ID mapping, input scan, row diff, encode, call, decode, applying outputs and teardown. Per-format totals are computed within each replay. Shadow is excluded. Raw core, parse and nested stage clocks must not be added together.'))
fa=get('fault-A')['cases'];fb=get('fault-B')['cases'];same(fa,fb)
for key in ('A','B'):
    lc=get('lifecycle-'+key);same(lc['recovered'],lc['first']);same(lc['first']['save'],expected_sha);same(lc['workers'],2);same(lc['switched']['scenario'],'mainland184-02')
write('fault-cases',dict(compared_cases=fa,additional_rebase_grid=get('rebase-check'),compact_generation=get('interface-recovery'),
    lifecycle={s:get('lifecycle-'+s) for s in ('A','B')},supplement='local-checks.json for weather, roster, capacity, bounded history, ownership and access fixtures',
    note='Faults are induced and compared between separate restored games. Opening a different scenario generates a new campaign id per browser; comparison after recovering the original save is exact.'))
write('correctness-receipts',dict(verified=anchors,complete_plan_and_ordered_cities_equal=True,immutable_shortage_equal=True,
   chronological_matching_boundaries=Counter(x[0] for x in events),public_views=[x['view'] for x in a],
   full_view_convention='Session/game digest and JS canonical hydrated view use different representations; compare each digest to its own reference at the same revision.',
   python_and_native_rust='Compared all three restore positions through encoded bytes plus shipped JS hydration (native-C/D).',
   failed_cases=[c['case'] for c in fa],long_campaign='not executed in this feasibility study'))
write('architecture-comparison',dict(A=dict(accepted=True,screen=screen['control']['pooled']),
    B=dict(accepted=False,screen=screen['candidate']['pooled'],component_model=decomp,paired_session_savings_ms=screen['paired_savings_ms']),
    C={k:v['complete_cost_pairs'] for k,v in formats.items()},
    C_scope='Same nine derived numeric columns. Compared directly with Python at each actual phase entry and post-payment state. No full-turn C planner exists.',
    target_percent=5,needed_net_ms=screen['control']['pooled']['median']*.05,observed_B_net_ms=screen['median_saved_ms']))
write('decision',dict(stage_2_2='NO-GO for forecast rebasing, complete-quote reuse or resident native provider integration',
    net_browser_ms=screen['median_saved_ms'],relative_percent=screen['median_saved_percent'],paired_wins=screen['favorable_pairs'],
    matched_target_ms=target,remaining_to_1400_ms=screen['control']['pooled']['median']-1400,
    remaining_to_1200_ms=screen['control']['pooled']['median']-1200,remaining_to_1000_ms=screen['control']['pooled']['median']-1000,
    directions=['Retain the accepted Python engine.','Archive the Python forecast prototype.','Investigate the source-target rejection traversal only as a separate measured hypothesis.',
                'Stop the primitive resident interface and native multichannel migration at feasibility.','Keep the rejected Stage 1 planner closed.']))
