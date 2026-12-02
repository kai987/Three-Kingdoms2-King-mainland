"""Unassisted paired observations of convoy movements, rations and original deliveries."""
import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
import gzip
import json
from pathlib import Path
from unittest.mock import patch

from common import TOOL_ROOT, to_json
from remake import logistics, transport_capacity, winter_travel
from remake.campaign import digest
from v3085_campaign import opened, encoded
from v3085_results import lines
from v308_pairs import write

PROTOCOL=json.loads((TOOL_ROOT/'docs/return-diversion-v3087/protocol.json').read_text())


def observe(case, directory):
    game=opened(case['scenario'],case['seed'])
    directory.mkdir(parents=True,exist_ok=False)
    write(directory/'opening.json.gz',game.export_save(compact=True))
    original=logistics.advance_supply
    emit=game._emit_event
    origin_targets={}
    units=defaultdict(Counter)
    balances=Counter()
    moves=[]
    def day(g,state,row,*args,**kw):
        leg=row['journeys'][-1]
        book=leg['supply']
        progress=winter_travel.work(book)
        paid=book['consumed']
        basic=book.get('base_consumed',paid)
        lost=book['lost']
        waiting=row['status']=='waiting'
        spent=original(g,state,row,*args,**kw)
        actual=book['consumed']-paid
        delta=units[row['id']]
        delta['convoy_rations']+=actual
        delta['extra_above_base']+=actual-(book.get('base_consumed',book['consumed'])-basic)
        delta['hunger_losses']+=book['lost']-lost
        if waiting and row['journeys'][-1] is leg and winter_travel.work(book)==progress:
            delta['waiting_convoy_days']+=1
        return spent

    def receipt(kind,row):
        if kind not in ('departure','delivery','terminal'):return
        ident=row['id']
        delta=units[ident]
        if kind=='departure':
            origin_targets[ident]=row['target']
            delta['departures']+=1
        elif kind=='delivery':
            delta['grain_unloaded']+=row['cargo']['grain']
            if row['target']==origin_targets[ident]:
                delta['grain_at_original_target']+=row['cargo']['grain']
        elif row['city'] is not None and row['outcome'] in ('returned_home','received_elsewhere'):
            delta['transport_receptions']+=1
            delta['escort_receptions']+=len(row['received_officers'])
        moves.append(dict(event=kind,**row))

    def ownership(state,kind,**kw):
        result=emit(state,kind,**kw)
        if kind=='city_captured':
            city=kw['city_ids'][0]
            for r in state.extension['logistics']['convoys']:
                if (r['delivery_done'] and r['status']=='returning' and r['journeys'][-1]['target']==city
                        and r['owner']==kw['details']['previous_owner'] and state.cities[city].owner!=r['owner']):
                    moves.append(dict(event='observed_capture_during_return',convoy=r['id'],city=city,
                                      turn=state.turn,clock=r['journeys'][-1]['supply']['clock_tick']))
        return result

    totals=Counter()
    steps=0
    with ExitStack() as ctx:
        ctx.enter_context(patch.object(logistics,'advance_supply',day))
        ctx.enter_context(patch.object(game,'_emit_event',ownership))
        ctx.enter_context(transport_capacity.observing(receipt))
        out=ctx.enter_context(gzip.open(directory/'turns.jsonl.gz','wt',encoding='utf8'))
        while steps<case['turns'] and game.state.phase!='finished':
            moves.clear();balances.clear();units.clear()
            game.command('observe_turn',{},game.revision)
            steps+=1
            for values in units.values():balances.update(values)
            totals.update(balances)
            world=game.to_dict()
            out.write(encoded(dict(step=steps,world=digest(world),rng=world['rng'],balances=balances,by_convoy=dict(units),
                                   moves=moves))+'\n')
    write(directory/'end.json.gz',game.export_save(compact=True))
    to_json(directory/'run.json',dict(**case,completed=steps,totals=totals,phase=game.state.phase,
            active_convoys=len(game.state.extension['logistics']['convoys'])))


def transparent(case,directory,recorded):
    """No observers or patches on this run; compare every ordinary command."""
    game=opened(case['scenario'],case['seed'])
    steps=0
    for row in lines(recorded/'turns.jsonl.gz'):
        game.command('observe_turn',{},game.revision)
        world=game.to_dict()
        steps+=1
        assert row['step']==steps and row['world']==digest(world) and row['rng']==world['rng']
    assert steps==case['turns']
    to_json(directory/'result.json',dict(case=case,matched_steps=steps,terminal_checksum=game.export_save()['checksum']))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path);parser.add_argument('index',type=int,choices=(0,1))
    parser.add_argument('--verify-unobserved',type=Path)
    opts=parser.parse_args();case=PROTOCOL['independent'][opts.index]
    name=f"{case['scenario']}-{case['seed']}"
    if opts.verify_unobserved:transparent(case,opts.output/name,opts.verify_unobserved/name)
    else:observe(case,opts.output/name)
