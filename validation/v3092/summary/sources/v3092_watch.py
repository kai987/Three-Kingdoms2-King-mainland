"""Observe committed events and exercise only a real, paid return option on a replay."""
from copy import deepcopy
from unittest.mock import patch

from remake import army_relief, logistics_strategy, march_supply, route_observation, winter_travel
from remake.campaign import digest
from v3092_quotes import ReturnQuotes


class ReturnWatch:
    def __init__(self, game, policy, *, case=None, selected_order=None):
        self.game, self.policy, self.case = game,policy,case
        self.quotes, self.changes, self.events = [],[],[]
        self.actor=None
        self.selected_order=selected_order
        self.transition=None
        self.tested=False

    def event(self,event,values):
        if event=='city_meal_settled':
            self.events.append(dict(event='city',turn=self.turn,**values))
        elif event=='road_march_transition':
            if not self.case or values['unit_id']==self.case['id']:
                self.events.append(dict(event='movement',turn=self.turn,eta=self.transition['arrival_turn'],
                    reason=self.transition['reason'],**deepcopy(values)))
        elif event=='unit_meal_settled' and values['unit_kind']=='march':
            s,unit,journey,tracker=self.actor
            pos=tracker[0]
            tracker[0]=winter_travel.work(journey['supply'])
            status=values['unit_status']
            if self.case and unit['id']!=self.case['id']: return
            if status not in ('returning','waiting') and not self.case:return
            city=values['current_city']
            place=next((leg['to'] for end,leg in tracker[1] if end>pos),None)
            self.events.append(dict(event='ration',turn=self.turn,physical_from_work=pos,
                physical_to_work=tracker[0],next_physical_city=place,node_owner=s.cities[city].owner if city else None,
                node_grain=s.cities[city].grain if city else None,
                journey_start=journey['departure_turn'],**deepcopy(values)))

    def install(self, stack):
        game=self.game
        advance=march_supply.advance_unit
        retreat=game._execute_supply_retreat

        original_transition=route_observation.march
        def transition(state,row,*args,**kwargs):
            prev,self.transition=self.transition,row
            try:return original_transition(state,row,*args,**kwargs)
            finally:self.transition=prev

        def advance_meals(state_game,state,unit,journey,*a,**kw):
            if kw.get('unit_kind','march')!='march':
                return advance(state_game,state,unit,journey,*a,**kw)
            prev=self.actor
            ends=[]
            end=0
            for leg in journey['quote']['routes']:
                end+=leg['days']*winter_travel.QUANTA
                ends.append((end,leg))
            self.actor=(state,unit,journey,[winter_travel.work(journey['supply']),ends])
            try:return advance(state_game,state,unit,journey,*a,**kw)
            finally:self.actor=prev

        def choose(state,row,here,destination,quote,reason):
            if not quote['days'] or (self.case and (row['id'],state.turn)!=(self.case['id'],self.case['decision'])):
                return retreat(state,row,here,destination,quote,reason)
            if self.selected_order and (state.turn,row['id'])!=self.selected_order:
                return retreat(state,row,here,destination,quote,reason)
            if self.policy!='all-routes' and not self.case and (self.changes or self.tested):
                return retreat(state,row,here,destination,quote,reason)
            known=ReturnQuotes(game,state,row,here,destination)
            world=game.to_dict(state)
            before=digest(world)
            observation,alternative=known.compare(quote,detailed=bool(self.case))
            assert digest(game.to_dict(state))==before
            first=observation['primary']['stops'][:1]
            load=0
            selected=quote
            if self.policy=='refill' and first:
                load=first[0]['can_draw']
            elif self.policy in ('route','route-only','primary-load','all-routes') and alternative and alternative['routes']!=quote['routes']:
                self.tested=True
                if self.policy=='primary-load' and first:
                    load=first[0]['can_draw']
                elif self.policy!='primary-load':
                    selected=alternative
                    if self.policy=='route':
                        load=observation['alternative']['stops'][0]['can_draw']
            observation.update(world=before,rng=world['rng'],old_reason=reason,
                chosen=selected['path'],start_debit=load,
                original_eta=state.turn+winter_travel.quote_turns(game,state,quote))
            self.quotes.append(observation)
            outcome=retreat(state,row,here,destination,selected,reason)
            if outcome=='return_started':
                source=state.cities[here]
                initial=row['supply']['remaining']
                warehouse=source.grain
                if load:
                    assert source.owner==row['owner'] and load<=known.stock(here)['available']
                    source.grain-=load
                    march_supply.receive(row['supply'],load,'city',here,state.turn)
                    assert (warehouse-source.grain,row['supply']['remaining']-initial)==(load,load)
                if load or selected is not quote:
                    self.changes.append(dict(turn=state.turn,unit=row['id'],crew=list(row['officers']),
                        source=here,destination=destination,world=before,load=load,warehouse_before=warehouse,
                        warehouse_after=source.grain,bag_before=initial,bag_after=row['supply']['remaining'],
                        path=selected['path'],eta=row['arrival_turn'],original_eta=observation['original_eta']))
                if self.case:
                    windows=army_relief.windows(state,row,game=game)
                    observation.update(relief_windows=[vars(w) for w in windows],
                        actual_inbound_relief=[dict(id=r['id'],source=r['source'],cargo=deepcopy(r['cargo']))
                            for r in state.extension['logistics']['convoys'] if r.get('target_march')==row['id']])
            return outcome

        stack.enter_context(logistics_strategy.observing(self.event))
        stack.enter_context(patch.object(route_observation,'march',transition))
        stack.enter_context(patch.object(march_supply,'advance_unit',advance_meals))
        stack.enter_context(patch.object(game,'_execute_supply_retreat',choose))
