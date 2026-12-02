"""Read-only, inventory-backed comparisons for a returning formation on its real node."""
from heapq import heappop, heappush
from itertools import count

from remake import faction_economy, historical_campaigns, march_supply
from remake import node_refill, staging_supply, strategic_granary, winter_travel
from remake.logistics_rules import ceil_div


class ReturnQuotes:
    def __init__(self, game, state, row, here, destination):
        self.game, self.state = game, state
        self.row, self.here, self.home = row, here, destination
        self.owner = row['owner']
        self.units = march_supply.ration_units(state,row['officers'])
        self.divisor = march_supply.book_denominator(row['supply'])
        self.bag = row['supply']['remaining']
        self.credit = row['supply']['credit_units']
        self.funds = self.bag*self.divisor + self.credit
        self.protection = node_refill.Protection(game,state)
        self.book = faction_economy.pending(state,self.owner,granary=strategic_granary.enabled(state))
        self.stocks = {}
        self.costs = {}
        self.edges = None

    def stock(self, key):
        if key in self.stocks:
            return self.stocks[key]
        c = self.state.cities[key]
        own = c.owner==self.owner
        # A predecessor's booking is bound to its old route. It is not a credit
        # for an as-yet-unbooked successor. Never subtract the same booking twice.
        claims = self.book.breakdown(key) if own else {}
        staged = staging_supply.held(self.state,key)
        other = sum(item.amount for item in self.book.held.values() if own and item.source_city_id==key
                    and item.resource_type=='grain' and not item.plan_id.startswith('march:'))
        meal = self.protection.meal(c).grain
        earmarked = strategic_granary.reserve_grain(self.state,c) if own else 0
        free = max(0,c.grain-meal-staged-other) if own else 0
        self.stocks[key] = dict(city=key,owner=c.owner,own=own,transit=historical_campaigns.transit_allowed(
            self.state,self.owner,c.owner),warehouse=c.grain,meal=meal,staging=staged,
            other_promises=other,strategic_reserve_label=earmarked,breakdown=claims,available=free,
            above_strategic_label=max(0,free-earmarked))
        return self.stocks[key]

    def cost(self, leg):
        key=(leg['id'],leg['from'])
        if key not in self.costs:
            quote=self.game._quote([leg['from'],leg['to']],[leg])
            if 'winter' in self.row['supply']:
                days,weight,closed=winter_travel.checkpoint_forecast(self.game,self.state,quote)
            else:
                days,closed=leg['days'],None
                weight=march_supply.route_weight(quote,days,game=self.game,
                    version=march_supply.book_version(self.row['supply']))
            self.costs[key]=(days,weight,closed)
        return self.costs[key]

    def graph(self):
        if self.edges is not None:
            return self.edges
        edges={k:[] for k in self.state.cities}
        routes,_,prepare=self.game._python_route_graph(self.state,scoped=({},{}))
        for raw in routes:
            a,b=raw['from'],raw['to']
            if a not in edges or b not in edges:
                continue
            for u,v in ((a,b),(b,a)):
                leg,_=prepare(raw,u,v)
                if leg is not None:
                    edges[u].append(leg)
        self.edges=edges
        return edges

    def required(self, weight, funds):
        return max(0,ceil_div(self.units*weight-funds,self.divisor))

    def itinerary(self, quote):
        legs=[]
        for leg in quote['routes']:
            days,weight,blocked = self.cost(leg)
            legs.append(dict(origin=leg['from'],city=leg['to'],id=leg['id'],mode=leg['mode'],
                days=days,weight=weight,blocked=blocked,permitted=self.stock(leg['to'])['transit']))
        funds=self.funds
        stops=[]
        start=self.here
        weight=days=0
        for leg in legs:
            if leg['blocked'] or not leg['permitted']:
                return dict(path=quote['path'],legs=legs,stops=stops,payable=False,blocked=leg['id'])
            weight+=leg['weight']
            days+=leg['days']
            if leg['city']!=self.home and not self.stock(leg['city'])['own']:
                continue
            need=self.required(weight,funds)
            available=self.stock(start)['available']
            draw=min(need,available)
            stops.append(dict(origin=start,target=leg['city'],days=days,weight=weight,
                              total_rations=ceil_div(self.units*weight,self.divisor),
                              bag_at_start=funds//self.divisor,needed_refill=need,can_draw=draw,missing=need-draw))
            # Beyond an unpaid segment the original force is a counterfactual at
            # full strength. Label those later requirements as projections.
            funds=max(0,funds+draw*self.divisor-self.units*weight)
            start=leg['city']
            weight=days=0
        return dict(path=quote['path'],legs=legs,stops=stops,
                    payable=all(not s['missing'] for s in stops),blocked=None)

    def nearest(self, by):
        """Lowest time or grain from this physical node to a stocked lawful store."""
        queue=[(0,0,self.here,0,())]
        serial=count(1)
        seen=set()
        while queue:
            priority,secondary,here,_,path=heappop(queue)
            if here in seen:continue
            seen.add(here)
            if path and self.stock(here)['available']:
                days,weight=(priority,secondary) if by=='time' else (secondary,priority)
                return dict(city=here,path=[self.here,*[l['to'] for l in path]],days=days,
                            need=self.required(weight,self.credit),
                            missing=self.required(weight,self.funds+self.stock(self.here)['available']*self.divisor),
                            available=self.stock(here)['available'])
            for leg in self.graph()[here]:
                dest=leg['to']
                if dest in seen or not self.stock(dest)['transit']:continue
                days,weight,blocked=self.cost(leg)
                if blocked:continue
                a,b=(days,weight) if by=='time' else (weight,days)
                heappush(queue,(priority+a,secondary+b,dest,next(serial),(*path,leg)))
        return None

    def potentially_connected(self):
        """Prove disconnection with an upper bound. At every friendly depot grant
        the best possible rounding credit, and allow revisits. A negative answer
        also excludes all simple routes under the real credit and stock limits."""
        frontier = [(-self.funds, self.here)]
        best = {}
        while frontier:
            value, source = heappop(frontier)
            funds = -value
            if funds <= best.get(source, -1):
                continue
            best[source] = funds
            if source == self.home:
                return True
            ceiling = funds + self.stock(source)['available'] * self.divisor
            pending = [(0, source)]
            seen = set()
            while pending:
                used, city = heappop(pending)
                if city in seen:
                    continue
                seen.add(city)
                if city != source and self.stock(city)['own']:
                    carry = max(funds - used, self.divisor - 1)
                    if carry > best.get(city, -1):
                        heappush(frontier, (-carry, city))
                    continue
                for leg in self.graph()[city]:
                    target = leg['to']
                    if target in seen or not self.stock(target)['transit']:
                        continue
                    _, weight, blocked = self.cost(leg)
                    required = used + self.units * weight
                    if not blocked and required <= ceiling:
                        heappush(pending, (required, target))
        return False

    def affordable_route(self, *, limit=12000):
        """Search simple directed paths to the actual receiver. Resource labels
        settle at each own node. A limited search is explicitly inconclusive."""
        graph=self.graph()
        # Admissible remaining duration through the same rights and weather.
        reverse={k:[] for k in graph}
        for origin, edges in graph.items():
            for leg in edges:
                if self.stock(leg['to'])['transit']:
                    days,_,blocked=self.cost(leg)
                    if not blocked:
                        reverse[leg['to']].append((origin,days))
        distance={}
        queue=[(0,self.home)]
        while queue:
            days,city=heappop(queue)
            if city in distance:continue
            distance[city]=days
            for prev,n in reverse[city]:
                if prev not in distance:heappush(queue,(days+n,prev))
        if self.here not in distance:
            return None,'no_permitted_return_path',0
        serial=count()
        queue=[(distance[self.here],0,next(serial),self.here,self.funds,self.here,0,(),(self.here,))]
        checked=0
        while queue and checked<limit:
            _,elapsed,_,city,bank,depot,spent,legs,path=heappop(queue)
            checked+=1
            if city==self.home:
                q=self.game._quote(list(path),list(legs))
                assert self.itinerary(q)['payable']
                return q,'fully_funded_quote',checked
            available=self.stock(depot)['available']
            for leg in graph[city]:
                nxt=leg['to']
                if nxt in path or nxt not in distance or not self.stock(nxt)['transit']:continue
                days,weight,blocked=self.cost(leg)
                if blocked:continue
                used=spent+self.units*weight
                topup=max(0,ceil_div(used-bank,self.divisor))
                if topup>available:continue
                new_bank,new_depot,new_used=bank,depot,used
                if self.stock(nxt)['own']:
                    new_bank,new_depot,new_used=bank+topup*self.divisor-used,nxt,0
                arrive=elapsed+days
                heappush(queue,(arrive+distance[nxt],arrive,next(serial),nxt,new_bank,new_depot,
                                new_used,(*legs,leg),(*path,nxt)))
        if queue and self.potentially_connected():
            return None,'search_limit',checked
        return None,'no_funded_return_path',checked

    def compare(self, quote, *, detailed):
        primary=self.itinerary(quote)
        floor=self.stock(self.here)
        alternative=None
        checked=0
        if primary['payable']:
            reason='original_route_funded'
        else:
            alternative,reason,checked=self.affordable_route()
        data=dict(turn=self.state.turn,tick=(self.state.turn-1)*10,unit=self.row['id'],owner=self.owner,
                  source=self.here,destination=self.home,crew=list(self.row['officers']),
                  troops=sum(self.state.officers[i].troops for i in self.row['officers']),
                  bag=self.bag,credit=self.credit,divisor=self.divisor,primary=primary,
                  start_store=floor,reason=reason,labels=checked,
                  alternative=self.itinerary(alternative) if alternative else None)
        if detailed:
            data['nearest_by_days']=self.nearest('time')
            data['nearest_by_rations']=self.nearest('weight')
            exits=[]
            for leg in self.graph()[self.here]:
                days,weight,blocked=self.cost(leg)
                store=self.stock(leg['to'])
                exits.append(dict(target=leg['to'],route=leg['id'],mode=leg['mode'],days=days,
                                  minimum_grain=self.required(weight,self.credit),blocked=blocked,
                                  allowed=store['transit'],owner=store['owner'],available=store['available']))
            data['exits']=exits
            data['stores']={k:self.stock(k) for k in set(quote['path'])|set(
                alternative['path'] if alternative else [])|{e['target'] for e in exits}}
        return data,alternative
