"""Replay with read-only planning reconstruction after each real recovery operation."""
import argparse
from collections import Counter
from dataclasses import fields, is_dataclass
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
from unittest.mock import patch

from remake import faction_economy, strategic_granary, supply_sources
from remake import army_relief, convoy_relief, transport_candidates
from contextlib import ExitStack

spec = importlib.util.spec_from_file_location("offer_replay",Path(__file__).with_name("compare_supply_offers.py"))
replay = importlib.util.module_from_spec(spec)
spec.loader.exec_module(replay)


def ordered(value):
    if isinstance(value, (army_relief.Planner, convoy_relief.Planner)):
        # Live command callback, alongside its separately captured quote and budget.
        return (type(value).__module__, type(value).__qualname__)
    if isinstance(value, dict):
        return tuple((k, ordered(v)) for k,v in value.items())
    if is_dataclass(value):
        return tuple(ordered(getattr(value,f.name)) for f in fields(value))
    if isinstance(value,(tuple,list)):
        return tuple(ordered(v) for v in value)
    return value


def page_receipts(path, turns):
    """Capture quotes before truncation and failure maps in their actual insertion order."""
    pages = []
    cls = transport_candidates.Pass
    build = cls.build
    active = []

    def capture(stream):
        def record(instance, *args, **kwargs):
            for row in stream(instance, *args, **kwargs):
                active[-1].append(ordered(row))
                yield row
        return record

    def digest(value):
        return sha256(json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()

    def observed(instance, *args, **kwargs):
        active.append([])
        try:
            choices = build(instance, *args, **kwargs)
            pages.append(dict(owner=instance.owner, turn=instance.state.turn,
                              offers=len(active[-1]), ordered_offers=digest(active[-1]),
                              alternatives=digest(ordered(choices)),
                              failures=digest(ordered(instance.failures))))
            return choices
        finally:
            active.pop()

    with ExitStack() as hooks:
        hooks.enter_context(patch.object(cls, 'build', observed))
        for name in ('_city_offer_page', '_relief', '_transshipment'):
            hooks.enter_context(patch.object(cls, name, capture(getattr(cls, name))))
        receipts = replay.replay(path, turns)
    return dict(pages=pages, receipts=receipts)


def audit(path, turns):
    from remake.recovery_planning import RecoveryPlanning
    counts = Counter()
    stages = []
    replan = RecoveryPlanning.replan
    change = RecoveryPlanning.after_order
    def update(context, row, success):
        change(context,row,success)
        counts[f"{row.channel}.{'paid' if success else 'failed'}"] += 1
        counts["fallbacks"] += context.previous is None
    def compare(context):
        state, game = context.state, context.game
        previous = context.previous
        rng = state.rng.state, state.rng.draws
        result = replan(context)
        check = faction_economy.plan(game,state,context.owner,coordinated=True,granary=strategic_granary.enabled(state))
        for key in ('owner','active_away','commitments','budgets','cities'):
            actual, expected = getattr(result,key), getattr(check,key)
            if ordered(actual) != ordered(expected):
                if isinstance(actual,dict):
                    for city in expected:
                        if ordered(actual.get(city)) != ordered(expected[city]):
                            raise AssertionError((state.turn,context.owner,key,city,actual.get(city),expected[city]))
                raise AssertionError((state.turn,context.owner,key))
        fresh = supply_sources.SupplySources(game,state,context.owner)
        sources = context.sources()
        if (list(sources.cities)!=list(fresh.cities) or any(getattr(sources,k)!=getattr(fresh,k)
                for k in ('activity','posts','absent_troops','absent_officers','assigned'))):
            raise AssertionError((state.turn,context.owner,'source eligibility'))
        if rng != (state.rng.state,state.rng.draws):
            raise AssertionError('Planning consumed RNG')
        reused = sum(previous is not None and result.budgets[k] is previous.budgets[k] for k in result.budgets)
        stages.append(dict(turn=state.turn,owner=context.owner,cities=len(result.cities),reused=reused,
                           indexed_convoy_refs=sum(map(len,context.by_city.values())),away=len(context.away)))
        return result
    with patch.object(RecoveryPlanning,'after_order',update),patch.object(RecoveryPlanning,'replan',compare):
        receipt = page_receipts(path,turns)
    return dict(input_sha256=sha256(path.read_bytes()).hexdigest(),counts=counts,stages=stages,receipts=receipt)

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('save',type=Path,nargs='+')
    parser.add_argument('--turns',type=int,default=1)
    parser.add_argument('--shadow', action='store_true', help='Requires the archived prototype applied')
    args=parser.parse_args()
    for path in args.save:
        print(json.dumps((audit if args.shadow else page_receipts)(path,args.turns)),flush=True)
