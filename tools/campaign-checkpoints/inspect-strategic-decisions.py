"""Read-only native replay of July decision boundaries. Never use for turn timing."""
import argparse
from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys
from unittest.mock import patch

from remake import army_ration_budget, command_books, equipment, facilities, faction_economy, strategic_ai, winter_travel
from remake.campaign import digest
from remake.session import CampaignSession

spec=importlib.util.spec_from_file_location('offers',Path(__file__).with_name('compare_supply_offers.py'))
offers=importlib.util.module_from_spec(spec)
spec.loader.exec_module(offers)


def components(game, state):
    raw = game.to_dict(state)
    values = {key:val for key,val in raw.items() if key not in ('cities','officers','extension')}
    values.update({'ext.'+k:v for k,v in raw['extension'].items()})
    for key,val in raw['cities'].items():
        values['city.'+key]=val
    for key,val in raw['officers'].items():
        values['person.'+str(key)]=val
    balances={key:{field:v.get(field) for field in ('owner','gold','grain','reserves','population','land','industry')}
              for key,v in raw['cities'].items()}
    return {k:digest(v) for k,v in values.items()}, balances


def replay(path):
    previous, inventory, equipment_rows, quotes = {}, [], [], []
    counts=Counter()
    cache_events=[]
    class OwnerPlans(dict):
        def pop(self, owner, *args):
            site=sys._getframe(1)
            self.invalidations[owner]=dict(site=site.f_code.co_qualname,line=site.f_lineno,had_value=owner in self)
            cache_events.append(dict(owner=owner,**self.invalidations[owner]))
            return super().pop(owner,*args)
    initialize=strategic_ai.StrategicAI.__init__
    def init(ai,*args,**kwargs):
        initialize(ai,*args,**kwargs)
        ai.economy_plans=OwnerPlans(ai.economy_plans)
        ai.economy_plans.invalidations={}

    command=CampaignSession.command
    observing_turn=False
    def run_command(session,kind,payload,revision):
        nonlocal observing_turn
        observing_turn=kind=='observe_turn'
        try:
            return command(session,kind,payload,revision)
        finally:
            observing_turn=False

    plan=faction_economy.plan
    def observe_plan(game,state,owner,**kwargs):
        if not observing_turn:
            return plan(game,state,owner,**kwargs)
        action=sys._getframe(1)
        ancestry=[]
        frame=action
        while frame and len(ancestry)<9:
            ancestry.append(frame.f_globals.get('__name__','')+'.'+frame.f_code.co_qualname)
            frame=frame.f_back
        options=dict(granary=kwargs.get('granary',False),coordinated=kwargs.get('coordinated',False),
                     except_order=kwargs.get('except_order'),
                     supplied_stationed=kwargs.get('stationed') is not None,
                     supplied_incomes=kwargs.get('incomes') is not None,
                     supplied_base=kwargs.get('base') is not None)
        options['turns']=kwargs.get('turns',faction_economy.HORIZON)
        signature=(owner,tuple(options.values()))
        now,balances=components(game,state)
        old_index,old,old_balances=previous.get(signature,(None,{},{}))
        balance_changes={city:{field:[old_balances[city].get(field),value] for field,value in current.items()
                               if old_balances[city].get(field)!=value}
                         for city,current in balances.items() if city in old_balances and old_balances[city]!=current}
        changed=[k for k in now.keys() | old.keys() if now.get(k)!=old.get(k)] if old else []
        present={k:len(v) for k,v in kwargs.items() if k in (
            'stationed','incomes','base','forecast_memo','budget_memo','roster_memo','economy_memo') and v is not None}
        start=state.rng.state,state.rng.draws
        row=dict(index=len(inventory)+1,owner=owner,caller=ancestry[0],stack=ancestry,phase=state.phase,
                 options=options,input_sizes=present,previous_comparable=old_index,changed=sorted(changed))
        row['wallet_and_development_changes']=balance_changes
        site=action.f_code.co_qualname
        if site=='StrategicAI.economy_plan':
            cache=action.f_locals['self'].economy_plans
            row['invalidation']=cache.invalidations.get(owner,'first plan for this planner and owner')
        elif site=='_run_recovery':
            row['phase_name']=action.f_locals['phase']
            row['completed_in_phase']=action.f_locals['work']['committed']
            row['invalidation']='next live recovery decision' if row['completed_in_phase'] else 'new recovery phase'
        elif site=='allied_stocks':
            row['invalidation']='check available donor funds in the current request'
        elif site=='aid_cities':
            row['invalidation']='live request validation' if action.f_back.f_code.co_name=='execute' else 'construct request list'
        elif site=='finish_faction_turn':
            row['invalidation']='post-followup faction administration'
        elif site.endswith('.rebuild'):
            row['invalidation']='rebuild after accepted aid or on missing supplied plan'
        else:
            row['invalidation']='materialize writable browser view records'
        row['consumes']={'allied_stocks':'budget fields, including the forecast-derived export floor',
                         'aid_cities':'forecasts and budget threat for shortage ordering',
                         'StrategicAI.economy_plan':'complete plan retained by owner',
                         '_run_recovery':'complete plan for demand discovery and order evaluation',
                         'finish_faction_turn':'complete plan for outlook and domestic actions',
                         'CampaignSession._campaign_view':'summary, recovery, forecasts and writable budgets'
                         }.get(site,'complete plan for relief, reserves and outlook')
        inventory.append(row)
        previous[signature]=(row['index'],now,balances)
        v=plan(game,state,owner,**kwargs)
        assert start==(state.rng.state,state.rng.draws)
        return v

    owned=equipment.owned_for
    def observe_owned(game,state,ident):
        frame=sys._getframe(1)
        rows=owned(game,state,ident)
        if frame.f_code.co_name=='auto_turn':
            f=frame.f_locals
            equipment_rows.append(dict(owner=f['owner'],city=f['key'],actor=f['actor'],target=ident,slot=f['slot'],
               reserve_items=[(r['slot'],r['id']) for r in rows], eligible=[r['id'] for r in rows
                   if r['slot']==f['slot'] and f['effect'](r)>f['old_effect']]))
        return rows
    provisioned=strategic_ai.StrategicAI.provisioned
    item_actions=[]
    def item_command(method):
        def record(game,state,payload,owner):
            if sys._getframe(1).f_code is not facilities.auto_turn.__code__:
                return method(game,state,payload,owner)
            city=state.cities[payload['city']]
            def balance():
                return [city.gold,city.grain,command_books.remaining(state,owner)]
            before=balance()
            result=method(game,state,payload,owner)
            item_actions.append(dict(selection_call=len(equipment_rows),owner=owner,command=method.__name__,
                                     payload=payload.copy(),before=before,after=balance(),result=result))
            return result
        return record

    sites=Counter()
    forecast_peak=Counter()
    seen_games={}
    stack=[]
    def provision(ai,city,ids,quote):
        frame=sys._getframe(1)
        key=None if not quote else digest(quote)
        seen_games[id(ai.game)]=ai.game
        stack.append(frame.f_code.co_qualname)
        try:
            result=provisioned(ai,city,ids,quote)
        finally:
            stack.pop()
        quotes.append([frame.f_code.co_qualname,city.id,tuple(ids),key,result,len(quote['routes']) if quote else 0])
        return result
    segment=army_ration_budget.segment
    def band(game,state,quote,owner,**kwargs):
        if stack:
            window=winter_travel._quote_window.get()
            sites[stack[-1]+('/open' if window else '/unscoped')]+=1
            if window:
                forecast_peak['active_direction_objects']=max(forecast_peak['active_direction_objects'],len(window[2]))
                forecast_peak['phase_shapes']=max(forecast_peak['phase_shapes'],len(window[3]))
        return segment(game,state,quote,owner,**kwargs)
    with ExitStack() as hooks:
        hooks.enter_context(patch.object(CampaignSession,'command',run_command))
        hooks.enter_context(patch.object(strategic_ai.StrategicAI,'__init__',init))
        hooks.enter_context(patch.object(army_ration_budget,'segment',band))
        hooks.enter_context(patch.object(faction_economy,'plan',observe_plan))
        hooks.enter_context(patch.object(equipment,'owned_for',observe_owned))
        hooks.enter_context(patch.object(equipment,'equip_owned',item_command(equipment.equip_owned)))
        hooks.enter_context(patch.object(facilities,'buy',item_command(facilities.buy)))
        hooks.enter_context(patch.object(strategic_ai.StrategicAI,'provisioned',provision))
        for mod,name in [(equipment,'combat_stats'),(equipment,'replace')]:
            original=getattr(mod,name)
            def counted(*args,_fn=original,_name=name,**kw):
                caller=sys._getframe(1)
                if caller.f_code is owned.__code__ and caller.f_back.f_code is observe_owned.__code__:
                    if caller.f_back.f_back.f_code.co_name=='auto_turn':
                        counts[_name]+=1
                return _fn(*args,**kw)
            hooks.enter_context(patch.object(mod,name,counted))
        receipt=offers.replay(path,1)
    lifetime=dict(peaks_at_segment_queries=forecast_peak,open_window_after_turn=winter_travel._quote_window.get() is not None,
                  open_strategy_graphs_after_turn=sum(hasattr(game,'_ai_routes') for game in seen_games.values()))
    return dict(input=sha256(path.read_bytes()).hexdigest(), receipt=receipt, plans=inventory,
                equipment=equipment_rows, equipment_commands=item_actions, owner_plan_invalidations=cache_events, owned_preview_calls=counts, segment_window_calls=sites, lifetime=lifetime, provision=quotes)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('save',type=Path)
    print(json.dumps(replay(parser.parse_args().save),ensure_ascii=False,separators=(',',':')))
