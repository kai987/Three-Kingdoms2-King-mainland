"""Observe the live scheduler and the downstream transfer call in one restored command."""
import argparse
from contextlib import ExitStack
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
import gzip
import json

from common import Catalog, HeadlessCampaign, ROOT
from remake import command_books, logistics, logistics_strategy, transport_candidates as candidates
from remake.campaign import digest
from v3075_screen import write


def replay(case, raw):
    info=json.loads((raw/(case+'.json')).read_text())
    g=HeadlessCampaign(Catalog(ROOT/'game/data/campaigns/227-02.json'),record_journal=False)
    g.load_save(json.loads(gzip.decompress((raw/(case+'.save.json.gz')).read_bytes())),0)
    key,owner,front=(info[k] for k in ('source','owner','front'))
    log=[]
    def record(action,state,**fields):
        source=state.cities[key]
        busy=g._march_ids(state)
        stationed=[i for i in source.roster.officer_ids if i not in busy and state.officers[i].alive and state.officers[i].faction_id==owner]
        p=logistics._pool(state)['cities'][key]['policy']
        log.append(dict(action=action,turn=state.turn,present=len(stationed),troops=sum(state.officers[i].troops for i in stationed),
                        roster=stationed,gold=source.gold,grain=source.grain,reserves=source.reserves,policy=deepcopy(p),
                        books=command_books.remaining(state,owner),front_owner=state.cities[front].owner,**fields))
    real_commit,real_auto,real_report=candidates.commit,logistics._auto_transfer_city,logistics._transfer_report
    original_auto_dispatch=logistics.auto_dispatch_city
    def domestic_dispatch(game,state,city,*args,**kwargs):
        if city==key: record('domestic_dispatch_entry',state,non_grain=kwargs.get('non_grain',False))
        result=original_auto_dispatch(game,state,city,*args,**kwargs)
        if city==key: record('domestic_dispatch_return',state,success=result)
        return result
    def dispatch(game,state,c):
        active=c.source==key and c.channel=='regional' and c.target==info['grain_city']
        if active: record('selected_before_purchase',state,escorts=c.escorts)
        result=real_commit(game,state,c)
        if active: record('after_purchase_and_dispatch',state,convoy=result[0])
        return result
    def transfer(game,state,city):
        if city==key: record('auto_transfer_called',state)
        result=real_auto(game,state,city)
        if city==key: record('auto_transfer_returned',state,success=result)
        return result
    def report(state,source,reason,**details):
        if source.id==key: record('transfer_report',state,reason=reason,details=details)
        return real_report(state,source,reason,**details)
    with ExitStack() as stack:
        for obj,attr,fn in ((candidates,'commit',dispatch),(logistics,'_auto_transfer_city',transfer),
                            (logistics,'_transfer_report',report),(logistics,'auto_dispatch_city',domestic_dispatch)):
            stack.enter_context(patch.object(obj,attr,fn))
        g.command('observe_turn',{},g.revision)
    turn=next(r for r in json.loads((raw/'turns.json').read_text()) if r['turn']==g.state.turn)
    assert digest(g.to_dict())==turn['world']
    return dict(case=case,events=log,after_hash=turn['world'])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('baseline',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    write(args.output,[replay(case,args.baseline) for case in ('competition','urgent')])
