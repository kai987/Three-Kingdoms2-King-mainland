"""Compare ordinary commands and both save formats from the original incident states."""
import argparse
from contextlib import ExitStack
from copy import deepcopy
from dataclasses import asdict
import gzip
import json
from pathlib import Path
from unittest.mock import patch

from common import to_json
from remake import logistics, strategic_granary, transport_capacity
from remake.campaign import digest
from v3081_observe import engine
from v3086_replay import source, unit
from v308_pairs import write


def physical(state):
    return dict(warehouses=digest({key:[c.gold,c.grain,c.reserves, c.roster.officer_ids] for key,c in state.cities.items()}),
                soldiers=dict(state.soldiers),personnel=digest({str(k):asdict(v) for k,v in state.officers.items()}),
                treasures=digest(state.extension['treasury']),books=digest(state.extension.get('command_books')),
                cooldowns=digest(state.extension['logistics']['receipts']),rng=asdict(state.rng))


def capture(state, ident):
    row=unit(state,ident)
    if not row:return None
    orders=state.extension.get(strategic_granary.POOL,{}).get('orders',{})
    return dict(owner=row['owner'],source=row['source'],original_target=row['original_target'],officers=list(row['officers']),
                cargo=dict(row['cargo']),bag=row['journeys'][-1]['supply']['remaining'],delivered=dict(row['delivered']),
                delivery_done=row['delivery_done'],order=deepcopy(orders.get(str(row.get('strategic')))),
                source_owner=state.cities[row['source']].owner)


def simulate(saved, ident, count, mode, dest=None):
    scenario=saved['scenario'].removeprefix('mainland')
    game=engine(scenario)
    game.load_save(saved,0)
    initial=capture(game.state,ident)
    if mode!='continuous':
        restored=engine(scenario)
        restored.load_save(game.export_save(compact=mode=='compact'),0)
        assert digest(restored.to_dict())==digest(game.to_dict())
        game=restored
    transitions=[];terminals=[];closing=[];worlds=[];rng=[]
    close=getattr(logistics,'_close_discharged',None)
    def observed_close(g,state,row):
        if row['id']!=ident:
            return close(g,state,row)
        before=capture(state,ident)
        key=transport_capacity.origin_key(state,before['source'],before['owner'])
        prior=physical(state)
        active_before=transport_capacity.activity(state)
        slots=active_before[key]
        close(g,state,row)
        active_after=transport_capacity.activity(state)
        physical_after=physical(state)
        sample=dict(turn=state.turn,before=before,physical=prior,physical_after=physical_after,
                    slots=slots,slots_after=active_after[key])
        active_before[key]-=1
        assert +active_after==+active_before
        assert not unit(state,ident) and prior==physical_after
        assert sample['slots_after']==slots-1
        if before['order']:
            match=[o for o in strategic_granary.pool(state)['history'] if o['id']==before['order']['id']]
            assert len(match)==1 and match[0]['status']=='settled' and match[0]['reception'] is None
            assert match[0]['reason']=='empty_closed' and match[0]['delivered_grain']==before['delivered']['grain']
            sample['order_after']=deepcopy(match[0])
        closing.append(sample)
    def receipt(kind,row):
        if kind=='terminal' and row['id']==ident:terminals.append(deepcopy(row))
    with ExitStack() as ctx:
        if close:
            ctx.enter_context(patch.object(logistics,'_close_discharged',observed_close))
        ctx.enter_context(transport_capacity.observing(receipt))
        for i in range(count):
            game.command('observe_turn',{},game.revision)
            save=game.export_save(compact=mode!='plain')
            worlds.append(digest(game.to_dict()))
            rng.append(asdict(game.state.rng))
            if dest and i==0:
                write(dest/'after-one.json.gz',save)
                to_json(dest/'browser.json',dict(checksum=game.export_save()['checksum'],turn=game.state.turn))
            if mode!='continuous':
                game=engine(scenario)
                game.load_save(save,0)
                assert digest(game.to_dict())==worlds[-1]
            transitions.append(capture(game.state,ident))
    return dict(initial=initial,worlds=worlds,rng=rng,posted=closing,terminals=terminals,after=transitions)


def fixed(original, archive, out, control):
    label='control' if control else 'release'
    specs=[('screen','208-10-850502',188,152,167,3,True),('long','227-02-850501',402,180,338,3,True),
           ('screen','208-10-850502',188,None,180,2,True),('long','227-02-850501',402,None,353,2,True),
           ('screen','184-02-850501',160,None,180,3,False),('long','227-02-850502',1638,None,713,3,False)]
    for stage,case,ident,start,step,count,qualifies in specs:
        dest=out/label/f'{ident}-{step}'
        dest.mkdir(parents=True,exist_ok=False)
        saved=(source(archive,stage,case,step) if start is None else
               json.loads(gzip.decompress((original/f'{ident}-{start}'/f'turn-{step:03}.json.gz').read_bytes())))
        write(dest/'before.json.gz',saved)
        reference=simulate(saved,ident,count,'continuous',dest)
        for mode in ('compact','plain'):
            if simulate(saved,ident,count,mode)!=reference:raise ValueError((case,step,mode))
        if qualifies and not control:
            assert len(reference['posted'])==len(reference['terminals'])==1
            end=reference['terminals'][0]
            assert end['outcome']=='empty_closed' and end['city'] is None and end['received_officers']==[]
            assert end['troops_received']==0 and end['reusable_turn'] is None
            assert not any(reference['after'])
        else:
            assert not reference['posted'] and all(reference['after'])
        to_json(dest/'result.json',dict(case=case,step=step,formats=['compact','plain','continuous'],**reference))
        print(label,case,ident,step,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('original','archive','output'):parser.add_argument(name,type=Path)
    parser.add_argument('--control',action='store_true')
    o=parser.parse_args();fixed(o.original,o.archive,o.output,o.control)
