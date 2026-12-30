"""Select protected meals from real warehouse postings and replay exact decisions."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack
import csv
import json
from pathlib import Path
from unittest.mock import patch

from v3081_analysis import events_at, read, table
from v3081_observe import engine
from v3082_orders import events, world
from v308_pairs import write
from remake.campaign import digest
from remake import grain_timing, logistics_strategy, transport_capacity, transport_coordination as scheduler
from remake import transport_infrastructure as wharf


def controls(archive):
    groups=defaultdict(list)
    with (archive/'summary/data/overlapping-orders.csv').open() as f:
        for r in csv.DictReader(f):
            if r['version']=='308' and r['status']=='additional_grain_used':
                groups[r['stage'],r['scenario'],r['seed']].append(r)
    selected={}
    for (stage,scenario,seed),rs in sorted(groups.items()):
        folder=archive/'raw'/stage/f'{scenario}-{seed}'/'308'
        active={}
        starts={int(r['receipt_seq']):r for r in rs}
        with events_at(folder) as source:
            for line in source:
                if b'"stream":"city"' not in line:
                    continue
                e=json.loads(line)
                if e['seq'] in starts:
                    r=starts[e['seq']]
                    assert e['delta']==int(r['received'])
                    active[r['order']]=r
                for ident,r in list(active.items()):
                    if e['city']!=r['city']:
                        continue
                    if e['resource']=='ownership' or e.get('event_tick',0)>int(r['last_installment']):
                        del active[ident]
                    elif e['resource']=='grain' and e['balance_after']<int(r['received']):
                        if e['category']=='city_consumption' and e['owner']==r['owner']:
                            key=(scenario,'local' if r['channel']=='local' else 'transport')
                            proof=dict(tick=e['event_tick'],receipt_seq=r['receipt_seq'],meal_seq=e['seq'],
                                       meal_debit=-e['delta'],missing_without_receipt=int(r['received'])-e['balance_after'])
                            if key not in selected or (seed,ident)<(selected[key][0]['seed'],selected[key][0]['order']):
                                selected[key]=(r,proof)
                        del active[ident]
    return list(selected.values())


def fork(saved,scenario,spec,ident,expected,end, enabled, *, force_wait=False):
    game=engine(scenario)
    game.load_save(saved,0)
    original_select=scheduler.select
    recovery=scheduler._try_recovery
    actual_defer=grain_timing.defer
    active=False
    decision=None
    actions=[]
    totals=Counter()
    meals=[]
    relevant=set()
    def observe(event,r):
        if event=='grain_deferred':
            actions.append(dict(event=event,**r))
        if event=='dispatch' and r['owner']==spec['owner'] and r['target']==spec['target']:
            actions.append(dict(event=event,**r))
            if r['convoy'] is not None:
                relevant.add(r['convoy'])
        if event=='terminal' and r['id'] in relevant:
            actions.append(dict(event=event,**r))
        if event=='departure':
            totals.update(dispatches=1,transport_books=r['command_books'])
        if event=='dispatch' or event=='dispatch_failed':
            totals.update(scheduler_books=r['books_used'])
        if event=='city_meal_settled':
            totals.update(due=r['required_grain'],paid=r['paid_grain'],missing=r['missing_grain'])
            if r['owner']==spec['owner'] and r['city']==spec['target']:
                meals.append([r['settlement_tick'],r['required_grain'],r['paid_grain'],r['missing_grain']])
        if event=='unit_meal_settled':
            unit=r['unit_kind']
            totals[unit+'_hunger_losses']+=r['losses']
            totals[unit+'_rations']+=r['paid_grain']
    def wrapped(live,state,choices,books,reserve,operation,work,refused,plan):
        def choose(*args,**kwargs):
            nonlocal active,decision
            row=original_select(*args,**kwargs)
            if row is None or active or state.turn!=spec['turn']:
                return row
            matched=(row.demand.episode,row.channel,row.source,row.target,row.load,tuple(row.escorts),row.arrival)
            if matched!=(spec['demand_id'],spec['channel'],spec['source'],spec['target'],spec['load'],
                         tuple(spec['escorts']),spec['arrival']):
                return row
            if ident.startswith('c') and state.extension['logistics']['next_id']!=int(ident[1:]):
                return row
            active=True
            option=grain_timing.fallback(state,row,choices,plan,operation.now,books,reserve)
            decision=dict(world=digest(live.to_dict(state)),turn=state.turn,first_bill=row.demand.deadline,
                          conservative_arrival=row.conservative_arrival,books=books,fallback=option is not None)
            if enabled:
                grain_timing.configure(state,3083)
            return row
        with patch.object(scheduler,'select',choose):
            return recovery(live,state,choices,books,reserve,operation,work,refused,plan)
    def focal(state,row,*args):
        if row.demand.episode!=spec['demand_id']:
            return False
        if force_wait:
            if state.turn!=spec['turn']:
                return False
            state.extension[grain_timing.POOL][row.target]=[row.demand.owner,row.demand.created,state.turn]
            return True
        return actual_defer(state,row,*args)
    with ExitStack() as stack:
        stack.enter_context(patch.object(scheduler,'_try_recovery',wrapped))
        stack.enter_context(patch.object(grain_timing,'defer',focal))
        for module in (scheduler,logistics_strategy,transport_capacity):
            stack.enter_context(module.observing(observe))
        while game.state.turn<end and game.state.phase!='finished':
            game.command('observe_turn',{},game.revision)
            if not enabled and game.state.turn in expected:
                assert world(game)==expected[game.state.turn]
    assert decision is not None,(scenario,ident,spec)
    return dict(decision=decision,totals=dict(totals),target_meals=meals,actions=actions,
                open_convoys=sorted(j['id'] for j in game.state.extension['logistics']['convoys'] if j['id'] in relevant),
                end_turn=game.state.turn)


def replay(job):
    folder, records, out, scenario = job
    archive_orders,_,terminal,expected=events(folder,[r['order'] for r,_,_ in records])
    game=engine(scenario)
    game.load_save(read(folder.parent/'opening.json.gz'),0)
    wharf.initialize(game,game.state,308)
    out.mkdir(parents=True,exist_ok=True)
    for r,proof,checkpoint in sorted(records,key=lambda i:int(i[0]['turn'])):
        turn,ident=int(r['turn']),r['order']
        if checkpoint:
            saved=read(checkpoint)
        else:
            while game.state.turn<turn:
                game.command('observe_turn',{},game.revision)
                assert world(game)==expected[game.state.turn]
            saved=game.export_save(compact=True)
        name='protected' if proof else 'duplicate'
        write(out/f'turn-{turn}.json.gz',saved)
        end=max(int(r['last_installment'])//10+1,terminal.get(ident,{}).get('reusable_turn') or turn+1)
        # Keep a post-meal window for re-quoted alternatives to return. Anything
        # still in transit at the cutoff is recorded explicitly in each arm.
        end=max(end,turn+15)
        arms=[fork(saved,scenario,archive_orders[ident],ident,expected,end,flag) for flag in (False,True)]
        assert arms[0]['decision']==arms[1]['decision']
        write(out/f'{name}-{ident}.json',dict(certificate=r,protected_meal=proof,opening=saved['checksum'],
              control=arms[0],candidate=arms[1]))
    return str(out.name)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('prior81',type=Path)
    p.add_argument('prior82',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    jobs=[]
    for archive,kind in [(a.prior81,'orders'),(a.prior82,'independent-orders')]:
        groups=defaultdict(list)
        for f in sorted((a.prior82/'raw'/kind).glob('*/*.json')):
            r=read(f)['certificate']
            groups[r['stage'],r['scenario'],r['seed']].append((r,None,f.parent/f"turn-{r['turn']}.json.gz"))
        for r,proof in controls(archive):
            groups[r['stage'],r['scenario'],r['seed']].append((r,proof,None))
        for (stage,sc,seed),rs in groups.items():
            case=f'{sc}-{seed}'
            jobs.append((archive/'raw'/stage/case/'308',rs,a.out/case,sc))
    with ProcessPoolExecutor(max_workers=6) as pool:
        for case in pool.map(replay,jobs):
            print(case,flush=True)


if __name__=='__main__':
    main()
