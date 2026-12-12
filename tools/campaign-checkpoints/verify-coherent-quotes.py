"""Replay a live fresh-lane group and fingerprint its input and ordered results."""
import argparse
from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
from unittest.mock import patch

from remake import logistics_rules, transport_candidates, winter_forecast, winter_travel
from remake.campaign import digest

spec = importlib.util.spec_from_file_location("planning_receipts",Path(__file__).with_name("verify-recovery-planning.py"))
receipts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(receipts)


def audit(path, turns, shadow, *, cargo_trials=False):
    counter = Counter()
    batches = []
    searches = []
    cls = transport_candidates.Pass
    original = cls._city_routes
    def traced(operation, demands, plan, **kwargs):
        state = operation.state
        before = (state.rng.state, state.rng.draws)
        current = digest(operation.game.to_dict(state))
        offers = []
        for offer in original(operation, demands, plan, **kwargs):
            offers.append(receipts.ordered(offer))
            yield offer
        if before != (state.rng.state,state.rng.draws):
            raise AssertionError("Fresh supply quotes consumed gameplay RNG")
        batches.append(dict(state=current, sources=sorted(kwargs.get('sources') or ()),
                            targets=[d.key for d in demands], offers=len(offers), fields=digest(offers),
                            failures=digest(receipts.ordered(operation.failures)),
                            lane_failures=digest(receipts.ordered(operation.lane_reasons))))

    with ExitStack() as hooks:
        hooks.enter_context(patch.object(cls,'_city_routes',traced))
        if cargo_trials:
            minimum = logistics_rules.minimum_shipment
            def record_search(need, room, delivered):
                trials = []
                def evaluate(load):
                    net = delivered(load)
                    trials.append((load, net))
                    return net
                result = minimum(need, room, evaluate)
                searches.append(dict(need=need,room=room,trials=trials,result=result))
                return result
            hooks.enter_context(patch.object(logistics_rules,'minimum_shipment',record_search))
        if shadow:
            from remake import supply_itinerary
            estimate = winter_forecast.estimate
            checkpoints = winter_travel.checkpoint_forecast
            def check_estimate(game,state,route,**args):
                result = estimate(game,state,route,**args)
                if supply_itinerary._active.get() is not None:
                    reference = winter_forecast._estimate_uncached(game,state,route,**args)
                    if list(result.items()) != list(reference.items()):
                        raise AssertionError((route['path'],args,result,reference))
                    counter['seasonal_checked'] += 1
                return result
            def check_meal(game,state,route,*,position=0,stop=None):
                result = checkpoints(game,state,route,position=position,stop=stop)
                if supply_itinerary._active.get() is not None:
                    if result != winter_travel._checkpoint_cost(game,state,route,position,stop):
                        raise AssertionError((route['path'],position,stop,result))
                    counter['published_checked'] += 1
                return result
            hooks.enter_context(patch.object(winter_forecast,'estimate',check_estimate))
            hooks.enter_context(patch.object(winter_travel,'checkpoint_forecast',check_meal))
        outcome=receipts.page_receipts(path,turns)
    if cargo_trials:
        outcome['shipment_searches'] = searches
    return dict(checkpoint=sha256(path.read_bytes()).hexdigest(), batches=batches, shadow=counter, **outcome)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('save',type=Path)
    parser.add_argument('--turns',type=int,default=1)
    parser.add_argument('--shadow',action='store_true',help='Compare every physical quote in active prototype batches')
    parser.add_argument('--cargo-trials',action='store_true',help='Record each actual gross load and delivered amount')
    args=parser.parse_args()
    print(json.dumps(audit(args.save,args.turns,args.shadow,cargo_trials=args.cargo_trials),ensure_ascii=False,separators=(',',':')))
