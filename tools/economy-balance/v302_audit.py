"""Observe committed city postings at the actual resource write boundary.

Installed only inside the observer worker. A snapshot checks the postings;
stock differences are never used to fabricate transactions or transport costs.
"""
from collections import Counter
from contextlib import contextmanager
import sys
from unittest.mock import patch

from remake.campaign import City


RESOURCES = ('grain', 'gold')
CATEGORIES = {
    ('campaign', '_monthly_calendar'): 'regular_income',
    ('campaign', '_open_dated_cities'): 'city_founding_transfer',
    ('campaign', '_recruit'): 'recruitment',
    ('domestic', 'month_rollover'): 'civil_bonus',
    ('facilities', 'settle_harvest'): 'harvest_bonus',
    ('city_economy', 'settle_turn_grain'): 'city_consumption',
    ('payroll', '_settle_city'): 'payroll',
    ('logistics', 'dispatch'): 'convoy_load',
    ('logistics', '_unload'): 'convoy_delivery',
    ('logistics', '_dock'): 'convoy_receipt',
    ('logistics', '_begin_journey'): 'convoy_ration_transfer',
    ('transport_emergency', '_take_local'): 'convoy_emergency_refill',
    ('march_supply', 'resupply'): 'march_ration_transfer',
    ('city_development', 'develop'): 'city_development',
    ('strategic_ai', 'personnel_or_recruit'): 'recruitment',
    ('city_economy', 'frontier_maintenance'): 'outpost_maintenance',
    ('facilities', '_execute_trade'): 'market_exchange',
    ('battle_services', 'execute'): 'battle_services',
    ('transport_infrastructure', '_dispatch'): 'wharf_load',
    ('transport_infrastructure', '_deliver'): 'wharf_delivery',
    ('transport_infrastructure', '_finish'): 'wharf_return',
}


def _totals(state):
    return {(key, resource): getattr(city, resource)
            for key, city in state.cities.items() for resource in RESOURCES} if state else {}


class Audit:
    def __init__(self, writes, *, channels=False, ordered=False, stamp=None):
        self.writes = writes
        self.stamp = stamp
        self.channels = channels
        self.ordered = ordered
        self.posting_sequence = self.command_sequence = 0
        self.non_accounts = Counter()
        self.summary = Counter()
        self.errors = 0
        self.writes_seen = self.writes_verified = 0
        self.pending = None

    @contextmanager
    def install(self):
        original = City.__setattr__
        observed = self

        def observe(city, field, value):
            watch = observed.pending
            if watch is not None and field in (*RESOURCES, 'owner'):
                previous = getattr(city, field, 0 if field in RESOURCES else None)
                if previous != value:
                    frame = sys._getframe(1)
                    module = frame.f_globals.get('__name__', '').rsplit('.', 1)[-1]
                    function = frame.f_code.co_name
                    creating = function == '__init__'
                    if creating:
                        parent = frame.f_back
                        if parent:
                            module = parent.f_globals.get('__name__', '').rsplit('.', 1)[-1]
                            function = parent.f_code.co_name
                    category = CATEGORIES.get((module, function), f'{module}.{function}')
                    if module == 'facilities' and ('trade' in function or 'transaction' in function):
                        category = 'market_exchange'
                    extra = {}
                    if observed.channels and field == 'grain' and value > previous:
                        if module == 'facilities' and function == '_settle_grain_trade':
                            extra['supply_channel'] = 'local_market'
                        elif module == 'logistics' and function in ('_unload', '_dock'):
                            convoy = frame.f_locals['row']
                            extra['supply_channel'] = ('regional_market' if 'regional' in convoy else
                                'strategic_granary' if 'strategic' in convoy else 'ordinary_transport')
                            extra['convoy_id'] = convoy['id']
                        else:
                            extra['supply_channel'] = ('production' if category in
                                ('regular_income', 'harvest_bonus', 'civil_bonus') else 'other_credit')
                    if observed.ordered:
                        # Capture the candidate calendar at the resource write.
                        # Some helpers only have a city; their enclosing phase
                        # supplies the state, otherwise use the command stamp.
                        while frame is not None and 'state' not in frame.f_locals:
                            frame = frame.f_back
                        if frame is not None:
                            local = frame.f_locals
                            state = local['state']
                            if state is not None and hasattr(state,'cities'):
                                # Route quotations assign a hypothetical owner
                                # to copies of cities. They never post to a city
                                # in the candidate's actual account table.
                                if not creating and state.cities.get(city.id) is not city:
                                    observed.non_accounts[f'{module}.{function}:{field}'] += 1
                                    original(city, field, value)
                                    return
                                extra.update(event_turn=state.turn,event_year=state.year,event_month=state.month,
                                    event_day=state.day,phase=state.phase)
                                tick=local.get('tick')
                                if type(tick) is int and module in ('transport_infrastructure','march_supply',
                                                                     'logistics','transport_emergency'):
                                    extra['event_tick']=tick
                                elif category=='city_consumption':
                                    extra['event_tick']=state.turn*10
                            if module=='transport_infrastructure':
                                job=local.get('row')
                                if job is not None:
                                    extra.update(chain=job['id'],chain_posting=job['serial']+1)
                    if observed.stamp is not None:
                        extra['_sequence']=observed.stamp()
                    if module=='logistics' and function in ('_unload','_dock') and not creating:
                        extra['convoy_id']=sys._getframe(1).f_locals['row']['id']
                    if module=='logistics' and function=='dispatch' and not creating:
                        extra['convoy_id']=sys._getframe(1).f_locals['pool']['next_id']
                    watch.append((city.id, getattr(city, 'owner', None), field, previous, value,
                                  category, f'{module}.{function}', extra))
            original(city, field, value)

        with patch.object(City, '__setattr__', observe):
            yield

    @contextmanager
    def command(self, game, action):
        before = _totals(game.state) if action != 'new' else {}
        previous = game.state
        pending = []
        self.pending = pending
        try:
            yield
        finally:
            self.pending = None
        state = game.state
        if state is previous:
            return
        stamp = dict(command=action, turn=(previous or state).turn,
                     year=(previous or state).year, month=(previous or state).month, day=(previous or state).day)
        if self.ordered:
            self.command_sequence += 1
            stamp.update(command_seq=self.command_sequence)
        after, posted = _totals(state), Counter()
        for city, owner, field, balance_before, balance_after, category, site, extra in pending:
            if self.ordered:
                self.posting_sequence += 1
                extra['posting_seq'] = self.posting_sequence
            if field == 'owner':
                if balance_before is not None or self.ordered:
                    self.writes.writerow(dict(stamp, city=city, owner=owner, resource='ownership',
                        balance_before=balance_before, balance_after=balance_after, delta=None,
                        category='city_created' if balance_before is None else 'ownership_transfer',
                        site=site, **extra))
                continue
            delta = balance_after - balance_before
            posted[city, field] += delta
            self.summary[category, field, 'credit' if delta > 0 else 'debit'] += abs(delta)
            self.writes_seen += 1
            self.writes.writerow(dict(stamp, city=city, owner=owner, resource=field,
                balance_before=balance_before, balance_after=balance_after, delta=delta,
                category=category, site=site, **extra))
        for city, field in before.keys() | after.keys() | posted.keys():
            expected = before.get((city, field), 0) + posted[city, field]
            actual = after.get((city, field), 0)
            if expected != actual:
                self.errors += 1
                self.writes.writerow(dict(stamp, city=city, owner=state.cities[city].owner if city in state.cities else None,
                    resource=field, balance_before=expected, balance_after=actual, delta=None,
                    category='audit_mismatch', site='command_boundary'))
        self.writes_verified += len(posted)

    def metrics(self):
        return dict(city_resource_mismatches=self.errors, city_postings=self.writes_seen,
                    **(dict(posting_rows=self.posting_sequence, audited_commands=self.command_sequence,
                            non_account_writes=dict(self.non_accounts)) if self.ordered else {}),
                    city_resource_accounts_checked=self.writes_verified,
                    categories=[dict(category=category, resource=resource, direction=direction, amount=amount)
                                for (category, resource, direction), amount in sorted(self.summary.items())])
