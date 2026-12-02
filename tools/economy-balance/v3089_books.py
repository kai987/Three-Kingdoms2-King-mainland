"""Verify every natural world and total actual support command costs."""
import argparse
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from common import to_json
from remake import command_books, grain_market, transport_capacity
from remake.campaign import digest
from v3081_analysis import events_at
from v3081_observe import engine
from v3086_results import read
from v308_pairs import write
import json


def verify(folder,out):
    saved=read(folder/'opening.json.gz')
    game=engine(saved['scenario'].removeprefix('mainland'))
    game.load_save(saved,0)
    purchases=Counter()
    spend=command_books.spend
    trade=grain_market.transfer
    book_rows=[]
    market=[]
    sail=[]
    def debited(state,city,kind):
        amount=spend(state,city,kind)
        if amount:
            book_rows.append([state.turn,city.owner,city.id,kind,amount])
        return amount
    def traded(state,city,direction,grain,**details):
        result=trade(state,city,direction,grain,**details)
        if direction=='buy':
            payer=details.get('payer') or city
            purchases[state.turn,state.cities[payer].owner,payer]+=1
            market.append([state.turn,payer,city,grain,details.get('gold'),details.get('channel')])
        return result
    def receipt(kind,row):
        if kind=='departure' and (row['cargo']['grain'] or row['purpose'] in ('army','convoy_relief','road_relief')):
            sail.append([row['turn'],row['owner'],row['source'],row['id'],row['command_books']])
    with events_at(folder/'observation') as stream, ExitStack() as hooks:
        hooks.enter_context(patch.object(command_books,'spend',debited))
        hooks.enter_context(patch.object(grain_market,'transfer',traded))
        hooks.enter_context(transport_capacity.observing(receipt))
        turns=0
        for line in stream:
            if b'"stream":"run"' not in line:continue
            ref=json.loads(line)['data']
            game.command('observe_turn',{},game.revision)
            world=game.to_dict()
            assert digest(world)==ref['world'] and world['rng']==ref['rng']
            turns+=1
    assert turns==read(folder/'observation/run.json')['turns']
    assert game.export_save(compact=True)==read(folder/'observation/terminal.json.gz')
    transport=sum(r[-1] for r in sail)
    dispatch=Counter()
    for turn,owner,city,_,n in sail:dispatch[turn,owner,city]+=n
    bins=Counter()
    for turn,owner,city,kind,n in book_rows:
        site=turn,owner,city
        if kind=='dispatch_transport' and dispatch[site]:
            dispatch[site]-=n;bins['physical_transport']+=n
        elif kind=='trade_grain' and purchases[site]:
            purchases[site]-=1;bins['grain_purchase']+=n
        elif kind in ('resupply_march','requisition_grain','emergency_grain'):
            bins['direct_aid']+=n
    assert not +dispatch and bins['physical_transport']==transport
    out.mkdir(parents=True,exist_ok=False)
    write(out/'debits.json.gz',dict(orders=book_rows,purchases=market,food_convoys=sail))
    to_json(out/'totals.json',dict(matched=turns,all_books=sum(r[-1] for r in book_rows),
            support_books=sum(bins.values()),categories=dict(bins)))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path);p.add_argument('out',type=Path)
    args=p.parse_args();verify(args.input,args.out)
