"""Screen committed regional procurement on real observer turns; never change its selection."""
import argparse
from collections import Counter
from contextlib import ExitStack
from dataclasses import asdict
import gzip
import json
from pathlib import Path
from unittest.mock import patch

from common import Catalog, HeadlessCampaign, ROOT
from remake import command_books, logistics, march_supply, strategic_granary, staging_supply
from remake import transport_allocation, transport_candidates, transport_coordination
from remake.campaign import digest


def write(path, value):
    data=json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
    path.write_bytes(gzip.compress(data,mtime=0) if path.suffix=='.gz' else data+b'\n')


def opening(date, seed):
    settings=json.loads((ROOT/'docs/personnel-competition-v3075/opening.json').read_text())
    game=HeadlessCampaign(Catalog(ROOT/f'game/data/campaigns/{date}.json'),record_journal=False)
    game.command('new',dict(settings,seed=seed),0)
    return game


def inspect_choice(game,state,c,plan,choices):
    source=state.cities[c.source]
    policy=logistics._pool(state)['cities'][source.id]['policy']
    entry=dict(turn=state.turn,owner=source.owner,source=source.id,grain_city=c.target,
               escort=list(c.escorts),load=c.load,books=command_books.remaining(state,source.owner),
               rng=[state.rng.state,state.rng.draws],demand=asdict(c.demand),retained=policy['reserve_officers'])
    present=logistics._present_count(game,state,source)
    entry.update(present=present)
    if present-policy['reserve_officers']!=1:return entry
    target=logistics._target(game,state,source,policy)
    if target is None or target==source or target.owner!=source.owner:return entry
    staffing=logistics._transfer_staffing(game,state,source,target,policy)
    entry.update(front=target.id,staffing=staffing)
    if not staffing['slots']:return entry
    route=logistics._safe_quote(game,state,source,target,policy)
    if not route:return entry
    mode,quote=route
    ids=sorted(logistics._eligible(game,state,source),key=lambda i:(-state.officers[i].profile.martial_strength,logistics._key(i)))
    for ident in ids:
        if logistics._rations(game,state,quote,[ident],{'reserves':0})<=source.grain-policy['reserve_grain']:break
    else:return entry
    trip=game._travel_path(state,source.id,target.id,source.owner,mode,adjacent=False,officers=[ident])
    if not trip:return entry
    stock=staging_supply.available(state,source)
    bag=march_supply.estimate(state,[ident],trip,game=game,ordinary=True,stock=stock)
    if stock<bag:return entry
    front=target in logistics._fronts(game,state,source.owner)
    urgent=front and (plan.budgets[target.id]['threatened'] or
                      logistics._present_count(game,state,target)+staffing['inbound']<=2)
    d=c.demand
    local=next((a for a in choices if a.channel=='local' and a.demand==d),None)
    city=state.cities[c.target]
    now=(state.turn-1)*10
    last=max((due for due,n in d.installments if n),default=now)
    bills=sum(due for i,(_,due,_) in enumerate(plan.cities[city.id].timeline,1) if now+i*10<=last)
    free= min(strategic_granary.available(state,city),max(0,city.grain-plan.budgets[city.id]['reserved_grain']))
    floor=max(policy['reserve_grain'],plan.budgets[source.id]['minimum_export_floor'])
    safe=bool(policy['enabled'] and not plan.budgets[source.id]['threatened']
              and strategic_granary.available(state,source)-bag>=floor
              and all(getattr(source,k)>=policy['reserve_'+k] for k in ('gold','reserves')))
    entry.update(transfer=ident,troops=state.officers[ident].troops,mode=mode,days=trip['days'],bag=bag,
                 urgent=urgent,source_safe=safe,frontline=front,bills=bills,free=free,original_deadline=d.original_deadline,
                 local=local.load if local else 0,local_gold=local.gold if local else None,
                 local_buyer=list(local.escorts) if local else [],last_due=last,
                 potential=bool(urgent and safe and local and free+local.load>=bills>0
                    and now<d.original_deadline and local.load>=d.remaining and
                    entry['books']>=2+transport_coordination._reserved_books(state,source.owner)))
    return entry


def screen(date,seed,limit,out):
    out.mkdir(parents=True,exist_ok=False)
    game=opening(date,seed)
    select=transport_coordination.select
    build=transport_candidates.Pass.build
    commit=transport_candidates.commit
    cache={};records=[];seen=set();turns=[];counts=Counter()
    def selected(choices,*args,**kwargs):
        cache['choices']=choices
        return select(choices,*args,**kwargs)
    def built(self,demands,plan,*args):
        cache['plan']=plan
        return build(self,demands,plan,*args)
    def dispatch(g,s,c):
        if c.channel!='regional' or c.demand.kind!='city':return commit(g,s,c)
        counts['selected']+=1
        e=inspect_choice(g,s,c,cache['plan'],cache['choices'])
        result=commit(g,s,c)
        e.update(convoy=result[0],post_present=logistics._present_count(g,s,s.cities[c.source]))
        records.append(e)
        if result[0] and 'transfer' in e and e['post_present']==e['retained']:
            for category in ('competition','urgent','potential'):
                if category!='competition' and not e[category]:continue
                counts[category]+=1
                if category not in seen:
                    save=g.export_save(compact=True)
                    assert save['scenario']==g.catalog.data['id'] and g.state.turn==s.turn and g.state.phase=='city'
                    write(out/(category+'.save.json.gz'),save)
                    write(out/(category+'.json'),e)
                    seen.add(category)
        return result
    with ExitStack() as stack:
        for obj,name,impl in ((transport_coordination,'select',selected),(transport_candidates.Pass,'build',built),
                              (transport_candidates,'commit',dispatch)):
            stack.enter_context(patch.object(obj,name,impl))
        for _ in range(limit):
            if game.state.phase=='finished':break
            game.command('observe_turn',{},game.revision)
            turns.append(dict(turn=game.state.turn,rng=[game.state.rng.state,game.state.rng.draws],
                              world=digest(game.to_dict())))
            if len(turns)%12==0:print(date,len(turns),counts,flush=True)
    write(out/'orders.json.gz',records)
    write(out/'turns.json',turns)
    write(out/'result.json',dict(date=date,seed=seed,turns=len(turns),counts=dict(counts),
                                 catalog_sha256=game.catalog.sha256,final=game.export_save(compact=True)['checksum']))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('date');parser.add_argument('seed',type=int);parser.add_argument('output',type=Path)
    args=parser.parse_args()
    screen(args.date,args.seed,72,args.output)
