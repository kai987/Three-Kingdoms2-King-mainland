"""Persistent, deterministic campaign planning using ordinary game orders.

Coordinated columns use the ordinary roster and travel limits. Allied columns
can share one deployment when they reach their common target.
Planning only reads published state; actual recruitment still owns its RNG roll.
"""
from .world_campaign import protected
from collections import Counter, defaultdict
from copy import copy
from itertools import combinations

from .difficulty import attack_budget, faction_attack_budget, get_settings
from .errors import GameError
from . import ai_core, command_books, diplomacy, diplomacy_ai, historical_campaigns, officer_relations
from .officers import integer, recruitment_loyalty, ref_sort_key
from . import civil_staff, defensive_coalitions
from . import grain_relief, grain_units, han_court
from . import army_ration_budget, node_refill
from .march_supply import (denominator, OFFICER_UNITS, estimate as march_grain, next_supply_days,
                           quoted_weight, ration_units, required_grain, travel_rules)
from . import city_economy, faction_economy, logistics_rules, logistics_strategy, military_budget, war_recovery
from .route_hazards import allocate_survivors
from . import strategic_granary, transport_capacity, transport_coordination, winter_travel, winter_weather


LEADING_FACTION_SUPPLY_TURNS = 20


def leading_faction_cities(state):
    cities = defaultdict(list)
    inactive = set(state.extension['ended_factions']) | {'neutral'}
    for city in state.cities.values():
        if city.owner not in inactive:
            cities[city.owner].append(city)
    troops = military_budget.faction_active_troops(state)
    most_cities = max(map(len, cities.values()), default=0)
    most_troops = max((troops[owner] for owner in cities), default=0)
    return {owner: holdings for owner, holdings in cities.items() if owner != state.player
            and (len(holdings) == most_cities or most_troops > 0 and troops[owner] == most_troops)}


def leading_attack_allowed(state, owner, opponent):
    return (opponent not in (owner, 'neutral')
            and diplomacy.relation(state, owner, opponent) < diplomacy.friendly(state)
            and not historical_campaigns.attack_blocked(state, owner, opponent))


class UnavailableColumn(GameError):
    """A tentative order missed its budget or scheduled arrival before dispatch."""


class StrategicAI:
    def __init__(self, campaign, state):
        self.game, self.state = campaign, state
        self.settings = get_settings(state)
        self.budget = attack_budget(campaign.catalog, state)
        self.quotes = {}
        self.rally_trees = {}
        self.neighbor_ids = {}
        self.support_checked = set()
        self.front_supply_checked = set()
        self.grain_outlooks = {}
        self.military_budget = military_budget.enabled(state)
        self.budget_absent = None
        self.return_quotes = {}
        self.war_quotes = {}
        self.economy_plans = {}
        self.occupation = {}
        self.staging_checked = set()
        self.friendly_recovery = {}
        self.v21 = logistics_strategy.enabled(state)
        self.granary = strategic_granary.enabled(state)
        self.adaptive = logistics_strategy.enabled(state, logistics_strategy.WAR)
        self.recovery_v211 = logistics_strategy.war_recovery(state)
        self.recovery_wait = {}
        self.winter_checked = set()
        self.coordinated_transport = transport_coordination.enabled(state)
        holdings = Counter(city.owner for city in state.cities.values() if city.owner != 'neutral')
        from . import fiscal
        self.reserve_policy = state.extension.get('civic_affairs', {}).get('version') == 4
        self.holdings = holdings
        self.small_realms = {o for o,n in holdings.items() if n<=2} if fiscal.enabled(state,3) else set()
        # Let both sides concentrate on the remaining fronts once the map
        # has consolidated. Earlier campaigns retain their wider priorities.
        self.endgame = (1 <= len(holdings) <= 2
                        and max(holdings.values()) * 4 >= len(state.cities) * 3)

    def grain_outlook(self, owner):
        if owner not in self.grain_outlooks:
            self.grain_outlooks[owner] = (self.economy_plan(owner).outlook(self.state) if self.v21 or self.granary
                                         else grain_relief.recovery(self.game, self.state, owner))
        return self.grain_outlooks[owner]

    def economy_plan(self, owner):
        if owner not in self.economy_plans:
            self.economy_plans[owner] = faction_economy.plan(self.game, self.state, owner, granary=self.granary,
                                                           coordinated=self.coordinated_transport)
        return self.economy_plans[owner]

    def recovery_support(self, city):
        """Only dated incoming cargo or an executable friendly supplier counts."""
        if city.id in self.friendly_recovery:
            return self.friendly_recovery[city.id]
        from . import logistics

        state, game = self.state, self.game
        plan = self.economy_plan(city.owner)
        local = plan.budgets[city.id]
        grain, gold = local['timely_grain'], 0
        pool = state.extension['logistics']
        active=transport_capacity.activity(state)
        for donor in self.neighbors(city):
            if donor.owner != city.owner or donor.id not in plan.budgets:
                continue
            budget = plan.budgets[donor.id]
            stock = max(0, donor.grain-budget['reserved_grain']
                        -max(budget['safety_reserve'], budget['minimum_export_floor']))
            policy=transport_capacity.ai_policy(state,donor.owner,pool['cities'][donor.id]['policy'],automatic=True)
            if (not policy['enabled'] or policy['target_city'] not in (None, city.id)
                    or not policy['max_officers'] or not command_books.can_spend(state, city.owner, 'dispatch_transport')
                    or transport_capacity.dispatch_blocker(state,donor,active)
                    or logistics._present_count(game, state, donor) <= policy['reserve_officers']):
                continue
            options=[ident for ident in logistics._eligible(game,state,donor)
                     if logistics.escort_defence(game,state,donor,[ident],threatened=budget['threatened'])]
            if not options:
                continue
            escort = min(options, key=lambda ident: (state.officers[ident].troops, ref_sort_key(ident)))
            outward = logistics._safe_quote(game, state, donor, city, policy)
            backward = logistics._safe_quote(game, state, city, donor, policy)
            if outward is None or backward is None or winter_travel.quote_turns(game,state,outward[1]) > 3:
                continue
            ration = sum(logistics._rations(game,state,route[1],[escort],logistics._empty_cargo())
                         for route in (outward,backward))
            if stock < ration + policy['reserve_grain']:
                continue
            limit=min(policy['max_grain'],stock-ration-policy['reserve_grain'])
            if transport_capacity.enabled(state,'physical_capacity'):
                ration=logistics.escort_rations(game,state,[escort],outward[1],backward[1])
                limit=transport_capacity.loading(game,state,city.owner,policy,outward[1],ration,
                    stock-policy['reserve_grain'],logistics.LIMIT,automatic=True)['max_cargo']
                if not limit and ration>stock-policy['reserve_grain']:
                    continue
            grain+=logistics.projected_grain(game,outward[1],limit,state=state)
            gold += min(policy['max_gold'], max(0, donor.gold-max(budget['wage_gold'],policy['reserve_gold'])))
            break  # One modeled donor is one available order, even when several share its city.
        result = dict(grain=grain, gold=gold)
        self.friendly_recovery[city.id] = result
        return result

    def defenders(self, city, *, marching=None):
        """The same healthy, present top ten units the battle can actually use."""
        if marching is None:
            marching = self.game._march_ids(self.state)
        return sorted((i for i in city.roster.officer_ids if i not in marching
                       and self.state.officers[i].alive and self.state.officers[i].health > 0
                       and self.state.officers[i].troops > 0),
                      key=lambda i: (-self.state.officers[i].troops, ref_sort_key(i)))[:10]

    def strength(self, city, *, marching=None):
        return sum(self.state.officers[i].troops for i in self.defenders(city, marching=marching))

    def neighbors(self, city):
        if city.id not in self.neighbor_ids:
            self.neighbor_ids[city.id] = tuple(key for key in self.game._neighbors(city.id, self.state)
                                               if key in self.state.cities)
        return [self.state.cities[key] for key in self.neighbor_ids[city.id]]

    def threat(self, city, exclude=None, *, marching=None):
        if marching is None:
            marching = self.game._march_ids(self.state)
        hostile = [self.strength(c, marching=marching) for c in self.neighbors(city)
                   if c.id != exclude and c.owner not in (city.owner, 'neutral')
                   and not historical_campaigns.allied(self.state, city.owner, c.owner)]
        incoming = [sum(self.state.officers[i].troops for i in m['officers'])
                    for m in self.state.extension['travel']['marches']
                    if m['target'] == city.id and m['owner'] != city.owner and m['kind'] == 'attack'
                    and not historical_campaigns.allied(self.state, city.owner, m['owner'])]
        return sum(sorted(hostile, reverse=True)[:2]) + sum(incoming)

    def available(self, city, *, marching=None):
        if marching is None:
            marching = self.game._march_ids(self.state)
        return sorted((i for i in city.roster.officer_ids if i not in marching
                       and self.state.officers[i].alive and self.state.officers[i].health > 0),
                      key=lambda i: (-self.state.officers[i].troops, ref_sort_key(i)))

    def army(self, city, target=None, *, transfer=False, marching=None, limit=10):
        if historical_campaigns.hold_longyou_garrison(self.game, self.state, city):
            return []
        if marching is None:
            marching = self.game._march_ids(self.state)
        available = self.available(city, marching=marching)
        # The objective itself is removed from the flank estimate. A sole
        # general may sally against its only weak neighbor, but cannot abandon
        # a second enemy front or an already incoming hostile column.
        danger = self.threat(city, exclude=target, marching=marching)
        need = max(self.settings['min_guard_troops'],
                   danger * self.settings['guard_ratio_percent'] // 100) if danger else 0
        guards, kept = set(), 0
        emperor = han_court.reserved_ruler(self.state, city.owner)
        if emperor in available:
            guards.add(emperor)
            kept = self.state.officers[emperor].troops
        present = sorted((i for i in available if self.state.officers[i].troops > 0),
                         key=lambda i: (self.state.officers[i].troops, ref_sort_key(i)))
        if city.owner in self.small_realms:
            from . import realm_support
            if realm_support.enabled(self.state, 3):
                need = max(need, realm_support.guard(self.state, city, present, target, danger, transfer))
            elif len(present) > 1:
                need = max(need, (sum(self.state.officers[i].troops for i in present)+2)//3)
        if self.reserve_policy and present and not self.endgame and not transfer:
            rival = self.state.cities.get(target)
            if rival and rival.owner != 'neutral':
                # Do not strip a provincial seat for a sortie even when the
                # objective is its only enemy neighbour. Count actual soldiers.
                fraction = 2 if city.owner in self.small_realms else 4
                need = max(need, (sum(self.state.officers[i].troops for i in present) + fraction - 1) // fraction)
        if transfer and 'domestic' in self.state.extension:
            from .domestic import appointments
            posts=appointments(self.state,city.owner)
            guards.update(i for i in (posts.get('civil'),posts.get('military'))
                if i in city.roster.officer_ids and i not in marching
                and self.state.officers[i].alive and self.state.officers[i].health > 0)
            kept=sum(sorted((self.state.officers[i].troops for i in guards),reverse=True)[:10])
        for ident in present:
            if kept >= need and (not transfer or guards):
                break
            guards.add(ident)
            kept = sum(sorted((self.state.officers[i].troops for i in guards),reverse=True)[:10])
        # Transfers retain an administrator even in a zero-troop rear city.
        if transfer and not guards and available:
            guards.add(available[-1])
        return [i for i in available if i not in guards and self.state.officers[i].troops > 0][:limit]

    def month_at(self, turn):
        ticks = (self.state.day - 1)//10 + turn - self.state.turn
        return (self.state.month - 1 + ticks//3) % 12 + 1

    def quote(self, source, target, mode, *, adjacent, departure=None, officers=(), stores=None):
        turn = self.state.turn if departure is None else departure
        elapsed_months = ((self.state.day-1)//10 + turn-self.state.turn)//3
        year = self.state.year + (self.state.month-1+elapsed_months)//12
        month = self.month_at(turn)
        key = source.id, target.id, source.owner, mode, adjacent, year, month
        if self.state.extension.get('terrain_march') and officers:
            from .terrain_march import column, extra_train
            key += (column(self.state, officers, extra_train(self.state, officers, stores)),)
        if key not in self.quotes:
            snapshot = copy(self.state)
            snapshot.year = year
            snapshot.month = month
            self.quotes[key] = self.game._travel_path(snapshot, source.id, target.id,
                                                      source.owner, mode, adjacent=adjacent, officers=officers, stores=stores)
        return self.quotes[key]

    def rally_quotes(self, source, target, batch):
        """Read-only comparison, before any officer selection or transfer.

        These are standard army quotes. Rebuild permission and graph inputs
        at the first query of each rally. A shared search survives only for
        the same dated graph, access set, profile, origin and route mode.
        """
        from . import route_network, terrain_march
        game, state = self.game, self.state
        phase = getattr(game, '_ai_routes', None)
        if not (state.extension.get('terrain_march') and phase and phase[0] is game.catalog.data):
            self.reinforcement_quotes(source, [target])
            return
        if (source.id == target.id or source.id not in state.cities or target.id not in state.cities
                or state.cities[target.id].owner != source.owner):
            for mode in ('land', 'fastest'):
                self.quotes[source.id, target.id, source.owner, mode, False, state.year, state.month] = None
            return
        if not batch:
            permitted = historical_campaigns.transit_owners(state, source.owner)
            access = frozenset(key for key, c in state.cities.items() if c.owner in permitted)
            denied = route_network.denied(game, state, source.owner, permitted=permitted)
            graph = game._python_route_graph(state, denied=denied, profile=terrain_march.STANDARD)
            namespace = graph[1].setdefault('rally_tree_key', object())
            trees = self.rally_trees.setdefault((namespace, access), {})
            batch.update(graph=graph, trees=trees, access=access)
        # A large rally compares many different donors for the same
        # approach. Share both shortest-path trees, never troop availability,
        # orders or the eventual winner. Small rallies keep lazy Python walks.
        trees, access = batch['trees'], batch['access']
        if ('forest' not in trees and len(access) >= 12 and len(access) <= 512
                and len(batch['graph'][0]) <= 4096):
            origins = trees.setdefault('rally_origins', set())
            origins.add(source.id)
        if ('forest' in trees or len(trees.get('rally_origins', ())) >= 3) and source.id in access:
            from . import ai_core
            if ai_core.enabled():
                results = game._native_supply_quotes(trees, batch['graph'], access,
                                                     {source.id: (target.id,)}, state, source.owner)
                for mode in ('land', 'fastest'):
                    key = source.id, target.id, source.owner, mode, False, state.year, state.month
                    self.quotes[key] = results[source.id, mode].get(target.id)
                return
        for mode in ('land', 'fastest'):
            key = source.id, target.id, source.owner, mode, False, state.year, state.month
            routes = game._supply_tree_quotes(batch['trees'], batch['graph'], batch['access'],
                                               source.id, {target.id}, mode)
            self.quotes[key] = routes.get(target.id)

    def reinforcement_quotes(self, source, targets):
        from . import ai_core
        if not targets or self.state.extension.get('terrain_march') or not ai_core.enabled():
            return
        pairs = [(source.id, dest.id) for dest in targets if any(
            (source.id, dest.id, source.owner, mode, False, self.state.year, self.state.month)
            not in self.quotes for mode in ('land', 'fastest'))]
        if pairs:
            quotes = ai_core.routes(self.game, self.state, source.owner, pairs)
            for origin, dest in pairs:
                for mode in ('land', 'fastest'):
                    key = origin, dest, source.owner, mode, False, self.state.year, self.state.month
                    self.quotes[key] = quotes.get(f'{origin}:{dest}:{mode}')

    def survivors(self, quote, ids):
        troops = [self.state.officers[i].troops for i in sorted(ids,key=ref_sort_key)]
        storm = False
        for leg in quote['routes']:
            hazard = leg.get('hazard')
            if not hazard:
                continue
            if hazard['kind'] == 'monsoon_storm':
                if storm:
                    continue
                storm = True
                n, d = 100-hazard['loss_percent_max'], 100
            else:
                n, d = hazard['survival_numerator'], hazard['survival_denominator']
            troops = allocate_survivors(troops, n, d)
        strength = sum(troops)
        for leg in quote['routes']:
            if leg.get('plateau'):
                from .plateau_march import forecast
                strength = forecast(leg, strength, arrival=leg is quote['routes'][-1])
        return strength

    def safe(self, quote, ids):
        if not quote or winter_travel.quote_turns(self.game,self.state,quote) > self.settings['max_route_turns']:
            return False
        total = sum(self.state.officers[i].troops for i in ids)
        return bool(total) and self.survivors(quote, ids)*100 >= total*(100-self.settings['max_route_loss_percent'])

    def provisioned(self, city, ids, quote):
        """Read-only forecast of the same first loading and friendly stops.

        Neutral cities cannot supply grain. Carry the rounding credit between
        segments, so an intermediate city need not pay a second rounding unit.
        Actual departure rechecks this forecast; later capture or spending is
        still handled by the ordinary daily supply and rescue services.
        """
        if not quote:
            return False
        if logistics_strategy.staging(self.state):
            from . import staging_supply
            if len(quote['routes']) == 1:
                stock = staging_supply.available(self.state, city)
                return stock >= march_grain(self.state, ids, quote, game=self.game, ordinary=True, stock=stock)
            loaded, stops = staging_supply.assess(self.game,self.state,city,ids,quote,self.economy_plan(city.owner).budgets)
            return staging_supply.available(self.state,city) >= loaded and all(
                row['required']==row['reserved'] for row in stops)
        protection = (node_refill.Protection(self.game, self.state)
                      if len(quote['routes']) > 1 and node_refill.supported(self.state) else None)
        if protection is not None and not army_ration_budget.enabled(self.state):
            return self._provisioned_in_current_weather(city, ids, quote, protection)
        if army_ration_budget.supported(self.state):
            from . import staging_supply

            def stock(key):
                node = self.state.cities[key]
                return (protection.allowance(node).free if protection is not None and key != city.id
                        else staging_supply.available(self.state, node))

            segments = army_ration_budget.plan(self.game, self.state, quote, city.owner,
                sum(self.state.officers[i].troops + OFFICER_UNITS for i in ids),
                denominator() * logistics_rules.RATION_SCALE, stock)
            if segments:
                return all(load == paid for _, _, _, load, paid in segments)
        loaded = march_grain(self.state, ids, quote, game=self.game)
        if city.grain < loaded:
            return False
        units = sum(self.state.officers[i].troops for i in ids) + OFFICER_UNITS * len(ids)
        weighted = logistics_rules.version(self.state) == logistics_rules.CURRENT
        parts = logistics_rules.plan(quote, travel_rules(self.game)) if weighted else None
        divisor = denominator() * (logistics_rules.RATION_SCALE if weighted else 1)
        credit, progress = loaded * divisor, 0
        for index, leg in enumerate(quote['routes']):
            weight = logistics_rules.weight(parts, progress, leg['days']) if weighted else leg['days']
            progress += leg['days']
            credit -= units * weight
            if credit < 0:
                return False
            checkpoint = self.state.cities[quote['path'][index + 1]]
            if index < len(quote['routes']) - 1 and checkpoint.owner == city.owner:
                days = next_supply_days(self.state, quote, city.owner, progress)
                weight = logistics_rules.weight(parts, progress, days) if weighted else days
                needed = max(0, (units * weight - credit + divisor - 1) // divisor)
                if (protection.allowance(checkpoint).free if protection else checkpoint.grain) < needed:
                    return False
                credit += needed * divisor
        return True

    def _provisioned_in_current_weather(self, city, ids, quote, protection):
        units = ration_units(self.state, ids)
        divisor = denominator() * logistics_rules.RATION_SCALE
        owner, supplier = city.owner, city
        funds, start, end = 0, 0, 0
        for leg in quote['routes']:
            end += leg['days']
            destination = self.state.cities[leg['to']]
            if destination.owner != owner and end < quote['days']:
                continue
            # Price the same interval as initial loading and the ordinary
            # preview, including any non-supplying transit nodes in one bill.
            weight = quoted_weight(self.game, self.state, quote, end - start, offset=start)
            need = node_refill.deficit(units, weight, funds, divisor)
            stock = supplier.grain if start == 0 else protection.allowance(supplier).free
            if stock < need:
                return False
            funds += need * divisor - units * weight
            start, supplier = end, destination
        return True

    def war_budget(self, city, target, ids, quote):
        if not self.military_budget:
            return None
        state=self.state
        travel=state.extension['travel']['counter']
        convoys=state.extension.get('logistics',{}).get('next_id',0)
        movements=(travel,convoys)
        if self.budget_absent is None or self.budget_absent[0]!=movements:
            self.budget_absent=(movements,city_economy.absent_troops(self.game,state))
        key=(target.id,city.id,city.owner)
        if key not in self.return_quotes:
            origin=copy(target)
            origin.owner=city.owner
            # Use the current legal directed network. A one-way march is not
            # a licence to quote an illegal return.
            options=[self.quote(origin,city,mode,adjacent=False) for mode in ('land','fastest')]
            self.return_quotes[key]=[option for option in options if option is not None]
        troops=tuple((ident,state.officers[ident].troops) for ident in ids)
        route=tuple((leg['id'],leg['days']) for leg in quote['routes'])
        from . import staging_supply
        held=staging_supply.held(state,city.id) if logistics_strategy.staging(state) else 0
        fingerprint=(key,troops,route,movements,city.grain,city.gold,city.reserves,held,
                     tuple((i,state.officers[i].experience) for i in city.roster.officer_ids))
        # A pending order revalidates its own reservation. Another purpose
        # cannot concurrently spend that stock.
        if fingerprint not in self.war_quotes:
            safe=[option for option in self.return_quotes[key] if self.safe(option,ids)]
            if self.adaptive and not safe and target.owner != 'neutral':
                alternatives = [dest for dest in self.neighbors(target)
                                if dest.owner == city.owner and dest.id != city.id
                                and self.game._city_occupancy(state, dest)+len(ids) <=
                                self.game.catalog.rules.city_officer_capacity]
                origin = copy(target)
                origin.owner = city.owner
                safe = [route for dest in alternatives for mode in ('land', 'fastest')
                        if (route := self.quote(origin,dest,mode,adjacent=False)) and self.safe(route,ids)]
            back=min(safe,key=lambda option:option['days'],default=None)
            incoming = self.adaptive and any(m['kind']=='transfer' and m['owner']==target.owner
                       and m['target']==target.id for m in state.extension['travel']['marches'])
            kwargs = (dict(defenders=self.strength(target), incoming=incoming,
                           recovery=None if self.recovery_v211 else self.recovery_support(city)) if self.adaptive else {})
            self.war_quotes[fingerprint]=military_budget.sortie(self.game,state,city,target,ids,quote,
                back,absent=self.budget_absent[1],held=held, **kwargs)
        return self.war_quotes[fingerprint]

    def affordable_sortie(self,city,target,ids,quote):
        plan=self.war_budget(city,target,ids,quote)
        return plan is None or plan['can_depart']

    def attack_option(self, city, target, *, require_grain=True):
        if protected(city.owner,target.id):
            return None
        ids = self.army(city, target.id)
        joint = self.game._allied_attack_info(self.state, target, city.owner)
        if joint:
            ids = ids[:joint['remaining']]
        total = sum(self.state.officers[i].troops for i in ids)
        if not ids or total + (joint['troops'] if joint else 0) < self.settings['min_attack_troops']:
            return None
        options = []
        modes=('land','fastest','river','sea') if self.military_budget else ('land','fastest')
        for mode in modes:
            quote=self.quote(city,target,mode,adjacent=True,officers=ids)
            if not self.safe(quote,ids):
                continue
            choices=range(len(ids),0,-1) if self.military_budget and require_grain else (len(ids),)
            for size in choices:
                selected=ids[:size]
                if self.state.extension.get('terrain_march') and size!=len(ids):
                    quote=self.quote(city,target,mode,adjacent=True,officers=selected)
                    if not self.safe(quote, selected):
                        continue
                strength=self.survivors(quote,selected)
                if self.military_budget and strength+(joint['troops'] if joint else 0)<self.settings['min_attack_troops']:
                    break
                if require_grain and (not self.provisioned(city,selected,quote)
                        or not self.affordable_sortie(city,target,selected,quote)):
                    continue
                if self.military_budget and require_grain and size + 1 < len(ids):
                    # A large next detachment can exceed the reserve. Probe
                    # smaller replacements in strength order, without dropping
                    # guards or expanding the set of routes. At most 8 probes.
                    for extra in ids[size+1:]:
                        trial = [*selected, extra]
                        trial_quote=(self.quote(city,target,mode,adjacent=True,officers=trial)
                                     if self.state.extension.get('terrain_march') else quote)
                        if (self.safe(trial_quote,trial) and self.provisioned(city, trial, trial_quote)
                                and self.affordable_sortie(city, target, trial, trial_quote)):
                            quote = trial_quote
                            selected = trial
                            strength = self.survivors(quote, trial)
                            break
                cost=0
                if self.military_budget:
                    cost=march_grain(self.state,selected,quote,game=self.game)
                options.append(dict(source=city.id,target=target.id,officers=selected,mode=mode,
                                    quote=quote,survivors=strength,provision=cost))
                break
        return min(options,key=lambda o:(-o['survivors'],o['provision'],o['quote']['days'],
                                         o['quote']['distance_km'],o['mode']),default=None)

    def _resuming_shared_attack_budget(self):
        fields = self.state.extension
        return bool(fields['ai_queue']) and type(fields['ai_attacks']) is int

    def attack_slots(self, owner, *, future=False):
        """Use the same opening city count as the faction command books."""
        fields = self.state.extension
        attacks = fields['ai_attacks']
        if self._resuming_shared_attack_budget():
            return self.budget if future else self.budget - attacks
        books = fields['command_books']['factions'].get(owner)
        limit = faction_attack_budget(self.budget, books['city_count']) if books else 0
        if future or type(attacks) is int:
            return limit
        return limit - attacks.get(owner, 0)

    def schedule(self, members):
        """Find real departures under their projected calendar weather."""
        turn = self.state.turn
        owner = self.state.cities[members[0]['source']].owner
        current_slots = self.attack_slots(owner)
        future_slots = self.attack_slots(owner, future=True)
        earliest = turn + max(o['quote']['turns'] for o in members)

        def place(arrival, orders, departures):
            if len(orders) == len(members):
                return True
            member = members[len(orders)]
            source, target = (self.state.cities[member[k]] for k in ('source', 'target'))
            for departure in range(arrival-1, turn-1, -1):
                slots = current_slots if departure == turn else future_slots
                if departures[departure] >= slots:
                    continue
                quote = self.quote(source, target, member['mode'], adjacent=True, departure=departure, officers=member['officers'])
                if (not self.safe(quote, member['officers'])
                        or departure+winter_travel.quote_turns(self.game,self.state,quote) != arrival
                        or not self.provisioned(source, member['officers'], quote)
                        or not self.affordable_sortie(source,target,member['officers'],quote)):
                    continue
                order = dict(source=source.id, target=target.id, mode=member['mode'],
                             departure_turn=departure, arrival_turn=arrival,
                             officers=list(member['officers']), march_id=None)
                if self.v21:
                    budget = self.war_budget(source, target, member['officers'], quote)
                    order['provision'] = budget['immediate']
                orders.append(order)
                departures[departure] += 1
                if place(arrival, orders, departures):
                    return True
                # Seasonal travel times can give a column two departure dates
                # for one arrival. Leave the scarce slot for the other column.
                departures[departure] -= 1
                orders.pop()
            return False

        for arrival in range(earliest, earliest+self.settings['plan_horizon_turns']+1):
            orders = []
            if place(arrival, orders, Counter()):
                return orders
        return []

    def attack_approaches(self, owner, *, sources=None, include_warnings=False):
        approaches = defaultdict(list)
        respect_notice = not include_warnings and defensive_coalitions.campaigns(self.state)
        reserved = historical_campaigns.reserved_sortie_targets(self.game, self.state, owner)
        if sources is None:
            sources = (city for city in self.state.cities.values() if city.owner == owner)
        # Treaty and notice tests depend on the opponent, not the road.
        # Limit reuse to this call; a later order can change both.
        blocked = {}
        for source in sources:
            for target in self.neighbors(source):
                other = target.owner
                if other == owner or target.id in reserved or protected(owner, target.id):
                    continue
                if other not in blocked:
                    blocked[other] = (historical_campaigns.attack_blocked(self.state, owner, other)
                                      or respect_notice and defensive_coalitions.waiting(self.state, owner, other))
                if not blocked[other]:
                    approaches[target.id].append(source)
        return approaches

    def attack_requirement(self, target):
        return max(self.settings['min_attack_troops'],
                   (self.strength(target)*self.settings['attack_ratio_percent']+99)//100)

    def target_strengths(self, targets, *, shortlist=False):
        """One live garrison read, before any order is committed."""
        minimum, ratio = self.settings['min_attack_troops'], self.settings['attack_ratio_percent']
        marching = self.game._march_ids(self.state)
        if len(targets) >= 3 and ai_core.enabled():
            keys = sorted(targets)
            people = self.state.officers
            rows = [[o.troops for i in self.state.cities[key].roster.officer_ids
                     if i not in marching and (o := people[i]).alive and o.health > 0 and o.troops > 0]
                    for key in keys]
            result = ai_core.invoke('military_targets', garrisons=rows, minimum=minimum,
                                    ratio=ratio, shortlist=shortlist)
            return {keys[i]: (defend, needed) for i, defend, needed in result}
        ranks = {}
        for key in targets:
            defend = self.strength(self.state.cities[key], marching=marching)
            ranks[key] = defend, max(minimum, (defend * ratio + 99) // 100)
        if shortlist:
            return {key: ranks[key] for key in sorted(ranks, key=lambda k: (ranks[k][1], k))[:3]}
        return ranks

    def priority_targets(self, owner, targets):
        requested = diplomacy.requested_target(self.state, owner)
        if requested in targets:
            return {requested}, requested
        if self.state.player != owner and historical_campaigns.allied(self.state, self.state.player, owner):
            support = [key for key in targets
                       if (joint := self.game._allied_attack_info(self.state, self.state.cities[key], owner))
                       and joint['faction'] == self.state.player and joint['remaining']]
            if support:
                return set(support), min(support)
        return historical_campaigns.priority_targets(self.state, owner, targets)

    def objective(self, owner, preferred=None):
        # Neither evaluating columns nor ranking destinations commits orders.
        from .travel import reading_marches
        with reading_marches(self.game, self.state):
            return self._objective(owner, preferred)

    def _objective(self, owner, preferred):
        from . import dynamic_diplomacy
        approaches = self.attack_approaches(owner)
        targets = sorted(approaches)
        priority, first = self.priority_targets(owner, targets)
        if priority:
            targets = sorted(priority)
        elif preferred in targets:
            targets = [preferred]
        available = self.attack_slots(owner)
        books = command_books.remaining(self.state, owner) // command_books.cost('depart')
        if self._resuming_shared_attack_budget():
            # Finish a paused old AI queue under the allowance it has already used.
            books = min(books, available)
        limit = min(self.settings['max_attack_sources'], books) if available else 0
        winners, potential = [], []
        recovery_quote = None
        deferred = []
        occupied = []
        if logistics_strategy.occupancy_budget(self.state):
            from . import occupation_budget
            if owner not in self.occupation:
                self.occupation[owner]=occupation_budget.record(self,owner,self.economy_plan(owner))
            occupied=self.occupation[owner]
        historical_targets = set()
        hostile_approaches = defaultdict(set)
        if self.recovery_v211:
            # A dated campaign order and an active attack on the staging city
            # each establish a reason to join an existing conflict.
            historical_targets,_=historical_campaigns.priority_targets(self.state,owner,targets)
            for march in self.state.extension['travel']['marches']:
                if (march['kind']=='attack' and march['owner']!=owner
                        and not historical_campaigns.allied(self.state,owner,march['owner'])
                        and not march['supply']['retreat_requested']):
                    hostile_approaches[march['source']].add(march['target'])
        defenses = self.target_strengths(targets)
        for key in targets:
            target = self.state.cities[key]
            defend, required = defenses[key]
            diplomacy_cost = 0 if priority else dynamic_diplomacy.attack_cost(self.state, owner, target.owner)
            joint = self.game._allied_attack_info(self.state, target, owner)
            potential.append((defend, -target.grain, target.id))
            options = [o for city in approaches[key] if command_books.can_spend(self.state, owner, 'depart')
                       and (o := self.attack_option(city, target)) is not None]
            options.sort(key=lambda o: (-o['survivors'], o['quote']['days'], o['source']))
            # Limit enumeration to the six strongest approaches, then at most
            # three legal armies. This keeps a large campaign's plan bounded.
            if self.reserve_policy and not self.endgame and not priority and not joint and defend:
                # Avoid costly consolidation wars against defended final seats.
                # No immunity, extra troops or changes to battle resolution.
                seats = self.holdings[target.owner]
                if 0 < seats <= 2 and self.holdings[owner] > seats:
                    required = max(required, (defend * (225 if seats == 1 else 175) + 99) // 100)
            for size in range(1, limit+1):
                feasible = []
                for members in combinations(options[:6], size):
                    if joint and sum(len(o['officers']) for o in members) > joint['remaining']:
                        continue
                    power = sum(o['survivors'] for o in members) + (joint['troops'] if joint else 0)
                    if power < required:
                        continue
                    orders = self.schedule(members)
                    if not orders:
                        continue
                    # Delayed columns use their actual departure month's
                    # routes, including any changed seasonal travel time.
                    scheduled = [(o, self.quote(self.state.cities[o['source']], target,
                        o['mode'], adjacent=True, departure=o['departure_turn'], officers=o['officers'])) for o in orders]
                    days = sum(winter_travel.quote_days(self.game,self.state,quote) for _, quote in scheduled)
                    supply = sum(march_grain(self.state, order['officers'], quote, game=self.game)
                                 for order, quote in scheduled)
                    score = min(power-required,required//3)-days*3-supply*2//grain_units.amount(1)+min(200,target.gold//20+target.grain//grain_units.amount(200))
                    if self.recovery_v211:
                        if recovery_quote is None:
                            # Use the post-relief resources and the currently valid
                            # campaign-wide commitments at this decision boundary.
                            recovery_quote=war_recovery.Forecast(self.game,self.state,owner)
                        columns=[(order['source'],
                                  sum(self.state.officers[i].troops for i in order['officers']),
                                  self.war_budget(self.state.cities[order['source']],target,order['officers'],route)['immediate'])
                                 for order,route in scheduled]
                        risk=recovery_quote.assess(columns,target=target.id)
                        necessity=('existing_campaign' if target.id in historical_targets
                                   else 'existing_allied_battle' if joint and joint['troops']
                                   else 'countering_incoming_attack' if any(
                                       key in hostile_approaches.get(target.id,()) for key,_,_ in columns)
                                   else None)
                        necessary=necessity is not None
                        attack,prepare=war_recovery.action_score(power-required,required,risk['multiplier'],
                            risk['other_fronts']+risk['overlapping_fronts'],risk.get('source_grain_pressure',0),
                            necessary=necessary)
                        occupation_pressure = max((row['local_risk'] for row in occupied
                            if row['city'] not in {entry['city'] for entry in risk['cities']}),default=0)
                        if occupation_pressure and not necessary:
                            # Compare present exposure with the existing preparation
                            # score. It never becomes a second requisition.
                            prepare=max(prepare,war_recovery.OBJECTIVE_SCALE-25+occupation_pressure)
                        decision=dict(owner=owner,target=target.id,sources=[c[0] for c in columns],
                            plan_id=f'{owner}:{self.state.turn}:{target.id}',necessary=necessary,necessity=necessity,
                            **({'occupation_pressure':occupation_pressure}
                               if logistics_strategy.occupancy_budget(self.state) else {}),
                            attack_score=attack,prepare_score=prepare,recovery=risk)
                        if not necessary and attack<prepare:
                            deferred.append((prepare-attack,target.id,decision))
                            logistics_strategy.observe('war_recovery',self.state,result='prepare',**decision)
                            continue
                        score += (attack-prepare)*3
                        logistics_strategy.observe('war_recovery',self.state,result='eligible',**decision)
                    elif self.adaptive:
                        risk = sum(self.war_budget(self.state.cities[order['source']],target,order['officers'],route)
                                   ['recovery_risk'] for order,route in scheduled)
                        score -= risk // 2
                    feasible.append((diplomacy_cost-score, size, target.id, tuple(o['source'] for o in members), orders))
                if feasible:
                    # Do not send a second column merely to overrun an empty
                    # city that one legal army can already take safely.
                    winners.extend(feasible)
                    break
        if winners:
            self.recovery_wait.pop(owner,None)
            best = min(winners, key=lambda row: (row[2] != first, *row[:4]))
            return best[2], best[4]
        if deferred:
            _, target, decision = min(deferred,key=lambda row:row[:2])
            self.recovery_wait[owner]=decision['recovery']['cities']
            logistics_strategy.observe('war_recovery',self.state,result='deferred',**decision)
            return target,[]
        self.recovery_wait.pop(owner,None)
        if first:
            return first, []
        return (min(potential)[2] if potential else None), []

    def plan(self, owner):
        plans = self.state.extension['ai_strategy']
        old = plans.get(owner)
        turn = self.state.turn
        if old and old['last_turn'] == turn:
            return old
        target = self.state.cities.get(old['target']) if old else None
        valid = target and not protected(owner,target.id) and target.owner != owner and not historical_campaigns.attack_blocked(self.state, owner, target.owner)
        if valid:
            pending = []
            active = {m['id'] for m in self.state.extension['travel']['marches']}
            for order in old['orders']:
                if order['march_id'] is not None:
                    if order['march_id'] in active:
                        pending.append(order)
                    continue
                city = self.state.cities.get(order['source'])
                if city and city.owner == owner and all(i in self.available(city) for i in order['officers']):
                    pending.append(order)
            old['orders'] = pending
            launched = any(o['march_id'] is not None for o in pending)
            if pending and (turn <= old['arrival_turn'] or launched and turn <= old['arrival_turn']+1):
                old['last_turn'] = turn
                return old
            if turn < old['review_turn']:
                target, orders = self.objective(owner, None if self.endgame else old['target'])
                old.update(target=target, orders=orders, last_turn=turn,
                           arrival_turn=orders[0]['arrival_turn'] if orders else None)
                return old
        target, orders = self.objective(owner)
        current = dict(target=target, created_turn=turn, last_turn=turn,
            review_turn=turn+self.settings['plan_horizon_turns'],
            arrival_turn=orders[0]['arrival_turn'] if orders else None, orders=orders)
        plans[owner] = current
        return current

    def support_frontline(self, owner, plan):
        """Provision a threatened border before spending books on routine work."""
        if 'logistics' not in self.state.extension or owner in self.front_supply_checked:
            return
        pending = [order for order in plan['orders'] if order['march_id'] is None]
        due = sum(order['departure_turn'] <= self.state.turn for order in pending)
        if command_books.remaining(self.state, owner) <= due:
            return
        self.front_supply_checked.add(owner)

        from . import logistics
        requests = []
        recovery = {row['city']:row for row in self.recovery_wait.get(owner,()) if row['grain_gap'] or row['gold_gap']}
        occupied={row['city']:row for row in self.occupation.get(owner,()) if row['next_grain_gap']}
        sources = {order['source'] for order in pending} | set(recovery) | set(occupied)
        marching = self.game._march_ids(self.state)
        for city in logistics._fronts(self.game, self.state, owner):
            if not self.available(city, marching=marching):
                continue
            ids = self.defenders(city, marching=marching)
            troops = sum(self.state.officers[ident].troops for ident in ids)
            gold_goal, grain_goal = military_budget.frontline_stocks(troops, len(ids))
            if city.id in recovery:
                grain_goal=max(grain_goal,city.grain+recovery[city.id]['grain_gap'])
                gold_goal=max(gold_goal,city.gold+recovery[city.id]['gold_gap'])
            if city.id in occupied:
                grain_goal=max(grain_goal,city.grain+occupied[city.id]['next_grain_gap'])
            gold, grain = logistics.supply_shortages(self.state, city, gold_goal, grain_goal)
            if gold >= 100 or grain >= grain_units.amount(300):
                shortage = gold * 100 // gold_goal + grain * 100 // grain_goal
                requests.append((city.id not in sources, -shortage, city.id, gold_goal, grain_goal))

        protected = {ident for order in pending for ident in order['officers']}
        protected.add(self.state.extension['leaders'].get(owner))
        if self.adaptive and logistics_strategy.pressure(self.state,'factions',owner,True,write=False) >= 3:
            requests.sort(key=lambda row: (row[0], not self.economy_plan(owner).budgets[row[2]]['threatened'], *row[1:]))
        else:
            requests.sort()
        for _, _, key, gold, grain in requests:
            if self.coordinated_transport:
                transport_coordination.request(
                    self.state, owner, key, grain, gold, self.settings['max_route_turns'],
                    purpose='front_defence' if key in recovery or key in occupied else 'front_reserve')
                continue
            if logistics.dispatch_ai_supply(self.game, self.state, self.state.cities[key], gold, grain,
                                            protected_officers=protected, require_return=True,
                                            max_turns=self.settings['max_route_turns'],
                                            **({'economy_plan':self.economy_plan(owner)} if self.v21 else {})):
                return

    def support_endgame(self, owner, plan):
        """Fund or reinforce one viable front while no attack is ready."""
        if (not self.endgame or plan['orders'] or not self.budget or owner in self.support_checked
                or owner in self.recovery_wait):
            return
        self.support_checked.add(owner)
        from . import ai_rally, logistics
        from .battle_supply import BUDGET_DAYS

        approaches = self.attack_approaches(owner)
        priority, first = self.priority_targets(owner, sorted(approaches))
        targets = sorted(priority or approaches)
        requests, fronts = [], []
        max_columns = min(self.settings['max_attack_sources'], self.budget)
        for key in targets:
            target = self.state.cities[key]
            required = self.attack_requirement(target)
            ready = sorted(((option['survivors'], source.id) for source in approaches[key]
                            if (option := self.attack_option(source, target)) is not None), reverse=True)
            power = sum(strength for strength, _ in ready[:max_columns])
            if power < required:
                fronts.append((key != first, (required-power)*100//required, key != plan['target'], key))
            if 'logistics' not in self.state.extension:
                continue
            for source in approaches[key]:
                option = self.attack_option(source, target, require_grain=False)
                if option is None:
                    continue
                grain = march_grain(self.state, option['officers'], option['quote'], game=self.game)
                budget=self.war_budget(source,target,option['officers'],option['quote'])
                if budget is not None and not budget['safe_return']:
                    continue
                goal=budget['required_grain'] if budget is not None else grain
                gold=budget['required_gold'] if budget is not None else 0
                if source.grain>=goal and source.gold>=gold:
                    continue
                supporting = [strength for strength, city_id in ready if city_id != source.id]
                if option['survivors'] + sum(supporting[:max_columns-1]) >= required:
                    ids = option['officers']
                    troops = sum(self.state.officers[ident].troops for ident in ids)
                    total_grain = goal if budget is not None else grain+required_grain(troops,len(ids),BUDGET_DAYS)
                    requests.append((key != first, option['quote']['days'], total_grain-source.grain,
                                     key, source.id, total_grain,gold))

        for _, _, _, key, source_id, grain,gold in sorted(requests):
            source = self.state.cities[source_id]
            if self.coordinated_transport:
                transport_coordination.request(self.state, owner, source_id, grain, gold,
                                               self.settings['max_route_turns'], purpose='military_candidate', target=key)
                continue
            if (not any(logistics.supply_shortages(self.state,source,gold,grain))
                    or logistics.dispatch_ai_supply(self.game,self.state,source,gold,grain,
                                                    max_turns=self.settings['max_route_turns'],
                                                    **({'economy_plan':self.economy_plan(owner)} if self.v21 else {}))):
                plan['target'] = key
                return

        for _, _, _, key in sorted(fronts):
            target = self.state.cities[key]
            fronts_for_target = {source.id for source in approaches[key]}
            for donor in sorted(self.state.cities.values(), key=lambda city: city.id):
                if (donor.owner == owner and donor.id not in fronts_for_target
                        and any(city.id in fronts_for_target for city in self.neighbors(donor))
                        and ai_rally.reinforce(self, donor, target)):
                    plan['target'] = key
                    return

    def issue_attack(self, city, target, ids, mode, budget, *, order=None, leading=False, commissioned=False):
        reserve = budget['immediate'] - budget['outbound'] if budget is not None else None
        if self.state.extension.get('terrain_march') and budget is not None:
            # The sortie also carries its return and safety stocks. Reprice
            # until the actual column and quoted reserve agree. A cycle or an
            # unaffordable price invalidates only this order, before spending.
            seen = set()
            while reserve not in seen:
                seen.add(reserve)
                route = self.quote(city,target,mode,adjacent=True,officers=ids,stores=reserve)
                if not self.safe(route,ids):
                    raise UnavailableColumn('行軍條件已變更。')
                budget = self.war_budget(city,target,ids,route)
                if not budget['can_depart']:
                    raise UnavailableColumn('出征補給不足。')
                revised = budget['immediate']-budget['outbound']
                if revised == reserve:
                    break
                reserve = revised
            else:
                raise UnavailableColumn('無法安排出征補給。')
            if order and self.state.turn+winter_travel.quote_turns(self.game,self.state,route)>order['arrival_turn']:
                raise UnavailableColumn('無法按期會師。')
        stock = budget['immediate'] if budget is not None and army_ration_budget.supported(self.state) else None
        self.game._queue_march(self.state, city, target, ids, 'attack', mode,
                               battle_grain=reserve, march_stock=stock, leading_offensive=leading)
        if commissioned:  # A paid player-phase departure, outside the AI queue and report.
            return
        fields = self.state.extension
        if order is not None:
            if self.v21 and budget is not None:
                order['provision'] = budget['immediate']
            order['officers'] = ids
            order['march_id'] = fields['travel']['counter']
        # Leading campaigns use the paid departure receipts. The regular
        # quota only limits departures selected by the ordinary planner.
        if not leading:
            if self._resuming_shared_attack_budget():
                fields['ai_attacks'] += 1
            else:
                if type(fields['ai_attacks']) is int:
                    fields['ai_attacks'] = {}
                attacks = fields['ai_attacks']
                attacks[city.owner] = attacks.get(city.owner, 0) + 1
        elif target.owner == self.state.player:
            march = fields['travel']['marches'][-1]
            self.game._emit_event(self.state, 'ai_campaign', city_ids=[target.id], factions=[city.owner],
                details=dict(target=target.id, sources=[city.id], arrival_turn=march['arrival_turn'], coordinated=False))
        self.game._report_ai(self.state, city, 'attack', target.id)

    def leading_attack(self, owner, cities, targets):
        """Handle this faction's eligible fronts once in the strategic phase."""
        if not military_budget.stocked_for_turns(self.game, self.state, cities, LEADING_FACTION_SUPPLY_TURNS):
            return None
        fronts = self.attack_approaches(owner, sources=cities)
        opponents = {self.state.cities[key].owner for key in fronts}
        rivals = {opponent for opponent in opponents if targets.get(opponent, self.state.turn+1) <= self.state.turn
                  and leading_attack_allowed(self.state, owner, opponent)}
        approaches = {key: sources for key, sources in fronts.items() if self.state.cities[key].owner in rivals}
        if not approaches:
            return None
        from .leading_offensives import OffensiveTurn

        self.state.extension['ai_strategy'].pop(owner, None)
        self.economy_plans.pop(owner, None)
        fronts = OffensiveTurn(self, owner, cities, approaches).run()
        self.economy_plans.pop(owner, None)
        self.grain_outlooks.pop(owner, None)
        return fronts

    def depart(self, city, plan):
        for order in list(plan['orders']):
            if order['source'] != city.id or order['march_id'] is not None:
                continue
            if order['departure_turn'] > self.state.turn:
                return True  # Hold this city's column for the agreed arrival.
            if not self.attack_slots(city.owner) or not command_books.can_depart(self.state, city.id):
                plan['orders'].remove(order)
                continue
            target = self.state.cities.get(order['target'])
            ids = order['officers']
            joint = self.game._allied_attack_info(self.state, target, city.owner) if target else None
            if joint:
                ids = ids[:joint['remaining']]
            quote = self.quote(city, target, order['mode'], adjacent=True, officers=ids) if target else None
            usable = (ids and target and not protected(city.owner,target.id) and target.owner != city.owner
                      and not historical_campaigns.attack_blocked(self.state, city.owner, target.owner)
                      and not defensive_coalitions.waiting(self.state, city.owner, target.owner)
                      and all(i in self.army(city,target.id) for i in ids))
            budget=self.war_budget(city,target,ids,quote) if usable and quote is not None else None
            if (not usable or not self.safe(quote,ids) or not self.provisioned(city, ids, quote)
                    or budget is not None and not budget['can_depart']
                    or self.state.turn+winter_travel.quote_turns(self.game,self.state,quote) > order['arrival_turn']):
                plan['orders'].remove(order)
                continue
            if self.state.turn+winter_travel.quote_turns(self.game,self.state,quote) < order['arrival_turn']:
                order['departure_turn'] = order['arrival_turn']-winter_travel.quote_turns(self.game,self.state,quote)
                return True
            try:
                self.issue_attack(city, target, ids, order['mode'], budget, order=order)
            except UnavailableColumn:
                plan['orders'].remove(order)
                continue
            return True
        return False

    def reinforce(self, city, plan):
        marching = self.game._march_ids(self.state)
        if self.threat(city, marching=marching):
            return False
        ids = self.army(city, transfer=True, marching=marching)
        if not ids:
            return False
        garrison_policy = logistics_strategy.enabled(self.state, logistics_strategy.GARRISON)
        economy = self.economy_plan(city.owner) if garrison_policy else None
        chronic = garrison_policy and logistics_strategy.pressure(self.state, 'cities', city.id, True, write=False) >= 3
        destinations = []
        stage_missing = {}
        # One read of the current defensive fronts. A later order can add
        # a march or change access, so neither index survives this call.
        eligible = []
        enemies = {}
        arrivals = defaultdict(list)
        for march in self.state.extension['travel']['marches']:
            if march['owner'] == city.owner:
                arrivals[march['target']].append(march)
        for target in self.state.cities.values():
            if target.id == city.id or target.owner != city.owner:
                continue
            for neighbor in self.neighbors(target):
                if neighbor.owner == city.owner:
                    continue
                if plan['target'] and not chronic and neighbor.id != plan['target']:
                    continue
                if neighbor.owner not in enemies:
                    enemies[neighbor.owner] = not historical_campaigns.allied(
                        self.state, city.owner, neighbor.owner)
                if enemies[neighbor.owner]:
                    break
            else:
                continue
            incoming = arrivals.get(target.id, ())
            inbound = sum(len(m['officers']) for m in incoming)
            if garrison_policy:
                finance = economy.budgets[target.id]
                inbound_troops = sum(self.state.officers[ident].troops for m in incoming for ident in m['officers'])
                support = finance['sustainable_combined'] - self.strength(target, marching=marching) - inbound_troops
                if support<=0 and not finance['threatened']:
                    continue
                if finance['zero_in'] is not None and finance['zero_in'] <= 3:
                    continue
            else:
                support = None
            room = self.game.catalog.rules.city_officer_capacity-self.game._city_occupancy(self.state,target)-inbound
            if room <= 0:
                continue
            eligible.append((target, room, support))
        self.reinforcement_quotes(city, [target for target, _, _ in eligible])
        from . import staging_supply
        with staging_supply.comparing_columns(self.game, self.state):
            for target, room, support in eligible:
                for mode in ('land','fastest'):
                    quote = self.quote(city,target,mode,adjacent=False)
                    chosen = []
                    if quote:
                        for ident in ids:
                            if len(chosen) >= min(3, room):
                                break
                            candidate = chosen + [ident]
                            troops = sum(self.state.officers[officer].troops for officer in candidate)
                            threatened = economy is not None and economy.budgets[target.id]['threatened']
                            if support is not None and not threatened and troops>support:
                                continue
                            if self.provisioned(city,candidate,quote):
                                chosen = candidate
                            elif (logistics_strategy.staging(self.state) and not chosen and len(quote['routes'])>1
                                  and self.safe(quote,candidate)):
                                loaded,stops=staging_supply.assess(self.game,self.state,city,candidate,quote,economy.budgets)
                                if loaded<=staging_supply.available(self.state,city):
                                    for stop in stops:
                                        gap=stop['required']-stop['reserved']
                                        if gap:
                                            order=(stop['arrival'],stop['city'],gap)
                                            stage_missing.setdefault(stop['city'],order)
                    if chosen and self.safe(quote,chosen):
                        destinations.append((self.strength(target)-self.threat(target),winter_travel.quote_days(self.game,self.state,quote),target.id,mode,chosen))
        if not destinations:
            if stage_missing and self.prepare_checkpoint(city.owner,stage_missing,economy):
                return True
            return False
        _,_,key,mode,chosen = min(destinations,key=lambda row:row[:4])
        if self.state.extension.get('terrain_march'):
            actual = self.quote(city,self.state.cities[key],mode,adjacent=False,officers=chosen)
            if not self.safe(actual,chosen) or not self.provisioned(city,chosen,actual):
                return False
        kwargs = {'staging_budgets':economy.budgets} if logistics_strategy.staging(self.state) else {}
        try:
            self.game._queue_march(self.state,city,self.state.cities[key],chosen,'transfer',mode,**kwargs)
        except GameError:
            if not kwargs:
                raise
            return False
        if kwargs:
            self.economy_plans.pop(city.owner,None)
        self.game._report_ai(self.state,city,'transfer',key)
        return True

    def prepare_checkpoint(self,owner,missing,economy):
        """Fund one real checkpoint before trying the route again."""
        from . import escort_planning, facilities, logistics
        if owner in self.staging_checked:
            return False
        self.staging_checked.add(owner)
        when,key,grain=min(missing.values())
        city=self.state.cities[key]
        if city.owner!=owner:
            return False
        protected=escort_planning.assigned_to_war(self.state,city)
        gap=grain
        result='deferred'
        # Existing convoys must arrive before the quoted departure plus its
        # first leg. Later deliveries never count as immediate inventory.
        eta=max(1,(when-(self.state.turn-1)*10+9)//10)
        scheduled=sum(x for t,(_,_,x) in enumerate(economy.cities[key].timeline,1) if t<=eta)
        if scheduled>=grain:
            result='awaiting_transport'
        elif self.coordinated_transport:
            transport_coordination.request(self.state, owner, key, city.grain + grain, 0, eta,
                                           purpose='military_candidate')
            result='coordination_requested'
        elif facilities._ready(self.state,owner) and command_books.can_spend(self.state,owner,'trade_grain'):
            budget=economy.budgets[key]
            offer=facilities.emergency_quote(self.game,self.state,city,grain)
            actor=next((i for i in self.available(city) if i not in protected and
                facilities._resident(self.game,self.state,city,i,working=True,unused=True,healthy=True)),None)
            if actor is not None and offer['grain'] and city.gold-offer['gold']>=budget['wage_gold']:
                receipt=facilities.buy_emergency_grain(self.game,self.state,key,actor,owner,grain)
                gap-=receipt['grain']
                result='market_purchase'
        if result=='deferred':
            floor=economy.budgets[key]['minimum_export_floor']
            if logistics.dispatch_ai_supply(self.game,self.state,city,0,max(floor,city.grain)+grain,
                    require_return=True,protected_officers=protected,max_turns=eta,economy_plan=economy):
                result='transport_dispatched'
        logistics_strategy.observe('staging_preparation',self.state,owner=owner,city=key,
                                   expected_tick=when,grain_required=grain,gap=gap,result=result)
        if result in {'market_purchase','transport_dispatched'}:
            self.economy_plans.pop(owner,None)
            self.grain_outlooks.pop(owner,None)
            return True
        return False

    def record_pressure(self, owner, *, leading=False):
        state = self.state
        _, shortages = self.grain_outlook(owner)
        pressure = bool(grain_relief.imminent_shortages(shortages)) or any(
            row['threatened'] for row in self.economy_plan(owner).budgets.values())
        strategy = state.extension['ai_strategy'].get(owner, {})
        effective = any(order['march_id'] is not None for order in strategy.get('orders', ()))
        if leading and not effective:
            effective = any(row['owner'] == owner and row['kind'] == 'attack'
                and row['departure_turn'] == state.turn for row in state.extension['travel']['marches'])
        effective = effective or any(
            report['owner'] == owner and report['turn'] == state.turn and
            report['kind'] == 'transport_departed' and report['details']['grain'] > 0
            for report in state.extension['logistics']['reports']
            if report['target'] not in shortages)
        return logistics_strategy.pressure(state,'factions',owner,pressure and not effective)

    def prepare(self, city):
        if 'domestic' in self.state.extension:
            # Both sides allocate through the appointed military official at
            # faction-turn end, after reserved frontline cargo has departed.
            # Do not run the older AI-only, fee-charging partial top-up first.
            return
        # Allocation never creates soldiers. Retain a local reserve on an
        # exposed front instead of draining its whole pool into the expedition.
        guard = min(city.reserves,self.settings['min_guard_troops']) if self.threat(city) else 0
        for ident in sorted(self.available(city),key=lambda i:(self.state.officers[i].troops,ref_sort_key(i))):
            officer = self.state.officers[ident]
            amount = min(80,max(0,city.reserves-guard),max(0,600-officer.troops))
            if amount and city.gold >= 4 and city.grain >= grain_units.amount(8):
                officer.troops += amount;city.reserves -= amount;city.gold -= 4;city.grain -= grain_units.amount(8)

    def personnel_or_recruit(self, city):
        x, r = self.state.extension, self.game.catalog.data['rules']
        ids = self.available(city)
        free = self.game._free_candidates(self.state,city)
        if free and x.get('civic_affairs', {}).get('version') == 4 and city.owner != self.state.player:
            from . import local_finance, payroll
            new_pay = payroll.wage_pair(self.state.officers[min(free, key=ref_sort_key)])[0]
            if not local_finance.can_expand(self.state, city, payroll.monthly_due(self.state, city)['gold']
                                            + new_pay, r['recruit_officer_gold']):
                free = []
        if ids and free and self.game._city_occupancy(self.state,city)<self.game.catalog.rules.city_officer_capacity and city.gold>=r['recruit_officer_gold']:
            actor = min((self.state.officers[i] for i in ids),key=lambda o:(-o.profile.virtue,-o.profile.intellect,ref_sort_key(o.runtime_id)))
            ident = min(free,key=ref_sort_key)
            target = self.state.officers[ident]
            from . import domestic, officer_bonds
            chance = domestic.personnel_chance(actor,target,'recruit_officer',state=self.state)
            command_books.spend(self.state,city,'recruit_officer');city.gold -= r['recruit_officer_gold']
            x['officer_actions'][str(actor.runtime_id)] = self.state.turn
            if self.state.rng.next()%100 < chance:
                officer_bonds.allegiance(self.state,actor.runtime_id,ident)
                target.faction_id = city.owner
                leader = self.state.officers[x['leaders'][city.owner]]
                target.loyalty = recruitment_loyalty(leader.profile.virtue,target.loyalty)
                officer_relations.apply(self.game,self.state,ident)
                city.roster.officer_ids.append(ident);x['free_locations'].pop(str(ident),None)
                x['officer_actions'][str(ident)] = self.state.turn
            self.game._report_ai(self.state,city,'recruit_officer',str(ident))
            return
        clerks = sorted((p for p in x['civil_staff']['people'].values()
            if p['city'] == city.id and p['owner'] == city.owner and p['working'] and p['health'] > 0),
            key=lambda p:(-p['profile']['virtue'],-p['profile']['intellect'],p['id']))
        if clerks and free and self.game._city_occupancy(self.state,city)<self.game.catalog.rules.city_officer_capacity and city.gold>=r['recruit_officer_gold']:
            ident = min(free,key=ref_sort_key)
            self.game._staff_recruit_for_owner(self.state,city,clerks[0]['id'],ident,city.owner)
            self.game._report_ai(self.state,city,'staff_recruit',str(ident))
            return
        ledger = x['civil_staff']['cities'].get(city.id)
        if ledger and ledger['candidate'] and city.gold >= civil_staff.RULES['hire_gold']:
            staff_id = ledger['candidate']['id']
            try:
                civil_staff.hire(self.game,self.state,city.id,staff_id,city.owner)
            except GameError:
                pass
            else:
                self.game._report_ai(self.state,city,'hire_staff',staff_id)
                return
        if (ids or clerks) and city.reserves<200 and city.gold>=r['recruit_gold_per_100'] and city.grain>=grain_units.amount(r['recruit_grain_per_100']):
            city.reserves += r['recruit_per_action'];self.state.soldiers['recruited'] += r['recruit_per_action']
            command_books.spend(self.state,city,'recruit');city.gold -= r['recruit_gold_per_100'];city.grain -= grain_units.amount(r['recruit_grain_per_100'])
            self.game._report_ai(self.state,city,'recruit_soldiers')
            return
        candidates = self.game._persuadable(self.state,city)
        if ids and candidates and self.game._city_occupancy(self.state,city)<self.game.catalog.rules.city_officer_capacity and city.gold>=r['persuade_officer_gold'] and not any(report['turn']==self.state.turn and report['action']=='persuade_officer' for report in x['ai_reports']):
            actor = min((self.state.officers[i] for i in ids),key=lambda o:(-o.profile.virtue,ref_sort_key(o.runtime_id)))
            ident = min(candidates,key=lambda i:(self.state.officers[i].loyalty,ref_sort_key(i)))
            self.game._attempt_defection(self.state,city,actor,ident)
            self.game._report_ai(self.state,city,'persuade_officer',str(ident))
            self.game._reconcile_factions(self.state)
            self.quotes.clear()


def _open_ai_queue(campaign, state):
    # Before opening any strategic caches. Resuming a suspended queue skips this pass.
    from . import disaster_response
    from .travel import reading_marches
    if disaster_response.enabled(state):
        disaster_response.run_ai(campaign, state)
    if state.extension.get('public_granary', {}).get('version') == 2:
        from . import granary_response
        granary_response.run_ai(campaign, state)
    priority = {owner: rank for rank, owner in enumerate(historical_campaigns.priority_factions(state))}

    def order(owner):
        return priority.get(owner, len(priority)), owner

    owners = {city.owner for city in state.cities.values() if city.owner not in (state.player, 'neutral')}
    planner = StrategicAI(campaign, state)
    council = None
    for owner in sorted(owners, key=order):
        if council is None:
            council = diplomacy_ai.Council(planner)
        with reading_marches(campaign, state):
            proposals = diplomacy_ai.orders(planner, owner, council=council)
        for payload in proposals:
            try:
                # This private proposal already checked the ally's route, troops
                # and provision. The command still rechecks the live diplomatic rules.
                diplomacy.execute(campaign, state, payload, owner, qualified_attack=True)
            except GameError:
                continue
            # A successful order can change borders, treaties or available forces.
            council = None
            if state.phase != 'ai':
                return
            if planner.v21 or (planner.small_realms and payload['action']=='surrender'):
                # A treaty or surrender can change holdings, available
                # officers and transit permissions inside the same AI phase.
                planner = StrategicAI(campaign,state)
            else:
                planner.quotes.clear()
            break

    # Review once, after relief and diplomacy, before the city planner takes
    # its roster/treasury snapshot. Resumed queues never spend a second book.
    if state.day == 1 and 'civic_affairs' in state.extension:
        from . import civic_affairs
        civic_affairs.mobilize(campaign, state)
    if state.day == 21 and 'households' in state.extension:
        from . import family_ai
        family_ai.review(campaign, state)
    x = state.extension
    x['ai_queue'] = [city.id for city in sorted(state.cities.values(), key=lambda city: (*order(city.owner), city.id))
                     if city.owner not in (state.player, 'neutral')]
    x['ai_cursor'] = 0
    x['ai_attacks'] = {}


def run(campaign, state, payload):
    if state.phase != 'ai' or payload.get('turn') != state.turn:
        raise GameError('当前不是待处理的电脑回合。')
    # Resuming an interrupted city queue must not repeat this turn's diplomacy.
    if not state.extension['ai_queue']:
        from . import strategy
        from . import ai_garrison
        ai_garrison.relieve(campaign, state)
        strategy.plan(campaign, state)
        historical_campaigns.dispatch_frontier_sorties(campaign, state)
        _open_ai_queue(campaign, state)
        if state.phase != 'ai':
            return
    x = state.extension
    if x.get('strategy_council',{}).get('pacts'):
        from . import strategy_alliance
        strategy_alliance.advance(campaign,state,StrategicAI(campaign,state))
    ai = StrategicAI(campaign,state)
    campaigns = defensive_coalitions.campaigns(state)
    leading = leading_faction_cities(state) if campaigns and ai.budget and not ai._resuming_shared_attack_budget() else {}
    offensive_fronts = {}
    has_domestic = 'domestic' in x
    escort_checked = set()
    relief_done = {state.cities[key].owner for key in x['ai_queue'][:x['ai_cursor']] if key in state.cities}
    defended = set(relief_done)
    defence_fronts = {}
    shadow = transport_coordination.shadowing(state)
    shadow_done = set(relief_done)
    road_done = set(relief_done) if x.get('route_safety_mode')=='full' else None
    if has_domestic:
        from .domestic import prepare_ai, prioritize_grain
        from . import logistics
        opening = logistics.opening_fronts(campaign, state) if "logistics" in x else None
        for owner in sorted(campaign.catalog.factions):
            if owner != state.player:
                prepare_ai(campaign, state, owner, opening=opening)
        del opening
    while x['ai_cursor'] < len(x['ai_queue']):
        key = x['ai_queue'][x['ai_cursor']];x['ai_cursor'] += 1
        city = state.cities.get(key)
        if city is None or city.owner in (state.player,'neutral'):
            continue
        if city.owner in offensive_fronts:
            continue
        idle = {}
        if ai.coordinated_transport or shadow and city.owner not in shadow_done:
            transport_coordination.run(campaign, state, city.owner, 'urgent', idle_plans=idle)
            if shadow:
                shadow_done.add(city.owner)
        if not command_books.can_spend(state,city.owner):
            continue
        if city.owner in idle and city.owner not in relief_done:
            ai.economy_plans[city.owner] = idle[city.owner]
        if not ai.coordinated_transport and logistics_strategy.staging(state) and city.owner not in escort_checked:
            from . import escort_planning
            escort_checked.add(city.owner)
            if any(row['owner']==city.owner for row in state.extension['travel']['marches']):
                if escort_planning.prepare(campaign,state,city.owner,ai.economy_plan(city.owner)):
                    ai.economy_plans.pop(city.owner,None)
                    ai.grain_outlooks.pop(city.owner,None)
        outlook = ai.grain_outlook(city.owner)
        if (ai.v21 or ai.granary or ai.coordinated_transport) and has_domestic and city.owner not in relief_done:
            # Coordinated relief without a shortage only retags the same
            # physical stock. Requests or investments require a new quote.
            repriced = not (ai.coordinated_transport and (ai.v21 or ai.granary)) or bool(outlook[1])
            outlook = prioritize_grain(campaign, state, city.owner, outlook,
                                        economy_plan=ai.economy_plan(city.owner))
            relief_done.add(city.owner)
            ai.grain_outlooks[city.owner] = outlook
            if repriced:
                ai.economy_plans.pop(city.owner, None)
            if outlook[1]:
                from . import friendly_trade
                if friendly_trade.emergency_purchase(ai, city.owner, outlook[1]):
                    outlook = ai.grain_outlook(city.owner)
                    if not command_books.can_spend(state, city.owner):
                        continue
            if not ai.coordinated_transport and winter_weather.stage(state)>=5:
                from . import winter_strategy
                winter_strategy.prepare(ai,city.owner)
        if road_done is not None and city.owner not in road_done:
            from . import route_safety
            road_done.add(city.owner)
            if route_safety.open_ai(campaign,state,city.owner):
                ai.economy_plans.pop(city.owner,None)
                ai.grain_outlooks.pop(city.owner,None)
                outlook=ai.grain_outlook(city.owner)
        if campaigns and city.owner not in defended:
            defended.add(city.owner)
            threats = {attacker: row['targets'].get(city.owner, min(row['targets'].values()))
                       for attacker, row in campaigns.items() if city.owner in row['members']}
            if threats:
                books = command_books.remaining(state, city.owner)
                defence_fronts[city.owner] = defensive_coalitions.defend(ai, city.owner, threats)
                if command_books.remaining(state, city.owner) != books:
                    ai.grain_outlooks.pop(city.owner, None)
                    outlook = ai.grain_outlook(city.owner)
        holdings = leading.pop(city.owner, None)
        if holdings and city.owner in campaigns and any(t <= state.turn for t in campaigns[city.owner]['targets'].values()):
            fronts = ai.leading_attack(city.owner, holdings, campaigns[city.owner]['targets'])
            if state.phase != 'ai':
                return
            if fronts is not None:
                offensive_fronts[city.owner] = fronts
                continue
        if outlook[0] is not None and not ai.military_budget:
            if has_domestic and city.owner not in relief_done:
                prioritize_grain(campaign, state, city.owner, outlook)
                relief_done.add(city.owner)
            x['ai_strategy'].pop(city.owner, None)
            continue
        for _ in range(command_books.MAXIMUM):
            remaining = command_books.remaining(state, city.owner)
            if not command_books.can_spend(state, city.owner):
                break
            plan = ai.plan(city.owner)
            ai.support_endgame(city.owner, plan)
            # A final offensive may already be provisioning this town.
            # Check its new inbound cargo before spending another convoy.
            if has_domestic and city.owner not in relief_done:
                prioritize_grain(campaign, state, city.owner, outlook)
                relief_done.add(city.owner)
            if not command_books.can_spend(state, city.owner):
                break
            ai.prepare(city)
            if not ai.depart(city,plan):
                ai.support_frontline(city.owner, plan)
                if (command_books.can_spend(state, city.owner) and not ai.reinforce(city,plan)
                        and 'domestic' not in x):
                    ai.personnel_or_recruit(city)
            if state.phase != 'ai':
                return
            if command_books.remaining(state, city.owner) == remaining:
                break
    x['ai_queue'] = [];x['ai_cursor'] = 0;x['ai_attacks'] = 0
    council=x.get('strategy_council',{})
    if council.get('industry',{}).get('stage',0)>=7:
        from . import industry_ai
        industry_ai.plan(campaign,state,council)
    from . import fiscal
    if x.get('taxation',{}).get('stage')==5 and not fiscal.enabled(state,2):
        from . import tax_service
        tax_service.plan(campaign,state)
    if 'domestic' in x:
        from . import transport_infrastructure
        from .domestic import finish_faction_turn
        owners = (sorted({city.owner for city in state.cities.values()} - {state.player,'neutral'})
                  if ai.v21 else sorted(campaign.catalog.factions))
        # The closing domestic phase has no battles, conquests or diplomacy.
        # Reconcile the entire board on entry. Only the previous owner's final
        # orders and the next owner's preparations can change appointments
        # between passes. No roster or eligibility crosses an order boundary.
        previous = None
        for owner in owners:
            if owner != state.player:
                fronts = dict(defence_fronts.get(owner, {}))
                for key, amount in offensive_fronts.get(owner, {}).items():
                    fronts[key] = max(fronts.get(key, 0), amount)
                finish_faction_turn(campaign, state, owner,
                                    outlook=None if ai.coordinated_transport else ai.grain_outlook(owner),
                                    priority_fronts=fronts,
                                    settlement_owners=None if previous is None else (previous, owner))
                previous = owner
                if 'transport_infrastructure' in x or transport_infrastructure.is_observed():
                    transport_infrastructure.consider_ai(campaign,state,owner)
                if ai.adaptive:
                    ai.record_pressure(owner, leading=owner in offensive_fronts)
    if fiscal.enabled(state,2):
        from . import tax_service
        tax_service.plan(campaign,state)
    campaign._complete_turn(state)
    campaign._reconcile_factions(state)


def validate_strategies(campaign, state):
    """Validate persistent receipts while permitting legitimate mid-march changes."""
    plans = state.extension['ai_strategy']
    if not isinstance(plans,dict) or not set(plans)<=set(campaign.catalog.factions):
        raise ValueError('AI strategy factions')
    marches = {m['id']:m for m in state.extension['travel']['marches']}
    fields = {'target','created_turn','last_turn','review_turn','arrival_turn','orders'}
    order_fields = {'source','target','mode','departure_turn','arrival_turn','officers','march_id'}
    for owner, plan in plans.items():
        if not isinstance(plan,dict) or set(plan)!=fields:
            raise ValueError('AI strategy fields')
        if plan['target'] is not None and plan['target'] not in campaign.catalog.map_cities:
            raise ValueError('AI strategy target')
        integer(plan['created_turn'],1,state.turn,'AI strategy creation')
        integer(plan['last_turn'],plan['created_turn'],state.turn,'AI strategy cursor')
        integer(plan['review_turn'],plan['created_turn'],1000000,'AI strategy review')
        if plan['arrival_turn'] is not None:
            integer(plan['arrival_turn'],plan['created_turn']+1,1000000,'AI strategy arrival')
        if not isinstance(plan['orders'],list) or len(plan['orders'])>3:
            raise ValueError('AI strategy orders')
        sources, scheduled = set(), set()
        for order in plan['orders']:
            if (not isinstance(order,dict) or
                    set(order) not in (order_fields, order_fields | {'provision'})):
                raise ValueError('AI strategy order fields')
            if 'provision' in order:
                if logistics_strategy.FIELD not in state.extension:
                    raise ValueError('AI strategy reservation requires strategy version')
                integer(order['provision'],0,100000000,'AI strategy grain reservation')
            if (order['source'] not in campaign.catalog.map_cities or order['target']!=plan['target']
                    or order['source']==order['target'] or order['source'] in sources
                    or order['mode'] not in ('fastest','land','sea','river','special')):
                raise ValueError('AI strategy route')
            sources.add(order['source'])
            integer(order['departure_turn'],plan['created_turn'],1000000,'AI departure schedule')
            integer(order['arrival_turn'],order['departure_turn']+1,1000000,'AI arrival schedule')
            if order['arrival_turn']!=plan['arrival_turn']:
                raise ValueError('AI coordination arrival')
            ids = order['officers']
            if not isinstance(ids,list) or not 1<=len(ids)<=10 or len(ids)!=len(set(ids)):
                raise ValueError('AI scheduled deployment')
            if scheduled.intersection(ids):
                raise ValueError('AI officer scheduled twice')
            scheduled.update(ids)
            for ident in ids:
                campaign.catalog.rules.officer_id(ident)
                if ident not in state.officers:
                    raise ValueError('AI scheduled officer')
            ident = order['march_id']
            if ident is not None:
                integer(ident,1,state.extension['travel']['counter'],'AI march receipt')
                if ident in marches:
                    march = marches[ident]
                    mission = march.get('mission')
                    # Supply stops can postpone the active arrival, and a
                    # shortage can redirect a real column toward a friendly
                    # city. Travel validates those current journeys; link the
                    # strategy to the unchanged original order instead.
                    if (march['owner'] != owner or not isinstance(mission,dict)
                            or any(mission.get(key) != value for key,value in
                                (('source',order['source']),('target',order['target']),
                                 ('kind','attack'),('mode',order['mode']),
                                 ('departure_turn',order['departure_turn']),
                                 ('arrival_turn',order['arrival_turn'])))):
                        raise ValueError('AI march does not match its plan')
