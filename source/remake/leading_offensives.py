"""Ready assaults and real preparations for a stocked leading faction."""
from collections import defaultdict
from dataclasses import dataclass

from . import ai_rally, command_books, diplomacy, domestic, historical_campaigns, logistics
from . import army_ration_budget, logistics_strategy, southern_mission, staging_supply
from . import transport_coordination, winter_travel
from .battle_supply import BUDGET_DAYS
from .errors import GameError
from .march_supply import estimate, required_grain


@dataclass(frozen=True)
class Assault:
    source: str
    target: str
    officers: tuple
    mode: str
    soldiers: int
    days: int
    budget: dict | None


@dataclass(frozen=True)
class Preparation:
    source: str
    target: str
    required: int
    soldiers: int
    grain: int = 0
    gold: int = 0


def independent_assaults(groups):
    """Find the most objectives that can use distinct origins in this wave."""
    matched = {}

    def assign(group, seen):
        for assault in groups[group]:
            if assault.source in seen:
                continue
            seen.add(assault.source)
            previous = matched.get(assault.source)
            if previous is None or assign(previous[0], seen):
                matched[assault.source] = group, assault
                return True
        return False

    for group in groups:
        assign(group, set())
    return {group: assault for group, assault in matched.values()}


class OffensiveTurn:
    def __init__(self, ai, owner, cities, approaches):
        self.ai, self.state, self.game = ai, ai.state, ai.game
        self.owner, self.cities = owner, cities
        self.approaches = {key: sources for key, sources in approaches.items()
                           if not southern_mission.blocks_settlement(self.state, owner, key)}
        self.sources = defaultdict(list)
        for target, sources in self.approaches.items():
            for city in sources:
                self.sources[city.id].append(target)
        # A column already moving on an objective has a real booking. Other
        # cities of that same opponent can still be new targets this turn.
        active = [row for row in self.state.extension['travel']['marches']
                  if row['owner'] == owner and row['kind'] == 'attack'
                  and row['target'] in self.approaches and not row['supply']['retreat_requested']]
        self.committed = {row['target'] for row in active}
        self.engaged = {self.state.cities[row['target']].owner for row in active
                        if row['departure_turn'] == self.state.turn}
        self.marching = self.game._march_ids(self.state)
        self.defenders = {key: ai.defenders(self.state.cities[key], marching=self.marching)
                          for key in self.approaches}
        self.preferred = diplomacy.requested_target(self.state, owner) or ai.priority_targets(owner, self.approaches)[1]
        self.priority_fronts = dict.fromkeys(self.sources, 0)
        self.quotes = {}
        self.rejected = set()

    def inspect_source(self, source):
        pending = [key for key in self.sources[source] if key not in self.committed
                   and (source, key) not in self.rejected]
        for key in self.sources[source]:
            self.quotes.pop((source, key), None)
        city = self.state.cities[source]
        for key in pending:
            self.quotes[source, key] = self.inspect(city, self.state.cities[key], conserve=len(pending) > 1)
        viable = [key for key in pending if self.quotes[source, key][0] is not None]
        if len(pending) > 1 and len(viable) == 1:
            key = viable[0]
            self.quotes[source, key] = self.inspect(city, self.state.cities[key], conserve=False)

    def columns(self, ids, strongest, quote, required, *, conserve):
        if not conserve:
            for size in range(len(strongest), 0, -1):
                yield tuple(strongest[:size])
            return
        for ident in reversed(ids):
            yield (ident,)
        for size in range(2, len(strongest) + 1):
            original = tuple(strongest[:size])
            if self.ai.survivors(quote, original) < required:
                continue
            # A weaker detachment can still win this objective and leave
            # the stronger officer available for a second one.
            group = original
            for ident in reversed(ids[size:]):
                for index, officer in enumerate(group):
                    if self.state.officers[ident].troops >= self.state.officers[officer].troops:
                        continue
                    candidate = (*group[:index], ident, *group[index+1:])
                    if self.ai.survivors(quote, candidate) >= required and self.ai.safe(quote, candidate):
                        group = candidate
                        break
            yield group
            if group != original:
                yield original

    def inspect(self, city, target, *, conserve):
        ai, state = self.ai, self.state
        defending = sum(state.officers[ident].troops for ident in self.defenders[target.id])
        required = max(1, (4 * defending + 4) // 5)
        ids = ai.army(city, target.id, marching=self.marching, limit=None)
        limit = self.game.catalog.rules.battle_officers_per_side
        joint = self.game._allied_attack_info(state, target, self.owner)
        if joint:
            limit = min(limit, joint['remaining'])
        if limit <= 0:
            return None, None
        strongest = ids[:limit]
        preparations, ready, seen_routes = [], [], set()
        held = (staging_supply.held(state, city.id)
                if logistics_strategy.staging(state) or army_ration_budget.supported(state) else 0)
        for mode in ('land', 'fastest', 'river', 'sea'):
            quote = ai.quote(city, target, mode, adjacent=True)
            if quote is None or winter_travel.quote_turns(self.game, state, quote) > ai.settings['max_route_turns']:
                continue
            path = tuple(leg['id'] for leg in quote['routes'])
            if path in seen_routes:
                continue
            seen_routes.add(path)
            if strongest and not ai.safe(quote, strongest):
                continue
            power = ai.survivors(quote, strongest)
            if power < required:
                preparations.append(Preparation(city.id, target.id, required, power))
                continue

            for group in self.columns(ids, strongest, quote, required, conserve=conserve):
                if state.extension.get('terrain_march'):
                    quote = ai.quote(city,target,mode,adjacent=True,officers=group)
                    if not ai.safe(quote,group):
                        continue
                soldiers = ai.survivors(quote, group)
                if soldiers < required:
                    if not conserve:
                        break
                    continue
                if not ai.safe(quote, group):
                    continue
                budget = ai.war_budget(city, target, group, quote)
                if budget is not None and not budget['safe_return']:
                    continue
                if budget is None:
                    troops = sum(state.officers[ident].troops for ident in group)
                    grain = estimate(state, group, quote, game=self.game) + required_grain(troops, len(group), BUDGET_DAYS)
                    gold = 0
                else:
                    grain, gold = budget['required_grain'], budget['required_gold']
                grain += held
                funded = city.grain >= grain and city.gold >= gold and (budget is None or budget['can_depart'])
                if funded and ai.provisioned(city, group, quote):
                    days = winter_travel.quote_days(self.game, state, quote)
                    ready.append(Assault(city.id, target.id, group, mode, soldiers, days, budget))
                    break
                preparations.append(Preparation(city.id, target.id, required, soldiers, grain, gold))
        assault = min(ready, key=lambda row: ((len(row.officers), row.soldiers) if conserve else (-row.soldiers,),
                                              row.days, row.mode), default=None)
        preparation = min(preparations, key=lambda row: (max(0, required-row.soldiers),
            max(0, row.grain-city.grain), max(0, row.gold-city.gold), -row.soldiers), default=None)
        return assault, preparation

    def launch(self):
        while command_books.can_spend(self.state, self.owner, 'depart'):
            ready = [assault for assault, _ in self.quotes.values() if assault is not None
                     and assault.target not in self.committed]
            fresh = [row for row in ready if self.state.cities[row.target].owner not in self.engaged]
            candidates = fresh or ready
            counts = defaultdict(set)
            groups = defaultdict(list)
            for row in candidates:
                counts[row.source].add(row.target)
                key = self.state.cities[row.target].owner if fresh else row.target
                groups[key].append(row)
            if not groups:
                return
            order = sorted(groups, key=lambda key: (not any(row.target == self.preferred for row in groups[key]),
                         len({row.source for row in groups[key]}), key))
            choices = {key: sorted(groups[key], key=lambda row: (row.target != self.preferred,
                       len(counts[row.source]), len(row.officers), row.days, -row.soldiers, row.target, row.source))
                       for key in order}
            matched = independent_assaults(choices)
            used = set()
            for key in order:
                if key not in matched or not command_books.can_spend(self.state, self.owner, 'depart'):
                    continue
                assault = matched[key]
                city, target = (self.state.cities[k] for k in (assault.source, assault.target))
                try:
                    self.ai.issue_attack(city, target, list(assault.officers), assault.mode, assault.budget, leading=True)
                except GameError:
                    self.rejected.add((city.id, target.id))
                else:
                    self.committed.add(target.id)
                    self.engaged.add(target.owner)
                    self.marching.update(assault.officers)
                used.add(city.id)
            for source in sorted(used):
                if command_books.can_spend(self.state, self.owner, 'depart'):
                    self.inspect_source(source)

    def supply(self, row, city, target):
        turns = self.ai.settings['max_route_turns']
        if self.ai.coordinated_transport:
            transport_coordination.request(self.state, self.owner, city.id, row.grain, row.gold, turns,
                                           purpose='military_candidate', target=target.id)
            return True
        if logistics.dispatch_ai_supply(self.game, self.state, city, row.gold, row.grain,
                protected_officers=(self.state.extension['leaders'].get(self.owner),),
                max_turns=turns, require_return=True, economy_plan=self.ai.economy_plan(self.owner),
                reserve_at_arrival=True):
            self.ai.economy_plans.pop(self.owner, None)
            self.marching = self.game._march_ids(self.state)
            return True
        return False

    def prepare(self):
        preparations = sorted((row for _, row in self.quotes.values() if row and row.target not in self.committed),
            key=lambda row: (self.state.cities[row.target].owner in self.engaged, row.target != self.preferred,
                             max(0, row.required-row.soldiers) * 100 // row.required, row.required, row.target, row.source))
        prepared = set()
        for row in preparations:
            if not command_books.can_spend(self.state, self.owner):
                break
            city, target = (self.state.cities[key] for key in (row.source, row.target))
            if target.id in self.committed or target.owner in prepared:
                continue
            if row.grain or row.gold:
                self.priority_fronts[city.id] = max(self.priority_fronts[city.id], row.grain)
                if self.supply(row, city, target):
                    prepared.add(target.owner)
            elif ai_rally.stage(self.ai, city, target.owner, row.required-row.soldiers, self.cities, self.marching):
                self.marching = self.game._march_ids(self.state)
                prepared.add(target.owner)
            elif domestic.persuade_frontline(self.game, self.state, city, self.defenders[target.id]):
                prepared.add(target.owner)
                if self.state.phase != 'ai':
                    return
                self.defenders[target.id] = self.ai.defenders(target, marching=self.marching)
                self.ai.economy_plans.pop(self.owner, None)
                for source in self.approaches[target.id]:
                    self.inspect_source(source.id)
                self.launch()

    def run(self):
        for source in sorted(self.sources):
            self.inspect_source(source)
        self.launch()
        self.prepare()
        return self.priority_fronts
