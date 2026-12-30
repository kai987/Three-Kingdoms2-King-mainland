"""Replay the same official saves and switch a single real AI deferral."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack
import gzip
import json
import os
from pathlib import Path
from unittest.mock import patch

from common import ROOT
from v308_pairs import write
from v3081_analysis import events_at, read
from v3081_observe import engine
from remake import command_books, grain_timing, logistics_strategy, march_supply
from remake import transport_coordination as scheduler, transport_infrastructure as wharf
from remake.campaign import digest
from remake.march_core import backend_status

CONFIG = json.loads((ROOT/'docs/march-meal-v3084/protocol.json').read_text())
MEAL = ('required_grain','paid_grain','missing_grain','losses','hunger_day')


def archived(folder):
    worlds, meals, decisions = {}, {}, []
    with events_at(folder) as f:
        for line in f:
            if not any(k in line for k in (b'"event":"grain_deferred"',b'"event":"unit_meal_settled"',b'"stream":"run"')):
                continue
            e = json.loads(line)
            r = e['data']
            if e['stream']=='run':
                worlds[r['turn']]=(r['world'],r['rng'])
            elif e['event']=='grain_deferred':
                decisions.append(r)
            elif r['unit_kind']=='march':
                k=(r['tick'],r['unit_id'])
                if k in meals:
                    raise ValueError('Non-unique march meal in archived turn')
                meals[k]=(r['owner'],*(r[n] for n in MEAL))
    return worlds,meals,decisions


def formation(unit):
    birth = (unit['history'] or [unit])[0]
    m = unit['mission']
    return [unit['owner'],m['departure_turn'],m['source'],m['target'],m['kind'],
            sorted(map(str,birth['departure_troops']))]


def normalize(game):
    domain=game.to_dict()
    ext=domain['extension']
    ext.pop(wharf.FIELD)
    ext.pop(grain_timing.FIELD,None)
    ext.pop(grain_timing.POOL,None)
    return digest(domain),domain['rng']


def simulate(task):
    archive, out, scenario, version, switch, mode = task
    case=f"{scenario}-{CONFIG['seed']}"
    folder=archive/'raw/holdout'/case
    owner=CONFIG['cases'][scenario]
    worlds,original_meals,decisions=archived(folder/str(version))
    index = None if switch is None else switch[0]
    decision = None if switch is None else switch[1]
    directory=out/case/(str(version) if switch is None else f'{mode}-{index:02}')
    directory.mkdir(parents=True,exist_ok=False)
    game=engine(scenario)
    if not decision:
        opening=read(folder/'opening.json.gz')
        game.load_save(opening,0)
        wharf.initialize(game,game.state,3043)
        if version:
            grain_timing.configure(game.state,version)
    else:
        opening=read(out/case/'3083'/f"turn-{decision['turn']}.json.gz")
        game.load_save(opening,0)
        assert normalize(game)==worlds[game.state.turn]
    x=game.state.extension
    assert x['ai_logistics_strategy_version']==212 and x[scheduler.FIELD]==30412 and x[wharf.FIELD]==3043
    assert x['transport_capacity']['features']['double_dispatch'] and not x.get('personnel_reservation_rules_version')
    start=game.state.turn
    checks, totals = [],Counter()
    expected_ticks = {d['turn'] for d in decisions}
    total_meals=0
    active=None
    gate=None
    vetoes=0
    recorded=[]
    matched=set()
    pending=None
    prerecords=[]
    commercial=Counter()
    original_advance=march_supply.advance_unit
    original_defer=grain_timing.defer
    original_spend=command_books.spend
    with gzip.open(directory/'trace.jsonl.gz','wt',encoding='utf-8',compresslevel=3) as sink, ExitStack() as stack:
        def emit(event, r):
            sink.write(json.dumps(dict(event=event,**r),separators=(',',':'),ensure_ascii=False)+'\n')

        def spend(state,city,kind,**kw):
            result=original_spend(state,city,kind,**kw)
            if command_books.cost(kind):
                commercial[kind]+=command_books.cost(kind)
                emit('order',dict(turn=state.turn,owner=city.owner,city=city.id,kind=kind))
            return result

        def advance(live,state,u,journey,*args,**kw):
            nonlocal active
            previous=active
            if kw.get('unit_kind','march')=='march':
                active=(live,state,u,journey)
            try:
                return original_advance(live,state,u,journey,*args,**kw)
            finally:
                active=previous

        def defer(state,row,choices,plan,now,books,reserve):
            nonlocal gate,vetoes,pending
            target=row.demand
            key=(state.turn,target.owner,target.target,target.created)
            if decision and key==(decision['turn'],decision['owner'],decision['target'],decision['opened']):
                if gate is not None:
                    if mode=='isolated-wait':
                        return original_defer(state,row,choices,plan,now,books,reserve)
                    vetoes+=1
                    return False
                if (row.channel==decision['channel'] and row.source==decision['source']
                        and grain_timing.fallback(state,row,choices,plan,now,books,reserve) is not None):
                    gate=digest(game.to_dict(state))
                    assert gate==decision['prestate']
                    vetoes+=int(mode!='isolated-wait')
                    emit('changed',dict(turn=state.turn,owner=target.owner,target=target.target,prestate=gate))
                    if mode=='isolated-wait':
                        return original_defer(state,row,choices,plan,now,books,reserve)
                    return False
            if gate is not None and mode.startswith('isolated-'):
                return False
            # Stable pre-decision hash only for real first deferrals in the reference.
            if switch is None and key in decision_keys and key not in seen_keys:
                pending=(key,digest(game.to_dict(state)))
            return original_defer(state,row,choices,plan,now,books,reserve)

        decision_keys={(d['turn'],d['owner'],d['target'],d['opened']) for d in decisions}
        seen_keys=set()
        def on_event(kind,r):
            nonlocal total_meals
            if kind=='grain_deferred':
                if switch is None:
                    key=(r['turn'],r['owner'],r['target'],r['opened'])
                    assert pending and pending[0]==key
                    seen_keys.add(key)
                    prerecords.append(dict(r,prestate=pending[1]))
                recorded.append(r)
                emit(kind,r)
            elif kind=='city_meal_settled':
                totals['city_missing']+=r['missing_grain']
                totals['city_due']+=r['required_grain']
            elif kind=='unit_meal_settled' and r['unit_kind']=='march':
                assert active is not None
                live,state,u,j=active
                assert u['id']==r['unit_id'] and r['paid_grain']+r['missing_grain']==r['required_grain']
                k=(r['tick'],r['unit_id'])
                if switch is None:
                    assert k not in matched and original_meals[k]==(r['owner'],*(r[n] for n in MEAL))
                    matched.add(k)
                total_meals+=1
                totals['march_missing']+=r['missing_grain']
                totals['march_losses']+=r['losses']
                if r['owner']==owner:
                    book=j['supply']
                    here=r['current_city']
                    emit('meal',dict(r,formation=formation(u),crew=sorted(map(str,u['officers'])),
                         strength_after=sum(state.officers[i].troops for i in u['officers']),
                         journey=len(u['history']),status=u['status'],reason=u.get('reason'),
                         origin_strength=u['departure_troops'],work=(book.get('winter') or {}).get('work'),
                         initial_bag=book['loaded'],received=book['received'],last_city=march_supply.last_city(j),
                         city_owner=state.cities[here].owner if here else None,
                         city_grain=state.cities[here].grain if here else None,
                         last_draw=book['refills'][-1] if book['refills'] else None))
            elif kind=='road_march_transition':
                emit('transition',r)
            elif kind=='road_battle_route_settled':
                emit('battle',{k:r[k] for k in ('battle_id','source','city','city_owner','tick','outcome','people','days')})
            elif kind in ('dispatch','dispatch_failed','staging_node','node_refill_decision','node_wait_decision'):
                emit(kind,r)
        stack.enter_context(logistics_strategy.observing(on_event))
        stack.enter_context(scheduler.observing(on_event))
        stack.enter_context(patch.object(command_books,'spend',spend))
        stack.enter_context(patch.object(march_supply,'advance_unit',advance))
        stack.enter_context(patch.object(grain_timing,'defer',defer))
        for turn in range(start,CONFIG['turns']+1):
            if switch is None and version and turn in expected_ticks:
                write(directory/f'turn-{turn}.json.gz',game.export_save(compact=True))
            game.command('observe_turn',{},game.revision)
            result=normalize(game)
            if switch is None:
                assert result==worlds[turn+1],(case,version,turn)
            checks.append(dict(turn=turn+1,world=result[0],rng=result[1]))
    if switch is None:
        assert recorded==decisions and len(matched)==len(original_meals)
        assert game.export_save(compact=True)==read(folder/str(version)/'terminal.json.gz')
    else:
        assert gate is not None and (vetoes or mode=='isolated-wait')
    write(directory/'run.json',dict(case=case,owner=owner,version=version,start=start,end=game.state.turn,
         opening=opening['checksum'],mode=mode,switch=index,prestate=gate,veto_calls=vetoes,turns=checks,
         all_march_meals=total_meals,totals=totals,orders=commercial,decisions=prerecords))
    return directory.name


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('stage',choices=['natural','single','isolated'])
    args=p.parse_args()
    if os.environ.get('PYTHONHASHSEED')!='0' or backend_status()['engine']!='rust':
        p.error('Set PYTHONHASHSEED=0 and MARCH_CORE_BACKEND=rust')
    jobs=[]
    for sc in CONFIG['cases']:
        if args.stage=='natural':
            jobs.extend((args.archive,args.out,sc,v,None,'natural') for v in (0,3083))
        else:
            ref=read(args.out/f"{sc}-{CONFIG['seed']}"/'3083/run.json')
            modes = ['single'] if args.stage=='single' else ['isolated-wait','isolated-now']
            for i,d in enumerate(ref['decisions']):
                if args.stage=='isolated' and (d['turn']-1)*10 >= CONFIG['first_owner_loss'][sc]:
                    continue
                jobs.extend((args.archive,args.out,sc,3083,(i,d),m) for m in modes)
    with ProcessPoolExecutor(max_workers=6) as pool:
        for label in pool.map(simulate,jobs):
            print(label,flush=True)


if __name__=='__main__':
    main()
