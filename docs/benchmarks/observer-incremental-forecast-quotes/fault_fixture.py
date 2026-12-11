"""Faults at real July transactions, on independent stock and probe browser sessions."""
from contextlib import ExitStack
from unittest.mock import patch
import json
from remake import logistics, strategic_granary, transport_candidates as bids, transport_coordination as tc
from remake import command_books
from remake.errors import GameError

def run_fault(rt,case):
    initial=rt.session.export_save()
    rev=rt.session.revision
    body=json.dumps(dict(kind='observe_turn',payload={},revision=rev),separators=(',',':'))
    def command():
        return rt.dispatch_shared_bytes('/api/command','POST',body,'')['status']
    actions=[]
    phase=None;owner=None
    phasefn=tc._run_recovery
    def stage(g,s,o,p):
        nonlocal phase,owner
        owner,phase=o,p
        try:return phasefn(g,s,o,p)
        finally:owner=phase=None
    original=tc._commit
    def fail(*args,**kwargs):raise GameError('controlled quote invalidation')
    def commit(g,s,c):
        channel={'ordinary':'ordinary','partial':'regional','cancel':'granary','refuse':'local','interrupt':'local'}[case]
        if phase!='followup' or c.channel!=channel or actions or (case=='ordinary' and owner!='goguryeo'):
            return original(g,s,c)
        city=s.cities[c.source]
        def account():return [command_books.remaining(s,c.demand.owner),city.grain,city.gold,tuple(city.roster.officer_ids)]
        before=account()
        with ExitStack() as stack:
            if case=='partial':stack.enter_context(patch.object(logistics,'dispatch',fail))
            if case=='refuse':stack.enter_context(patch.object(bids,'commit',fail))
            if case=='cancel':stack.enter_context(patch.object(strategic_granary,'launch',fail))
            answer=original(g,s,c)
        actions.append(dict(channel=c.channel,source=c.source,target=c.target,escorts=c.escorts,before=before,after=account(),outcome=answer))
        if case=='interrupt':raise RuntimeError('after a real payment')
        return answer
    quotes=bids.Pass._city_offer_page
    def filter_ordinary(op,*args,**kwargs):
        for c in quotes(op,*args,**kwargs):
            if case!='ordinary' or owner!='goguryeo' or phase!='followup' or c.channel=='ordinary':yield c
    with patch.object(tc,'_run_recovery',stage),patch.object(tc,'_commit',commit),patch.object(bids.Pass,'_city_offer_page',filter_ordinary):
        status=command()
        if case=='interrupt':
            assert status==500 and initial==rt.session.export_save() and rt.session.revision==rev
            status=command()
        assert status==200 and rt.session.revision==rev+1 and len(actions)==1
    record=actions[0]
    if case=='partial':
        assert record['outcome'][:2]==(False,True) and record['before'][0]==record['after'][0]+1 and record['before'][1]<record['after'][1]
    if case in ('refuse','cancel'):assert record['before']==record['after'] and record['outcome'][:2]==(False,False)
    if case in ('ordinary','interrupt'):assert record['outcome'][0]
    save=rt.session.export_save()
    return dict(case=case,orders=actions,save=save['checksum'],rng=save['state']['rng'],turn=save['state']['turn'])
