"""Replay original V3085 receipts and probe the existing rescue quotations read-only."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack
import gzip
import hashlib
import json
from pathlib import Path
from unittest.mock import patch

from common import TOOL_ROOT
from remake import command_books, convoy_relief, march_supply, route_safety, transport_coordination
from remake import transport_emergency as emergency
from remake.campaign import digest
from v3081_observe import engine
from v3085_campaign import encoded
from v3085_results import lines
from v308_pairs import write

PROTOCOL = json.loads((TOOL_ROOT/'docs/convoy-closure-v3086/protocol.json').read_text())


def source(root, stage, case, step):
    path=root/'raw'/stage/case/f'turn-{step:03}.json.gz'
    expected=next(line.split()[0] for line in (root/'SHA256SUMS').read_text().splitlines()
                  if line.endswith('  '+str(path.relative_to(root))))
    assert hashlib.sha256(path.read_bytes()).hexdigest()==expected
    return json.loads(gzip.decompress(path.read_bytes()))


def unit(state, ident):
    return next((r for r in state.extension['logistics']['convoys'] if r['id']==ident),None)


def opportunity(game,state,row,phase):
    owner=row['owner']
    here=march_supply.current_city(row['journeys'][-1])
    book=emergency.book(row)
    result=dict(phase=phase,turn=state.turn,clock=book['clock_tick'],owner=owner,here=here,
                city_owner=state.cities[here].owner if here else None,officers=row['officers'][:],
                bag=book['remaining'],cargo=dict(row['cargo']),status=row['status'],delivery=row['delivery_done'],
                books=command_books.remaining(state,owner), actual_road_eligible=route_safety._eligible_target('convoy',row))
    if here is None or row['status']!='waiting':
        return result
    demand=convoy_relief.request(game,state,row)
    result.update(ordinary_request=demand is not None, local_receiving=emergency.can_receive(game,state,row,state.cities[here]),
                  last_exit={k:row.get('emergency',{}).get(k) for k in ('status','target','route_budget','local_supply')})
    if phase in ('settled','road_ai'):
        review=emergency.Review(game,state)
        receiving=sorted(k for k,c in state.cities.items() if emergency.can_receive(game,state,row,c))
        exits=review.options(row,here,receiving)
        cash=emergency.available(row)+(emergency.stock(game,state,state.cities[here]) if state.cities[here].owner==owner else 0)
        staged=review.staged(row,here,exits,cash,review.access_signature(owner))[0] if exits else None
        result['direct_requote']=dict(receivers=len(receiving),quotes=len(exits),stock=cash,
            minimum=min((o.budget.total for o in exits),default=None),
            minimum_without_safety=min((o.budget.total-o.budget.safety for o in exits),default=None),
            funded=sum(o.budget.total<=cash for o in exits),staged=staged.target if staged else None)
    if demand:
        planner=convoy_relief.Planner(game,state,owner)
        result['ordinary_sources']={c.id:(q['relief']['net'] if q else reason)
            for c in state.cities.values() if c.owner==owner for q,reason in [planner.quote(c,row)]}
    # Also test the economic and physical gates beneath the ordinary-target filter.
    # No offer is committed. Each planner and its local counters are discarded.
    planner=route_safety.Planner(game,state)
    facts=dict(corridor_entries=[],donors=[],corridors_capped=False,short_circuit=None)
    offers=planner.offers('convoy',row,automatic=True,evidence=facts)
    receive=[]
    for road,pos in planner.corridors('convoy',row):
        half=road.end//2
        incoming=route_safety._scope(game,state,road.outward,pos,half,'winter' in book)
        if incoming:
            cost=route_safety._amount(state,route_safety._units(state,'convoy',row),incoming[1],book['credit_units'])
            receive.append(dict(home=road.home,road=road.road,days=incoming[0],minimum_grain=cost,
                                carried=route_safety._remaining('convoy',row),donor_warehouse=state.cities[road.home].grain))
    result.update(road_review=facts,receiver_half_road=receive,viable=[route_safety._inputs(o) for o in offers])
    return result


def replay(args):
    root,out,stage,case,ident,start,end,capture,rescue=args
    game=engine(case[:6])
    saved=source(root,stage,case,start)
    game.load_save(saved,0)
    reference={r['step']: (r['world'],r['rng']) for r in lines(root/'raw'/stage/case/'turns.jsonl.gz')}
    assert digest(game.to_dict())==reference[start][0]
    dest=out/f'{ident}-{start}';dest.mkdir(parents=True,exist_ok=False)
    rows=[]; seen=set()
    def probe(game,state,phase):
        target=unit(state,ident)
        if not target or target['owner']!='shu':return
        key=(state.turn,phase)
        if key in seen:return
        seen.add(key)
        rows.append(opportunity(game,state,target,phase))
    original_ai=route_safety.open_ai
    original_schedule=transport_coordination.run
    def ai(g,state,owner):
        if owner=='shu':probe(g,state,'road_ai')
        return original_ai(g,state,owner)
    def schedule(g,state,owner,phase):
        if owner=='shu':probe(g,state,'first_scheduler_'+phase)
        return original_schedule(g,state,owner,phase)
    with ExitStack() as stack:
        if rescue:
            stack.enter_context(patch.object(route_safety,'open_ai',ai))
            stack.enter_context(patch.object(transport_coordination,'run',schedule))
        for step in range(start,end+1):
            if step!=start:game.command('observe_turn',{},game.revision)
            world=game.to_dict()
            if (digest(world),world['rng'])!=reference[step]:raise ValueError((ident,step,'original diverged'))
            if step in capture:
                write(dest/f'turn-{step:03}.json.gz',game.export_save(compact=True))
            if rescue:probe(game,game.state,'settled')
    write(dest/'review.json.gz',rows)
    write(dest/'run.json',dict(case=case,convoy=ident,start=start,end=end,source_checksum=saved['checksum'],
                              matched=end-start+1,measurements=len(rows)))
    return dest.name


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive',type=Path);parser.add_argument('output',type=Path)
    parser.add_argument('--rescue-only',action='store_true')
    opts=parser.parse_args()
    args=[(opts.archive,opts.output,stage,case,i,start,end,{point,point+1,end},False)
          for stage,case,i,start,point,end in PROTOCOL['cases']]
    if opts.rescue_only:args=[]
    r=PROTOCOL['rescue']
    args += [(opts.archive,opts.output,r['stage'],r['case'],r['convoy'],a,b,{410,540,720},True)
             for a,b in r['segments']]
    with ProcessPoolExecutor(max_workers=6) as pool:
        for name in pool.map(replay,args):print(name,flush=True)
