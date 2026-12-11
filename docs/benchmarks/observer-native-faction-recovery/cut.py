"""Price the service-preserving phase cut without generating synthetic orders.

Retain authoritative forecasts, demand discovery and fresh service quotes. Measure
their exclusive cost including live commitment effects. A separate packet timer
prices a compact phase/offer/change handshake using the existing Rust JSON ABI.
No proposal from the timing probe can reach an execution handler.
"""
from collections import Counter
from functools import wraps
from time import perf_counter
from remake import ai_core, command_books, faction_economy, transport_coordination as tc
from remake import transport_candidates as cand, transport_offer_cache


class RecoveryProfile:
    def __init__(self):
        self.reset()
        original=tc._run_recovery
        def phase(game,state,owner,stage):
            self.row=dict(owner=owner,phase=stage,services=Counter(),packet=Counter())
            self.tokens={}
            start=perf_counter()
            try:
                return original(game,state,owner,stage)
            finally:
                self.row['inclusive']=(perf_counter()-start)*1000
                self.rows.append(self.row)
                self.row=None
                self.tokens.clear()
        tc._run_recovery=wraps(original)(phase)
        self.time(faction_economy,'plan','forecasts')
        self.time(tc,'_discover','discovery')
        self.time(tc,'_commit','payment')
        self.time(transport_offer_cache.CityOfferCache,'refresh','invalidation')
        # Only measure execution between yields; leave the calling loop on its own clock.
        for name in ['_city_routes','_relief','_transshipment']:
            self.stream(name)
        self.pages()
        self.generations()
        self.acks()

    def reset(self):
        self.rows=[]
        self.row=None
        self.tokens={}
        self.stack=[]

    def time(self,obj,name,label):
        original=getattr(obj,name)
        @wraps(original)
        def timed(*args,**kwargs):
            if self.row is None:return original(*args,**kwargs)
            start=perf_counter()
            try:return original(*args,**kwargs)
            finally:self.row['services'][label]+=(perf_counter()-start)*1000
        setattr(obj,name,timed)

    def stream(self,name):
        original=getattr(cand.Pass,name)
        @wraps(original)
        def generated(*args,**kwargs):
            iterator=original(*args,**kwargs)
            if self.row is None:
                yield from iterator
                return
            while True:
                start=perf_counter()
                try: row=next(iterator)
                except StopIteration: return
                finally:self.row['services'][name]+=(perf_counter()-start)*1000
                yield row
        setattr(cand.Pass,name,generated)

    def send(self,label,make):
        # The stdlib JSON input is authoritative live data. register/unregister
        # exercise real Rust parse, owned storage and release; the reply is a
        # context token only. This costs a second call that a resident delta ABI
        # could avoid. Count each stage separately, without claiming a lower bound.
        start=perf_counter()
        data=make()
        made=perf_counter()
        handle=ai_core._web_request(op='register',data=data)
        registered=perf_counter()
        ai_core._web_request(op='unregister',context=handle)
        end=perf_counter()
        stats=self.row['packet']
        stats[label+'_count']+=1
        stats[label+'_projection_ms']+=(made-start)*1000
        stats[label+'_transfer_parse_store_ms']+=(registered-made)*1000
        stats[label+'_release_ms']+=(end-registered)*1000

    def pages(self):
        original=cand.Pass._city_offer_page
        @wraps(original)
        def page(operation,demands,plan):
            rows=list(original(operation,demands,plan))
            if self.row is not None:
                def packet():
                    ids=[]
                    fresh=[]
                    for row in rows:
                        key=id(row)
                        if key not in self.tokens:
                            index=len(self.tokens)
                            self.tokens[key]=row,index
                            fresh.append([index,row.demand.key,row.channel,row.source,row.target,row.escorts,
                                row.mode,row.arrival,row.conservative_arrival,row.net,row.conservative_net,
                                row.load,row.rations,row.days,row.return_days,row.command_books,row.gold])
                        ids.append(self.tokens[key][1])
                    return dict(ids=ids,fresh=fresh,demands=[[d.key,d.priority,d.original_deadline,
                        d.deadline,d.remaining,d.installments] for d in demands])
                self.send('page',packet)
            yield from rows
        cand.Pass._city_offer_page=page

    def generations(self):
        original=tc._timers
        @wraps(original)
        def timed(state,owner,found,**kwargs):
            rows=original(state,owner,found,**kwargs)
            if self.row is not None:
                self.send('live',lambda:dict(books=command_books.remaining(state,owner),
                    cities=[[c.id,c.grain,c.gold,list(c.roster.officer_ids)] for c in state.cities.values() if c.owner==owner],
                    demands=[[d.key,d.priority,d.original_deadline,d.deadline,d.remaining,d.gold,d.installments] for d in rows]))
            return rows
        tc._timers=timed

    def acks(self):
        original=tc._commit
        @wraps(original)
        def ack(game,state,bid):
            result=original(game,state,bid)
            if self.row is not None:
                self.send('ack',lambda:dict(outcome=result,books=command_books.remaining(state,bid.demand.owner),
                    cities=[[k,state.cities[k].grain,state.cities[k].gold,list(state.cities[k].roster.officer_ids)]
                            for k in dict.fromkeys((bid.source,bid.target))]))
            return result
        tc._commit=ack

    def finish(self):
        return dict(phases=self.rows)
