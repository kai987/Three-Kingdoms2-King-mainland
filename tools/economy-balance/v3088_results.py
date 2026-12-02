"""Recalculate sea, cargo, personnel and missed-opportunity gates from primary records."""
import argparse
from collections import Counter
from pathlib import Path

from common import to_csv, to_json
from remake import logistics, transport_capacity
from remake.campaign import verified_save_content
from v3081_observe import engine
from remake.logistics import valid_grain_receipt
from v3085_results import lines
from v3086_results import read
from v3087_results import METRICS, accounts
from v3088_inputs import PROTOCOL


def reconcile_incident(raw, out):
    root=raw/'incident'
    stages=read(root/'stages.json')
    launch, unload, returning=stages
    assert [r['phase'] for r in stages]==['dispatch','unload','return_quote']
    quote=launch['quote']
    assert quote['live_round_trip']==quote['total_with_safety']==launch['at']['bag']
    assert launch['before']['grain']-launch['after']['donglai']['grain']==launch['at']['bag']+launch['at']['cargo']['grain']
    assert launch['before']['books']-launch['books_after']==1 and returning['accepted']
    assert unload['city_after']-unload['city_before']==unload['after']['delivered']['grain']==PROTOCOL['original_delivered']
    trace=read(root/'days.json.gz')
    assert [r['tick'] for r in trace]==list(range(1251,1801))
    waiting=[r for r in trace if r['before']['status']=='waiting']
    assert len(waiting)==450 and all(r['before']['work']==r['after']['work'] for r in waiting)
    legs=[]
    for label,group in [('outward',[r for r in trace if r['index']==1]),
                        ('return',[r for r in trace if r['index']==2 and r['before']['status']=='returning']),
                        ('stranded',waiting)]:
        moving=[r for r in group if r['before']['work']!=r['after']['work']]
        legs.append(dict(phase=label,first_tick=group[0]['tick'],last_tick=group[-1]['tick'],
            calendar_days=len(group),moving_days=len(moving),grain_paid=sum(r['paid'] for r in group),
            hunger_losses=sum(r['lost'] for r in group)))
    end=read(root/'end.json')
    receipt=end['receipt']
    assert valid_grain_receipt(receipt) and receipt['cargo_delivered']==536
    assert sum(r['grain_paid'] for r in legs)==receipt['escort_base_grain']+receipt['escort_extra_grain']
    assert end['position']['officers']==[11] and end['position']['status']=='waiting'
    assert end['position']['here']=='donglai' and not end['position']['bag']
    game=engine('227-02')
    game.load_save(read(raw/'input/turn-180.json.gz'),0)
    state=game.state
    active=[r for r in state.extension['logistics']['convoys'] if r['id']==260]
    assert len(active)==1 and active[0]['officers']==[11] and 11 in logistics.marching_ids(state)
    slots=transport_capacity.activity(state)[transport_capacity.origin_key(state,'donglai','wei')]
    assert slots==1
    to_csv(out/'leg-costs.csv',legs)
    data=read(root/'prices.json.gz')
    captured,=[e for e in read(root/'events.json') if 'donglai' in e['data']['city_ids']]
    assert captured['at']['here'] is None and captured['at']['home_owner']=='wu'
    arrivals=[r for r in data if r['phase']=='physical_arrival']
    to_json(out/'route-and-cargo.json',dict(dispatch=launch,receipt=receipt,unloading=unload,
            return_quote=returning,territory_events=read(root/'events.json'),
            real_nodes=[dict(at=r['at'],warehouses=r['warehouses']) for r in arrivals]))
    stranded=[r for r in data if r['at']['here']=='donglai' and r['at']['clock']>=captured['at']['clock']]
    direct=[]
    for r in stranded:
        assert not r['local_reception'] and r['local_drawable']==0
        choice=min(r['options'],key=lambda q:q['total'],default=None)
        travel=min((q['travel_only'] for q in r['options']),default=None)
        direct.append(dict(tick=r['at']['clock'],turn=r['at']['turn'],phase=r['phase'],source_owner=r['local_owner'],
            receiver=choice['receiver'] if choice else None,path=' > '.join(choice['path']) if choice else None,
            days=choice['forecast_days'] if choice else None,
            carried=r['funds'],all_in=choice['total'] if choice else None,shortfall=choice['shortfall'] if choice else None,
            bare_shortfall=travel-r['funds'] if travel is not None else None,quotes=len(r['options']),staged=r['staged_target']))
    assert sum(r['phase']=='before_wait_day' for r in direct)==450
    quoted=[r for r in direct if r['quotes']]
    assert all(r['shortfall']>0 and r['bare_shortfall']>0 for r in quoted) and not any(r['staged'] for r in direct)
    to_csv(out/'return-options.csv',direct)
    windows=read(root/'windows.json.gz')
    assert all(not w['viable'] and not w['ordinary_request'] and not w['local_receiving'] for w in windows)
    assert not any(w['road_review']['corridors_capped'] for w in windows)
    meets=[]; by_reason=Counter()
    for window in windows:
        for e in window['road_review']['corridor_entries']:
            by_reason[e['result']]+=1
        for corridor in window['receiver_half_road']:
            meets.append(dict(tick=window['clock'],phase=window['phase'],home=corridor['home'],
                days=corridor['days'],carried=corridor['carried'],half_meal=corridor['minimum_grain'],
                gap=corridor['minimum_grain']-corridor['carried'],
                donor_warehouse=corridor['donor_warehouse'],road=corridor['road'],
                donor_gates=[(d['result'],d.get('policy'),d.get('source_gate'),d.get('eligible'))
                            for d in window['road_review']['donors'] if d['road']==corridor['road']]))
    assert meets and all(r['gap']>0 for r in meets)
    to_csv(out/'rescue-opportunities.csv',meets)
    to_json(out/'decision.json',dict(candidate=False,base=PROTOCOL['base'],matched_original_turns=len(read(raw/'input/matched.json')),
        waiting_days=len(waiting),direct_observations=len(direct),rescue_observations=len(windows),
        phase_counts=dict(Counter(w['phase'] for w in windows)),corridor_checks=dict(by_reason),
        arrival=next(r for r in direct if r['phase']=='physical_arrival'),
        no_route_observations=len(direct)-len(quoted),minimum_funded_gap=min(quoted,key=lambda r:r['shortfall']),
        minimum_travel_only_gap=min(r['bare_shortfall'] for r in quoted),
        minimum_receiver_half_gap=min(meets,key=lambda r:r['gap']),open_original_slots=slots,executable_rescue_quotes=sum(len(w['viable']) for w in windows),escort=end['position']['officers']))


def counts(directory, records):
    all_groups=accounts(directory,records)
    sea=set()
    values={}
    for r in records:
        for event in r['moves']:
            if event['event']=='departure' and any(leg['mode']=='sea' for leg in event['legs']):
                sea.add(event['id'])
        for ident,v in r['by_convoy'].items():
            values.setdefault(int(ident),Counter()).update(v)
    final=verified_save_content(read(directory/'end.json.gz'))['state']
    rows=final['extension']['logistics']['convoys']
    ids={row['id'] for row in rows}
    totals=Counter()
    for ident in sea:
        totals.update(values[ident])
    all_groups['sea_on_outbound']=totals,len(sea),len(sea&ids)
    for name,which in [('all',{int(i) for i in values}),('sea_on_outbound',sea)]:
        all_groups[name][0]['waiting_at_cutoff']=sum(r['status']=='waiting' and r['id'] in which for r in rows)
    return all_groups


def paired(raw,out):
    observations=[]
    for case in PROTOCOL['holdouts']:
        name=f"{case['scenario']}-{case['seed']}"
        before,after=(raw/'paired'/lane/name for lane in ['control','release'])
        left,right=(list(lines(d/'turns.jsonl.gz')) for d in (before,after))
        assert len(left)==case['turns'] and left==right
        for f in ('opening.json.gz','end.json.gz'):
            assert read(before/f)==read(after/f)
        clean=read(raw/'unobserved'/name/'result.json')
        assert clean['case']==case and clean['matched_steps']==len(right)
        aa,bb=counts(before,left),counts(after,right)
        for name_group,(total,count,active) in bb.items():
            base,n0,open0=aa[name_group]
            for metric in (*METRICS,'open_at_cutoff',*(['waiting_at_cutoff'] if name_group!='destination_captured_during_return' else [])):
                control=base[metric] if metric!='open_at_cutoff' else open0
                current=total[metric] if metric!='open_at_cutoff' else active
                observations.append(dict(scenario=case['scenario'],seed=case['seed'],turns=len(left),
                    cohort=name_group,convoys_before=n0,convoys_after=count,metric=metric,control=control,
                    release=current,difference=current-control))
    to_csv(out/'independent.csv',observations)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('raw',type=Path);p.add_argument('out',type=Path)
    p.add_argument('--incident-only',action='store_true')
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    reconcile_incident(args.raw,args.out)
    if not args.incident_only:paired(args.raw,args.out)
