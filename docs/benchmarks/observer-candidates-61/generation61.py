"""Count actual work within unmodified fresh-offer calls, separately from timing."""
import json
import sys
from collections import Counter, defaultdict
from contextlib import ExitStack
from functools import wraps
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'observer-enumeration'))
from enumeration import observe
from remake import (grain_dispatch, regional_procurement as market, granary_planning as grain,
                    transport_candidates, transport_demands, supply_batch, supply_sources, logistics)
from remake.campaign import Campaign


def run(path):
    rows = {}
    counts = Counter()
    distinct = defaultdict(set)
    objects = {}
    phase = None

    def keep(obj):
        objects[id(obj)] = obj
        return id(obj)

    command = Campaign.command
    @wraps(command)
    def advance(game, name, *a, **kw):
        if name == 'observe_turn':
            turn = game.state.turn
            counts.clear()
            distinct.clear()
            objects.clear()
        result = command(game, name, *a, **kw)
        if name == 'observe_turn':
            rows[turn] = dict(calls=dict(counts), unique={k:len(v) for k,v in distinct.items()})
        return result

    cls = transport_candidates.Pass
    generate = cls._city_routes
    @wraps(generate)
    def group(op, needs, plan, *, sources=None):
        nonlocal phase
        phase = keep(plan)
        try:
            counts['groups'] += 1
            subset = sources if sources is not None else plan.budgets
            counts['source_visits'] += len(subset)
            distinct['requested_sources'].update((phase,k) for k in subset)
            counts['pairs'] += len(subset)*len(needs)
            for v in generate(op,needs,plan,sources=sources):
                counts['offered_'+v.channel] += 1
                yield v
            for (k,t), reasons in (op.lane_reasons or {}).items():
                counts['lane_records'] += 1
                counts['rejections'] += sum(reasons.values())
        finally:
            phase = None

    def watch(obj, name, metric, key=None, after=None):
        original = getattr(obj, name)
        @wraps(original)
        def measured(*a, **kw):
            result = original(*a, **kw)
            if phase is not None:
                counts[metric] += 1
                if key:
                    distinct[metric].add(key(*a, **kw))
                if after:
                    after(result,*a,**kw)
            return result
        stack.enter_context(patch.object(obj, name, measured))

    def donors(result, game, state, plan, **kw):
        groups, failed = result
        counts['donor_checks'] += sum(map(len,groups.values()))+len(failed)

    def outcome(value, *a, **kw):
        if value[1]:
            counts[value[1]] += 1
        else:
            counts['market_sources_eligible'] += 1
            if value[0][3] == 0:
                counts['market_no_ration_stock'] += 1

    def issued(value, op, demand, plan, raw, *a, **kw):
        if value is not None:
            counts['ordinary_constructed'] += 1
            counts['ordinary_empty'] += int(value.net==0 and not value.gold)

    with ExitStack() as stack:
        stack.enter_context(patch.object(Campaign, 'command', advance))
        stack.enter_context(patch.object(cls,'_city_routes', group))
        watch(grain_dispatch, '_donors', 'donor_passes', after=donors)
        watch(grain.Network,'_donor','granary_sources',lambda obj,k,*a,**kw:(phase,k))
        watch(grain.Network,'_eligible','granary_exclusions',lambda obj,c,*a,**kw:(phase,c.id))
        watch(market.Planner,'_source_offer','market_sources',lambda obj,c,*a,**kw:(phase,c.id),outcome)
        watch(market,'_entity','market_escorts',lambda g,s,o,c,*a,**kw:(phase,c.id))
        watch(supply_sources.SupplySources,'pick','crew_selection',lambda obj,g,s,c,*a,**kw:(phase,c.id))
        watch(logistics,'_eligible','eligibility',lambda g,s,c,*a,**kw:(phase,c.id))
        watch(cls,'_ordinary','ordinary',after=issued)
        watch(cls,'_market_route','market_candidate')
        watch(cls,'_granary_quote','granary_candidate')
        watch(cls,'_usable','usable')
        watch(supply_batch.RouteBatch,'choices','choices',lambda b,c,t,p,q:(keep(q),c.id,t.id))
        watch(logistics,'_safe_options','rank_routes',
              lambda g,s,c,t,p,*,quotes=None:(keep(quotes),c.id,t.id,p['allow_sea'],p['allow_special']))
        watch(transport_demands.Demand,'after','after',lambda d,t:(keep(d),t))
        watch(cls,'_arrival','arrival',lambda op,n:(keep(op),n))
        watch(supply_batch.RouteBatch,'trip','trip',
              lambda b,o,r,ids,*,strict:(keep(o),keep(r),tuple(ids),strict))
        watch(market,'_meal','meal',lambda g,s,r,i,*,offset=0,batch=None:(keep(r),i,s.officers[i].troops,offset))
        results = observe(path)
    return [dict(turn=r['turn'],save=r['save'],rng=r['rng'],**rows[r['turn']]) for r in results]


if __name__ == '__main__':
    assert __debug__
    print(json.dumps(run(Path(sys.argv[1])),indent=2))
