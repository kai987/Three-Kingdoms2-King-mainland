"""Bind each emitted candidate to the actual two directions at its constructor."""
from functools import wraps
from hashlib import sha256
import json
from remake import transport_candidates as bids, transport_coordination as tc, historical_campaigns

def sha(x):return sha256(json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
class RecoveryProfile:
    def __init__(self):
        self.reset()
        cls=bids.Pass
        outer=tc._run_recovery
        @wraps(outer)
        def phase(g,s,o,p):
            self.phase=p;self.routes={};self.by_bid={}
            try:return outer(g,s,o,p)
            finally:self.routes={};self.by_bid={};self.phase=None
        tc._run_recovery=phase
        trip=cls.trip
        @wraps(trip)
        def priced(op,forward,back,ids,**kw):
            hits=op.work['trip_cache_hits']
            result=trip(op,forward,back,ids,**kw)
            if self.phase and result is not None:
                self.routes[id(result)]=(result,forward,back,op.work['trip_cache_hits']!=hits)
            return result
        cls.trip=priced
        market=cls._market_route
        @wraps(market)
        def quoted(op,demand,quote,trip,**kw):
            c=market(op,demand,quote,trip,**kw)
            if self.phase and c is not None:self.by_bid[c.key]=self.routes[id(trip)]
            return c
        cls._market_route=quoted
        ordinary=cls._ordinary
        @wraps(ordinary)
        def carried(op,d,p,raw,back):
            c=ordinary(op,d,p,raw,back)
            if self.phase and c is not None:
                # The retrieval is by the exact outward and return objects used by this call.
                self.by_bid[c.key]=next(r for r in reversed(self.routes.values()) if r[1] is raw[3] and r[2] is back and r[0][0]==c.days and r[0][1]==c.return_days)
            return c
        cls._ordinary=carried
        stream=cls._city_routes
        @wraps(stream)
        def capture(op,*args,**kw):
            for c in stream(op,*args,**kw):
                if self.phase:
                    if c.channel=='local':f={'mode':'local','arrival':c.arrival}
                    else:
                        trip,out,back,hit=self.by_bid[c.key]
                        cities=tuple((k,op.state.cities[k].owner,historical_campaigns.transit_allowed(op.state,op.owner,op.state.cities[k].owner))
                            for k in dict.fromkeys((*out['path'],*back['path'])) if k in op.state.cities)
                        f=dict(outward=sha(out['routes']),returning=sha(back['routes']),outward_path=out['path'],return_path=back['path'],
                           access=sha(cities),all_traversed_cities_permitted=all(x[2] for x in cities),
                           trip=sha(trip),dates=[c.arrival,c.conservative_arrival],load=c.load,rations=c.rations,
                           mode=c.mode,net=c.net,conservative_net=c.conservative_net,escorts=c.escorts,price_gold=c.gold)
                    old=self.prev.get(c.key)
                    self.records.append(dict(owner=op.owner,phase=self.phase,key=c.key,source=c.source,target=c.target,channel=c.channel,
                        trip_cache_hit=hit if c.channel!='local' else None,previous_phase=old[0] if old else None,
                        changed=[k for k,v in f.items() if old[1].get(k)!=v] if old else None,actual=f))
                    self.prev[c.key]=self.phase,f
                yield c
        cls._city_routes=capture
    def reset(self):
        self.phase=None;self.prev={};self.records=[];self.routes={};self.by_bid={}
    def finish(self):return dict(offers=self.records)
