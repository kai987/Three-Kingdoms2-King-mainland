"""Compare individual C decisions with the scalar APIs on the same untouched state."""
from copy import copy
from pathlib import Path
import json
import sys

from remake import granary_planning, logistics, market_pricing, regional_procurement
from remake import staging_supply, supply_batch, supply_sources, transport_capacity, winter_forecast

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'observer-supply-isolation'))
import differential


def install(counts):
    batch = supply_batch.RouteBatch
    sources = supply_sources.SupplySources
    network = granary_planning.Network
    planner = regional_procurement.Planner
    old_limit, old_nominal, old_outlook = batch.cargo_limit, batch.nominal, batch.outlook
    old_policy, old_unstaged = sources.policy, sources.unstaged
    old_price, old_donor = planner._price, network._donor

    def limit(self, policy, route, rations, available, room, *, automatic):
        result = old_limit(self, policy, route, rations, available, room, automatic=automatic)
        scalar = transport_capacity.loading(self.game, self.state, self.operation.owner,
            policy, route, rations, available, room, automatic=automatic)
        assert scalar['max_cargo']==result
        counts['scalar_limit'] += 1
        return result

    def nominal(self, route, grain):
        value = old_nominal(self, route, grain)
        assert value == logistics.projected_grain(self.game, route, grain)
        counts['nominal'] += 1
        return value

    def outlook(self, route, offset=0):
        value = old_outlook(self, route, offset)
        assert value == winter_forecast.estimate(self.game, self.state, route, start_in=offset)
        counts['outlook'] += 1
        return value

    def policy(self, state, city, *, automatic):
        value = old_policy(self, state, city, automatic=automatic)
        raw = state.extension['logistics']['cities'][city.id]['policy']
        assert value == transport_capacity.ai_policy(state, city.owner, raw, automatic=automatic)
        counts['policy'] += 1
        return value

    def unstaged(self, state, city):
        value = old_unstaged(self, state, city)
        assert value == staging_supply.available(state, city)
        counts['unstaged'] += 1
        return value

    def price(self, city):
        value = old_price(self, city)
        assert value == market_pricing.snapshot(self.game, self.state, city)
        counts['price'] += 1
        return value

    def donor(self, key, credit, *, may_release=False):
        value = old_donor(self, key, credit, may_release=may_release)
        if self.context:
            scalar = copy(self)
            scalar.context = None
            scalar.profiles = {}
            scalar.escort_exclusions = {}
            expected = old_donor(scalar, key, credit, may_release=may_release)
            assert value==expected
            if value[1]=='no_eligible_escort':
                assert list(self.escort_exclusions[key].items())==list(scalar.escort_exclusions[key].items())
                counts['ordered_exclusions'] += 1
            counts['donor'] += 1
        return value

    batch.cargo_limit, batch.nominal, batch.outlook = limit, nominal, outlook
    sources.policy, sources.unstaged = policy, unstaged
    planner._price, network._donor = price, donor


if __name__=='__main__':
    # C carries R's physical batch and uses the same full seasonal rules.
    original = differential.routes
    def combined(counts):
        original(counts)
        install(counts)
    differential.routes = combined
    differential.HERE = HERE
    print(json.dumps(differential.run(Path(sys.argv[1]), 'R'),indent=2))
