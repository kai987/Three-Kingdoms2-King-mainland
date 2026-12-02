"""Existing funded counterexample: Bei Di falls, convoy 226 returns via Hanzhong."""
import argparse
from contextlib import ExitStack
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from common import to_json
from remake import logistics, march_supply, transport_capacity
from remake.campaign import digest, verified_save_content
from v3081_observe import engine
from v3086_fixed import capture
from v3086_replay import unit
from v3086_results import read
from v3087_incident import position, reprice


def run(inputs, mode):
    g=engine('227-02')
    g.load_save(read(inputs/'turn-114.json.gz'),0)
    changes=[]; receipts=[]; reception=[]; worlds=[]
    initial=capture(g.state,226)
    def tracked(kind,row):
        if kind in ('reroute','delivery','terminal') and row['id']==226:
            receipts.append(dict(event=kind,**deepcopy(row)))
    begin=logistics._begin_journey
    dock=logistics._dock
    def divert(game,state,row,here,target,*args,**kw):
        if row['id']!=226:
            return begin(game,state,row,here,target,*args,**kw)
        quote=reprice(game,state,row)
        ok=begin(game,state,row,here,target,*args,**kw)
        changes.append(dict(quote=quote,selected=target,committed=ok,prepaid=kw.get('prepaid'),
                            after=position(game,state,row)))
        return ok
    def receive(game,state,row,target,**kw):
        if row['id']!=226:return dock(game,state,row,target,**kw)
        current=position(game,state,row)
        key=transport_capacity.origin_key(state,row['source'],row['owner'])
        before=transport_capacity.activity(state)[key]
        stock=target.grain
        physical=march_supply._completion_tick(row['journeys'][-1]['supply'],row['journeys'][-1]['quote']['days'])
        ok=dock(game,state,row,target,**kw)
        reception.append(dict(before=current,received=ok,city=target.id,receiver_owner=target.owner,
            physical_tick=physical,stock_before=stock,stock_after=target.grain,slots_before=before,
            slots_after=transport_capacity.activity(state)[key],roster=[i for i in current['officers'] if i in target.roster.officer_ids]))
        return ok
    for step in range(115,120):
        with ExitStack() as stack:
            stack.enter_context(patch.object(logistics,'_begin_journey',divert))
            stack.enter_context(patch.object(logistics,'_dock',receive))
            stack.enter_context(transport_capacity.observing(tracked))
            g.command('observe_turn',{},g.revision)
        domain=g.to_dict();h=digest(domain)
        assert h==digest(verified_save_content(read(inputs/f'turn-{step}.json.gz'))['state'])
        worlds.append(dict(step=step,world=h,checksum=g.export_save()['checksum'],rng=domain['rng'],
                           convoy=capture(g.state,226)))
        save=g.export_save(compact=mode!='plain')
        if mode!='continuous':
            g=engine('227-02')
            g.load_save(save,0)
            assert digest(g.to_dict())==h
    return dict(initial=initial,changes=changes,receipts=receipts,reception=reception,worlds=worlds)


def execute(inputs,out):
    out.mkdir(parents=True,exist_ok=False)
    data=run(inputs,'continuous')
    for mode in ('compact','plain'):
        assert run(inputs,mode)==data
    change,=data['changes']
    received,=data['reception']
    end,=(r for r in data['receipts'] if r['event']=='terminal')
    assert change['committed'] and change['selected']=='wudu' and change['quote']['at']['here']=='hanzhong'
    assert 0 < change['prepaid'] <= change['after']['bag'] and received['receiver_owner'] == 'wei'
    assert received['received'] and received['slots_after']==received['slots_before']-1
    assert received['stock_after']-received['stock_before']==received['before']['bag']==41
    assert received['roster']==end['received_officers']==[558] and end['delivered']['grain']==1629
    assert change['after']['bag']-received['before']['bag']==45
    to_json(out/'result.json',data)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('inputs',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args();execute(a.inputs,a.output)
