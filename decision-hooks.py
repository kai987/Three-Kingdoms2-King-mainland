"""Attribute the strategic AI wall time to mutually exclusive decision groups."""
from functools import wraps
from time import perf_counter

from remake import campaign, strategic_ai
from remake import domestic, faction_economy, transport_coordination
from remake import logistics, regional_market, route_safety, winter_strategy
from remake import transport_infrastructure, escort_planning, historical_campaigns


def install_decision_hooks(totals):
    children_elapsed = []


    def _decision(obj, name, label, root=False):
        original = getattr(obj, name)
        @wraps(original)
        def timed(*args, **kwargs):
            if not root and not children_elapsed:
                return original(*args, **kwargs)
            start = perf_counter()
            children_elapsed.append(0)
            try:
                return original(*args, **kwargs)
            finally:
                elapsed = perf_counter() - start
                children = children_elapsed.pop()
                totals[label] += (elapsed - children) * 1000
                if children_elapsed:
                    children_elapsed[-1] += elapsed
        setattr(obj, name, timed)


    from remake import ai_core, browser_runtime, view_transport
    from remake.session import CampaignSession
    _decision(browser_runtime.BrowserRuntime, 'dispatch_json', 'workerOther', root=True)
    _decision(browser_runtime, '_encode', 'wire')
    _decision(view_transport.ViewTransport, 'pack', 'wire')
    _decision(campaign.Campaign, 'command', 'gameOther')
    _decision(campaign.Campaign, '_arrivals', 'arrivals')
    _decision(campaign.Campaign, 'validate', 'check')
    _decision(campaign.Campaign, '_complete_turn', 'calendar')
    _decision(campaign.Campaign, 'view', 'prepareView')
    _decision(CampaignSession, '_decorate_view', 'prepareView')
    _decision(ai_core, 'routes', 'findRoutes')
    _decision(campaign.Campaign, '_travel_path', 'findRoutes')
    _decision(strategic_ai, 'run', 'aiOther', root=True)
    for obj, label, names in [
        (strategic_ai, 'aiDiplomacy', ['_open_ai_queue']),
        (strategic_ai.StrategicAI, 'aiOffense', ['plan', 'leading_attack', 'depart', 'issue_attack']),
        (historical_campaigns, 'aiOffense', ['dispatch_frontier_sorties']),
        (strategic_ai.StrategicAI, 'aiReinforce', ['reinforce', 'support_frontline', 'support_endgame']),
        (strategic_ai.StrategicAI, 'aiEconomy', ['grain_outlook', 'economy_plan', 'record_pressure']),
        (faction_economy, 'aiEconomy', ['plan']),
        (domestic, 'aiDomestic', ['prepare_ai', 'finish_faction_turn']),
        (domestic, 'aiPersonnel', ['faction_personnel_targets', '_personnel', '_hire_staff', 'persuade_frontline']),
        (strategic_ai.StrategicAI, 'aiPersonnel', ['personnel_or_recruit']),
        (domestic, 'aiTransport', ['prioritize_grain']),
        (transport_coordination, 'aiTransport', ['run']),
        (logistics, 'aiTransport', ['auto_dispatch_city', 'dispatch_ai_supply', 'dispatch_attack_grain']),
        (regional_market, 'aiTransport', ['automatic_trade']),
        (escort_planning, 'aiTransport', ['prepare']),
        (route_safety, 'aiTransport', ['open_ai']),
        (winter_strategy, 'aiTransport', ['prepare']),
        (transport_infrastructure, 'aiTransport', ['consider_ai']),
        (strategic_ai.StrategicAI, 'aiDomestic', ['prepare']),
        (campaign.Campaign, 'aiSettlement', ['_reconcile_factions']),
    ]:
        for name in names:
            _decision(obj, name, label)
