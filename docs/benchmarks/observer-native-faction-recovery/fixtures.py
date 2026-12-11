"""Independent reference/candidate sessions at a real July order, with one controlled fault."""
from collections import Counter
from contextlib import ExitStack, nullcontext
from dataclasses import replace
import json
from pathlib import Path
import sys
from unittest.mock import patch
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'observer-runtime-architecture'))
from native import runtime, march_core, br
from remake import ai_core, logistics, regional_market, strategic_granary, transport_candidates as bids
from remake import transport_coordination as tc, resident_recovery as rr, command_books
from remake.errors import GameError
from remake.transport_allocation import Candidate
from remake.transport_demands import Demand


def session(save, export, candidate, fault):
    rt=runtime(export)
    d=dict(save=save,revision=rt.session.revision)
    def post(path,fields):
        body=json.dumps(fields,ensure_ascii=False,separators=(',',':'))
        return rt.dispatch_shared_bytes('/api/'+path,'POST',body,'')['status']
    assert post('load',d)==200
    before=rt.session.export_save()
    rev=rt.session.revision
    order=dict(kind='observe_turn',payload={},revision=rev)
    actions=[]
    raw=tc._commit
    phase=tc._run_recovery
    current=None
    calls=Counter()
    invoke=ai_core.invoke
    def count(op,**kw):
        if op=='faction_recovery_v1':calls[kw['action']]+=1
        return invoke(op,**kw)
    def stage(g,s,o,p):
        nonlocal current
        current=p
        try:return phase(g,s,o,p)
        finally:current=None
    def fail(*a,**kw):raise GameError('controlled live invalidation')
    def commit(g,s,row):
        channel=dict(partial='regional',cancel='granary',interrupt='local',refuse='local')[fault]
        if current!='followup' or row.channel!=channel or actions:return raw(g,s,row)
        city=s.cities[row.source]
        def account():return [command_books.remaining(s,row.demand.owner),city.grain,city.gold]
        start=account()
        with ExitStack() as stack:
            if fault=='partial':stack.enter_context(patch.object(logistics,'dispatch',fail))
            if fault=='cancel':stack.enter_context(patch.object(strategic_granary,'launch',fail))
            if fault=='refuse':stack.enter_context(patch.object(bids,'commit',fail))
            result=raw(g,s,row)
        actions.append(dict(channel=channel,source=row.source,target=row.target,before=start,after=account(),result=result))
        if fault=='interrupt':raise RuntimeError('interrupted after actual payment')
        return result
    with (patch.object(br,'using_backend',lambda _:march_core.using_backend('rust')),
          patch.object(tc,'_run_recovery',stage),patch.object(tc,'_commit',commit),patch.object(ai_core,'invoke',count),
          (nullcontext() if candidate else patch.object(rr,'phase',lambda *a:nullcontext()))):
        result=post('command',order)
        if fault=='interrupt':
            assert result==500 and rt.session.revision==rev and rt.session.export_save()==before
            result=post('command',order)
        assert result==200 and len(actions)==1
        saved=rt.session.export_save()
        assert rt.session.revision==rev+1
    if candidate:assert calls['open']>0 and calls['open']==calls['close'] and calls['select']>0
    action=actions[0]
    before,after=action['before'],action['after']
    if fault=='partial':assert before[0]-after[0]==1 and after[1]>before[1] and after[2]<before[2] and action['result'][:2]==(False,True)
    if fault in ('refuse','cancel'):assert before==after and not action['result'][0]
    if fault=='interrupt':assert before[0]>after[0] and action['result'][0]
    return dict(actions=actions,save=saved['checksum'],rng=saved['state']['rng'],native=dict(calls))


def freshness():
    c=rr.Context()
    try:
        d=Demand('f','city','t',1,40,500,500,installments=((40,500),))
        a=Candidate(d,'ordinary','s','t',(1,),'land',12,12,500,500,500,1,10,10,1,{})
        b=replace(a,source='s2',escorts=(2,))
        choices=c.page({d.key:[a,b]})
        assert c.select(choices,3,0) is a
        ticket=c.pending
        c.verify(a,ticket)
        c.ack(a,ticket,True,True,2)
        assert c.select(choices,2,0) is a
        for fn in (lambda:c.verify(a,ticket),
                   lambda:ai_core.invoke('faction_recovery_v1',action='ack',handle=c.handle,generation=0,
                                          selected=0,outcome='paid',books=1)):
            try:fn()
            except (RuntimeError,ValueError):pass
            else:raise AssertionError('stale proposal accepted')
        c.ack(a,c.pending,False,False,2)
        assert c.handle is None
        c=rr.Context()
        assert c.page({d.key:[replace(a,load=2**40)]}) is None and c.handle is None
        return dict(same_offer_new_generation=True,refused_closes=True,unbounded_integer_falls_back=True)
    finally:c.close()


if __name__=='__main__':
    save,export,out=sys.argv[1:]
    data=json.loads(Path(save).read_bytes())
    with march_core.using_backend('rust'):
        results=dict(freshness=freshness(),cases={})
        for fault in ('partial','cancel','refuse','interrupt'):
            ref=session(data,Path(export),False,fault)
            candidate=session(data,Path(export),True,fault)
            for key in ('actions','rng','save'):assert ref[key]==candidate[key],(fault,key)
            results['cases'][fault]=dict(reference=ref,candidate=candidate)
    Path(out).write_text(json.dumps(results,indent=2)+'\n')
