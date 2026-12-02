"""A bounded same-opening test of one paid purchase at an observable staging source."""
from unittest.mock import patch

from remake import command_books, faction_economy, strategic_granary
from remake import transport_candidates, transport_coordination as scheduler
from remake.campaign import digest
from v3091_quotes import city_facts, demand_for


def install(stack, game, ledger, receipts):
    sources = {}
    recent = set()
    phase_run = scheduler.run
    queue = game._queue_march
    def observe_queue(state, origin, target, ids, kind, mode='fastest', **kwargs):
        result = queue(state,origin,target,ids,kind,mode,**kwargs)
        if kind=='transfer' and ledger.purpose in ('offensive_staging','front_reinforcement','strategic_reinforcement'):
            sources[origin.id] = (state.turn,origin.owner)
        return result

    def run(game,state,owner,phase):
        period = (state.turn,owner)
        if phase=='urgent' and period not in recent and not receipts:
            recent.add(period)
            # A previously paid reinforcement is public; it does not approve its successor.
            keys=sorted(k for k,(turn,faction) in sources.items() if faction==owner and 0<state.turn-turn<=3
                        and state.cities[k].owner==owner)
            if keys and command_books.remaining(state,owner)>scheduler._reserved_books(state,owner):
                plan=faction_economy.plan(game,state,owner,granary=strategic_granary.enabled(state),coordinated=True)
                assigned={i for o in state.extension['ai_strategy'].get(owner,{}).get('orders',())
                          if o['march_id'] is None and o['departure_turn']>=state.turn for i in o['officers']}
                op=transport_candidates.Pass(game,state,owner,efficient=True,features=state.extension[scheduler.POOL]['features'])
                for key in keys:
                    city=state.cities[key]
                    facts=city_facts(game,state,plan,key)
                    demand=demand_for(state,key,facts)
                    if not demand:
                        continue
                    offer=op._market(demand,plan,assigned)
                    if not offer:
                        continue
                    entry=dict(key=key,turn=state.turn,owner=owner,last_approved_turn=sources[key][0],
                               world=digest(game.to_dict(state)),offer=scheduler._row_view(offer),budget=facts)
                    gold,stock,books=city.gold,city.grain,command_books.remaining(state,owner)
                    scheduler._commit(game,state,offer)
                    entry.update(gold_paid=gold-city.gold,received=city.grain-stock,
                                 books_paid=books-command_books.remaining(state,owner))
                    assert entry['received']==offer.net and entry['books_paid']==offer.command_books
                    receipts.append(entry)
                    break
        return phase_run(game,state,owner,phase)
    stack.enter_context(patch.object(game,'_queue_march',observe_queue))
    stack.enter_context(patch.object(scheduler,'run',run))
