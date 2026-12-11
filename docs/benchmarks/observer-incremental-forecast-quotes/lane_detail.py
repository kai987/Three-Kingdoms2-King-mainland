"""Additional comparisons across actual phase boundaries in one diagnostic restore."""
import json
from remake import historical_campaigns, strategic_granary, transport_capacity, city_economy
BaseProfile=RecoveryProfile

class RecoveryProfile(BaseProfile):
    def reset(self):
        super().reset()
        self.turn_facts={};self.extra=[];self.hit_lanes=Counter();self.miss_lanes=0
    def hit(self,rows):
        super().hit(rows)
        if self.current is not None:self.hit_lanes['positive' if rows else 'negative']+=1
    def miss(self,*args):
        super().miss(*args)
        if self.current is not None:self.miss_lanes+=1
    def fresh(self,fn):
        original=super().fresh(fn)
        def run(op,demands,plan,**kw):
            state=op.state
            for row in original(op,demands,plan,**kw):
                if self.current is not None:
                    k=row.key
                    src=state.cities[row.source];dst=state.cities[row.target]
                    policy=state.extension['logistics']['cities'][src.id]['policy']
                    def freeze(x):
                        return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'),default=str)
                    offers=row.offer if isinstance(row.offer,dict) else {}
                    trip=self.trip_rows.get((src.id,dst.id,row.escorts,row.days,row.return_days),set())
                    paths={(a,b) for a,b,_ in trip}
                    routes=next(iter(paths)) if len(paths)==1 else None
                    path_cities={k for path in routes for _,a,b,_ in path for k in (a,b)} if routes else set()
                    active=transport_capacity.activity(state)
                    absents=city_economy.absent_troops(op.game,state)
                    facts=dict(demand=row.demand,source=(src.grain,src.gold,src.reserves),destination=(dst.grain,dst.gold,dst.reserves),
                      source_budget=freeze(plan.budgets[src.id]),destination_budget=freeze(plan.budgets[dst.id]),
                      source_roster=tuple(src.roster.officer_ids),dest_roster=tuple(dst.roster.officer_ids),
                      personnel=tuple((i,state.officers[i].faction_id,state.officers[i].alive,
                         state.officers[i].health,state.officers[i].troops,i in absents,
                         state.extension['officer_actions'].get(str(i)),i in src.roster.officer_ids) for i in row.escorts),
                      holds=tuple((r['id'],r['source'],r['target'],r['load'],r['rations']) for r in strategic_granary.commitments(state)
                                  if r['source'] in (src.id,dst.id) or r['target'] in (src.id,dst.id)),
                      market=(grain_market.available(state,src.id,'buy'),grain_market.available(state,dst.id,'buy')),
                      policy=freeze(policy),capacity=(transport_capacity.active_count(state,src,active),transport_capacity.dispatch_count(state,src.id),
                           transport_capacity.dispatch_blocker(state,src,active)),
                      prices=freeze({k:v for k,v in offers.items() if k in ('rate','buy','sell','gold','landed_cents','purchase_rate')}),
                      book_gates=(command_books.can_spend(state,op.owner,1),command_books.can_spend(state,op.owner,2)),
                      source_owner=src.owner,destination_owner=dst.owner,
                      dates=(row.arrival,row.conservative_arrival,row.days,row.return_days),
                      resources=(row.load,row.rations,row.net,row.conservative_net,row.gold))
                    if routes:
                        facts.update(outward=routes[0],returning=routes[1],
                            access=tuple(sorted((k,state.cities[k].owner,historical_campaigns.transit_allowed(state,op.owner,state.cities[k].owner)) for k in path_cities if k in state.cities)))
                    prev=self.turn_facts.get(k)
                    changed=None if prev is None else sorted(name for name in facts.keys()&prev[2].keys() if facts[name]!=prev[2][name])
                    same=None if prev is None else sorted(name for name in facts.keys()&prev[2].keys() if facts[name]==prev[2][name])
                    self.extra.append(dict(owner=op.owner,phase=self.stage,generation=self.gen,key=k,
                        why=self.current['fresh'][-1]['why'],prior_phase=prev[0] if prev else None,prior_generation=prev[1] if prev else None,
                        changed=changed,unchanged=same,trip_evidence='unambiguous' if routes else 'local' if row.channel=='local' else 'unresolved',
                        priced_eligible=True))
                    self.turn_facts[k]=self.stage,self.gen,facts
                yield row
        return run
    def finish(self):
        return dict(offers=self.extra,hit_lanes=self.hit_lanes,miss_lanes=self.miss_lanes)
