"""Atomic scenario switching. Failed new/load requests retain the current game."""
from copy import deepcopy
from threading import RLock
from .view_transport import copy_json, encoding
from . import women_debut, agriculture, southern_xiongnu, survey_march, world_campaign, city_development, domestic, economy_rules, grain_units, military_budget, payroll
from . import battle_command, historic_roads
from .campaign import Campaign, Catalog, GameError, verified_save_content
from .map_presentation import administrative_name,city_names,map_names,campaign_presentation,faction_colors
from .city_economy import (absent_troops, frontier_outposts_view, garrison_grain, garrison_grain_cost, grain_balance,
                           monthly_income, opening_monthly_income, profile_at, profiles_at, stationed_troops, town_level)
from .officer_relations import opening_values
from .dated_events import visible_factions
from .treasures import opening_stock as opening_treasure_stock


DEFAULT_SCENARIO = 'mainland184-02'


def configure_game_process():
    """Once at startup of the standalone server or the dedicated game worker."""
    import gc
    young, middle, old = gc.get_threshold()
    # A full-map command creates tens of thousands of short-lived containers.
    # Let adjacent batches die by reference count before traversing the heap.
    # Retain automatic cycle collection and respect host overrides.
    if young in (700, 2000):
        gc.set_threshold(36000, middle, old)


def _agricultural_balance(factors, balance, bonus, active_bill, wage, facility):
    return dict(factors, damage=facility['damage'], regular_grain=balance['production'] - bonus,
                civil_bonus=bonus, civilian_grain=balance['civilian'], active_grain=active_bill,
                reserve_grain=balance['upkeep'] - active_bill, wage_gold=wage['gold'], wage_grain=wage['grain'],
                net_grain=balance['net'] - wage['grain'])


def _town_agriculture(detail):
    fields = ('population_cap', 'town_bonus_percent', 'civilian_grain', 'regular_grain', 'net_grain')
    return {key: detail[key] for key in fields}


def faction_resources(catalog, state=None):
    """Count city stocks and troops serving under the faction's officers."""
    totals = {key: dict(gold=0, grain=0, reserves=0, cities=0, troops=0) for key in catalog.factions}
    if state is not None:
        for city in state.cities.values():
            if city.owner not in totals:
                continue
            total = totals[city.owner]
            total['cities'] += 1
            for field in ('gold', 'grain', 'reserves'):
                total[field] += getattr(city, field)

        for owner, troops in military_budget.faction_active_troops(state).items():
            if owner in totals:
                totals[owner]['troops'] = troops
    else:
        data = catalog.data
        stocks, troops = catalog.opening_garrisons
        for key in data['active_cities']:
            owner = data['initial_owners'][key]
            if owner not in totals:
                continue
            total = totals[owner]
            total['cities'] += 1
            for field in ('gold', 'grain', 'reserves'):
                total[field] += grain_units.CURRENT * stocks[key][field] if field == 'grain' else stocks[key][field]
        for row in data['initial_officers']:
            owner = data['initial_owners'][row['city']]
            if owner in totals:
                field = 'reserves' if women_debut.early(catalog, catalog.ids[row['person_id']], data['start_year']) else 'troops'
                totals[owner][field] += troops[row['person_id']]
    return totals


def faction_officer_counts(catalog, state=None):
    """Count current living members once, including marching/battle officers.

    Personnel transfers are reflected by faction_id. Captive, free, neutral,
    dead and not-yet-instantiated people do not count.
    Opening previews use actual starting rosters, not planned era assignments.
    """
    members={key:set() for key in catalog.factions}
    if state is not None:
        for officer in state.officers.values():
            if officer.alive and officer.faction_id in members:
                members[officer.faction_id].add(officer.person_id)
    else:
        for row in catalog.data['initial_officers']:
            owner=catalog.data['initial_owners'][row['city']]
            if owner in members and not women_debut.early(catalog, catalog.ids[row['person_id']], catalog.data['start_year']):
                members[owner].add(row['person_id'])
    return {key:len(people) for key,people in members.items()}


def preview_city_history(catalog):
    """Keep map hints and island summaries. The city endpoint serves full evidence."""
    result = {}
    for city, history in catalog.data.get('city_history', {}).items():
        hints = {key: history[key] for key in ('neutral_label', 'summary_i18n', 'detail_ja', 'chronology', 'authority_184')
                 if key in history}
        if city in ('yan', 'piling', 'xiangcheng') and 'administrative_names' in history:
            hints['administrative_names'] = history['administrative_names']
        basis = history.get('opening', {}).get('basis')
        if basis:
            hints['opening'] = {'basis': basis}
        if hints:
            result[city] = hints
    return result


class CampaignSession:
    def __init__(self, paths, *, initial_scenario=None, record_journal=True, preview_historical_women=False):
        self.record_journal = record_journal
        catalogs=[Catalog(path, playable=True) for path in paths]
        if not catalogs:
            raise ValueError('Current campaign catalogs are required')
        self.catalogs={c.data['id']:c for c in catalogs}
        if len(self.catalogs)!=len(catalogs):
            raise ValueError('Duplicate current campaign id')
        if initial_scenario is None:
            # The full game always opens Yellow Turban. Partial catalog sets
            # used by tools/tests fall back by chronology, never caller order.
            initial_scenario = DEFAULT_SCENARIO if DEFAULT_SCENARIO in self.catalogs else min(
                self.catalogs, key=lambda key: (self.catalogs[key].data['start_year'],
                                               self.catalogs[key].data['start_month'], key))
        if not isinstance(initial_scenario, str) or initial_scenario not in self.catalogs:
            raise ValueError('Unknown initial scenario')
        self.game=Campaign(self.catalogs[initial_scenario], record_journal=self.record_journal)
        self.lock=RLock()
        self._opening_previews=None
        self._preview_historical_women = preview_historical_women
        self._preview_roster = None
        # Before a campaign starts, income depends only on the selected
        # catalog and the current default grain rules. Live views use state.
        self._opening_incomes={}
        data=self.game.catalog.data
        self._world_pack=(world_campaign.additions(data) if world_campaign.supports(data) else None)
        self._world_catalog=None
        self._surveyed={}

    def surveyed_catalog(self, base, previous=False, *, prior_punjab=False, prior_bohai=False, prior_south=False, prior_outlets=False):
        """Retain only the last immutable regional and world route graphs.

        A changed opening, lab speed, world revision or survey version changes
        the expected digest. Live weather, control, hazards and unit state are
        never cached here. Legacy saves explicitly bypass this projection.
        """
        full=bool(base.data.get('full_world'))
        cached=self._surveyed.get(full)
        if cached is not None and cached.sha256==survey_march.identity(
                base.sha256, previous, punjab=full and not prior_punjab,
                prior_bohai=prior_punjab or prior_bohai, prior_south=prior_south, prior_outlets=prior_outlets):
            return cached
        if prior_punjab:
            catalog=survey_march.apply(base, prior_punjab=True)
        elif prior_bohai:
            catalog=survey_march.apply(base, prior_bohai=True)
        elif prior_south:
            catalog=survey_march.apply(base, prior_south=True)
        elif prior_outlets:
            catalog=survey_march.apply(base, prior_outlets=True)
        else:
            catalog=survey_march.apply(base, previous=True) if previous else survey_march.apply(base)
        if catalog is not base:
            self._surveyed[full]=catalog
        return catalog

    def world_catalog(self, base):
        # Opening details, new game and reload share only immutable geography.
        # A different scenario or a lab speed change invalidates the cache.
        if self._world_pack is None or not world_campaign.supports(base.data):
            raise GameError('请选择有效的战役。')
        if not self._world_catalog or self._world_catalog.sha256 != world_campaign.identity(base.sha256):
            self._world_catalog=world_campaign.expand(base,self._world_pack)
        return self._world_catalog

    def march_catalog(self, scenario):
        current=self.game.catalog
        return current if scenario==current.data['id'] else self.catalogs.get(scenario)

    @property
    def revision(self): return self.game.revision
    @property
    def journal(self): return self.game.journal
    def to_dict(self): return self.game.to_dict()

    def view(self):
        with self.lock:
            return self._decorate_view(self.game.view())

    def _decorate_view(self, result):
        from .travel import reading_marches
        with grain_units.using(self.game.state), reading_marches(self.game, self.game.state), agriculture.reading_duty(self.game, self.game.state):
            return self._campaign_view(result)

    def _campaign_view(self, result):
        """Add session metadata to one fresh campaign response under our lock."""
        date=self.game.state or self.game.catalog.data
        year=date.year if self.game.state else date['start_year']
        month=date.month if self.game.state else date['start_month']
        names=city_names(self.game.catalog,year,month)
        result['catalog']['cities']=[dict(c,name=names[c['id']],administrative_name=administrative_name(self.game.catalog.data,c,year,month)
                                          if c['id'] in ('yan', 'piling', 'xiangcheng') else c['name'])
                                     for c in result['catalog']['cities']]
        result['catalog']['map_presentation']=campaign_presentation()
        profiles=profiles_at(self.game.catalog.data,year,month)
        result['catalog']['city_profiles']=profiles
        result['catalog']['map_names']=map_names(self.game.catalog.data,year,month,names,profiles)
        result['catalog']['frontier_outposts']=frontier_outposts_view(self.game.catalog.data,self.game.state)
        if self.game.state:
            from .march_preview import map_road_status
            state = self.game.state
            if state.phase == 'city' and 'households' in state.extension:
                from . import family_ai
                proposals = family_ai.clerk_orders(self.game, state)
                if proposals:
                    result['catalog']['marriage_advice'] = proposals
            result['catalog']['map_road_status'] = map_road_status(
                self.game.catalog, state, game=self.game, quotes=result['catalog'].get('travel_quotes'))
            from . import road_disasters, seismic_belts, seismic_field, regional_hazards, historical_disasters
            from . import epidemics
            if epidemics.enabled(state):
                result['catalog']['map_epidemics'] = epidemics.view(state)
            if seismic_belts.coastal(state):
                result['catalog']['coastal_rules'] = True
                result['catalog']['canal_paid'] = {canal: dict(row) for canal, row in
                    state.extension[road_disasters.POOL]['canal_paid'].items()}
            if historical_disasters.ledger(state) is not None:
                result['catalog']['map_chronicle'] = historical_disasters.view(state)
            if regional_hazards.pool(state):
                result['catalog']['map_regional'] = regional_hazards.view(state,self.game)
            if seismic_field.enabled(state):
                result['catalog']['map_field'] = seismic_field.view(self.game, state)
            if state.extension.get(road_disasters.POOL, {}).get('version') in road_disasters.BELT_VERSIONS:
                result['catalog']['map_earthquakes'] = seismic_belts.markers(self.game.catalog, state)
                # Downstream risk uses the same reach as the breach settlement.
                # Read only live closures, never infer a flood from a past report.
                sites = state.extension[road_disasters.POOL].get('aftermath', {})
                result['catalog']['map_lakes'] = {
                    key: self.game.catalog.seismic_waterways[1][key][0]
                    for key, site in sites.items() if site['timers'].get('lake')
                }
            development = result['catalog']['city_development']['cities']
            city_keys = dict.fromkeys((*self.game.catalog.data.get('city_income', {}), *state.cities))
            income = {key: development[key]['income'] if key in development else monthly_income(self.game, key, state)
                      for key in city_keys}
            absent = absent_troops(self.game, state)
            stationed = stationed_troops(self.game, state, absent)
            upkeep = garrison_grain(self.game, state, stationed=stationed)
            result['catalog']['city_income'] = income
            food_rows = {}
            if 'food' in state.extension:
                from . import food, food_regions
                food_rows = food.report(self.game,state,income,result['catalog']['city_labor'])
                result['catalog']['city_food'] = food_rows
                result['catalog']['food_origins'] = food_regions.origins(self.game)
            tax_index = None
            if 'taxation' in state.extension:
                from . import taxation
                tax_index = taxation.batch(self.game,state)
            from . import han_autonomy
            if han_autonomy.FIELD in state.extension:
                result['catalog']['local_budgets']={k:deepcopy(r) for k,r in state.extension[han_autonomy.FIELD]['cities'].items()
                                                     if han_autonomy.local(state,k)}
            balances, details = {}, {}
            for key, city in state.cities.items():
                town = town_level(self.game, state, key)
                menu = food_rows.get(key)
                factors = city_development.agriculture_details(self.game, state, key, town)
                withheld = 0
                movement = 0
                if menu and tax_index and city.owner!='neutral':
                    q = taxation.preview(self.game,state,city,tax_index,development[key],menu,factors,
                                         upkeep[key],result['catalog']['city_labor'].get(key,{}),
                                         prevention=result['catalog']['facilities']['cities'][key]['prevention_quotes'])
                    withheld = q['rebate']+q.get('outside',0)
                    movement = q['loan']-q['paid']
                harvest = dict(income[key],grain=menu['grain']-withheld) if menu else income[key]
                bonus = domestic.earned_grain(state, key, harvest) if city.owner != 'neutral' else 0
                population = development[key]['population']
                production = sum(menu['output'])-menu['retained'] if menu else income[key]['grain']
                owner='prefecture' if han_autonomy.local(state,key) else city.owner
                balance = grain_balance(production + bonus - withheld, upkeep[key], owner,
                                        population, town=town, state=state)
                balance['net'] += movement
                balances[key] = balance
                if menu:
                    menu.update(need=balance['upkeep']+balance['civilian'],net=balance['net'])
                if factors is None:
                    continue
                wage = payroll.monthly_due(state, city) if city.owner != 'neutral' else dict(gold=0, grain=0)
                active_bill = garrison_grain_cost(self.game.catalog.data, key, year, month, stationed.get(key, 0), 0)
                facility = result['catalog']['facilities']['cities'][key]
                details[key] = _agricultural_balance(factors, balance, bonus, active_bill, wage, facility)
                if tax_index:
                    details[key].update(taxation=True, tax_movement=movement)
                if 'fields' in factors:
                    from .farmland import support
                    capacity = support(balance['production'],town)
                    factors['fields'].update(supported=capacity,excess=max(0,population-capacity),
                        grain_gap=max(0,balance['civilian']-balance['production']))
                if agriculture.FIELD in state.extension:
                    farming = agriculture.details(self.game, state, key, stationed.get(key, 0))
                    if 'farm_output' in development[key]:
                        farming['split'] = development[key]['farm_output']
                    details[key]['farming'] = farming
                if town < 3 and city.owner == state.player:
                    next_town = town + 1
                    revised = monthly_income(self.game, key, state, town=next_town)
                    next_bonus = domestic.earned_grain(state, key, revised)
                    projection = grain_balance(revised['grain'] + next_bonus, upkeep[key], city.owner,
                                               population, town=next_town, state=state)
                    next_factors = economy_rules.TOWN_AGRICULTURE[next_town]
                    facility['develop']['agriculture'] = dict(
                        before=_town_agriculture(details[key]),
                        after=dict(population_cap=next_factors.population_cap,
                                   town_bonus_percent=next_factors.grain_bonus_percent,
                                   civilian_grain=projection['civilian'], regular_grain=revised['grain'],
                                   net_grain=projection['net'] - wage['grain']))
                    if 'fields' in factors:
                        comparison = facility['develop']['agriculture']
                        comparison['fields'] = True
                        comparison['before']['population_cap'] = capacity
                        comparison['after']['population_cap'] = support(projection['production'], next_town)
            result['catalog']['city_grain_balance'] = balances
            from . import disaster_response
            if disaster_response.enabled(state):
                advice = disaster_response.player_view(self.game, state, result['catalog'])
                if advice:
                    result['catalog']['disaster_advice'] = advice
            result['catalog']['city_agriculture'] = details
            from . import faction_economy, logistics_strategy, military_budget, war_recovery
            if logistics_strategy.enabled(state):
                batch = military_budget.ReportInputs(
                    self.game, state, absent, result['catalog']['facilities'].get('headquarters'))
                reports, cities = {}, {}
                plans = faction_economy.report_plans(self.game, state, batch, stationed, income)
                for owner, plan in plans.items():
                    reports[owner] = plan.summary(state)
                    if logistics_strategy.war_recovery(state):
                        reports[owner]['recovery'] = war_recovery.Forecast(self.game,state,owner,plan).view()
                    for key, row in plan.budgets.items():
                        forecast = plan.cities[key]
                        row['deliveries'] = [[eta, amount] for eta, amount in forecast.receipts.items() if amount]
                        if owner != state.player and row['reserved_grain']:
                            row['offense'] = [order['target']
                                for order in state.extension['ai_strategy'].get(owner, {}).get('orders', ())
                                if order['source'] == key and order['march_id'] is None]
                        cities[key] = row
                result['catalog']['military_logistics'] = cities
                result['catalog']['faction_logistics'] = reports
            elif military_budget.enabled(state):
                result['catalog']['military_logistics'] = military_budget.budgets(
                    self.game,state,state.player,stationed=stationed,incomes=income)
        else:
            scenario = self.game.catalog.data['id']
            if scenario not in self._opening_incomes:
                self._opening_incomes[scenario] = {key: opening_monthly_income(self.game, key)
                    for key in self.game.catalog.data.get('city_income', {})}
            result['catalog']['city_income'] = {key: dict(income)
                for key, income in self._opening_incomes[scenario].items()}
        result['catalog']['road_additions']=self.game.catalog.data.get('road_additions',[])
        result['catalog']['world']=self.game.catalog.data.get('world')
        result['catalog']['scenario_id']=self.game.catalog.data['id']
        result['catalog']['faction_resources']=faction_resources(self.game.catalog,self.game.state)
        result['catalog']['faction_officers']=faction_officer_counts(self.game.catalog,self.game.state)
        result['catalog']['faction_colors']=faction_colors(self.game.catalog)
        result['catalog']['sea_routes']=self.game.catalog.data.get('sea_routes',[])
        result['catalog']['travel_hazards']=self.game.catalog.data.get('travel_hazards')
        for field in ('added_city_ids','regional_roads','river_routes','city_label_offsets','city_history'):
            result['catalog'][field]=self.game.catalog.data.get(field,[] if field in ('added_city_ids','regional_roads','river_routes') else {})
        result['catalog']['world_pack']=self._world_pack if encoding() else copy_json(self._world_pack)
        result['catalog']['full_world']=bool(self.game.catalog.data.get('full_world'))
        if not self.game.catalog.data.get('bohai_forks'):
            result['catalog']['prior_bohai']=True
        elif self.game.catalog.data.get('prior_south'):
            result['catalog']['prior_south']=True
        elif self.game.catalog.data.get('prior_outlets'):
            result['catalog']['prior_outlets']=True
        if self.game.catalog.data.get('prior_guangxin'):
            result['catalog']['prior_guangxin']=True
        if result['catalog']['full_world']:
            if 'steppe_camp' in self.game.catalog.data:
                result['catalog']['steppe_camp']=self.game.catalog.data['steppe_camp']
            if 'silk_court' in self.game.catalog.data:
                result['catalog']['silk_court']=self.game.catalog.data['silk_court']
            result['catalog']['xiyu_station']=self.game.catalog.data.get('xiyu_station','legacy')
        result['catalog']['scenarios']=self._scenario_previews()
        return result

    def _scenario_previews(self):
        """Build immutable opening summaries once, retaining fresh view containers.

        Catalog files are fixed for the lifetime of a session. Opening names,
        ownership and membership never depend on the live month or command.
        Lists/maps built by the old view remain per-response copies, so callers
        cannot poison a later preview by editing one of those containers.
        """
        if self._opening_previews is None:
            self._opening_previews=[{'id':c.data['id'],'title':c.data['title'],
                                           'cities':len(c.data['active_cities']),
                                           'year':c.data['start_year'],'month':c.data['start_month'],
                                           'configured':c.data.get('coverage',{}).get('configured_profiles',8),
                                           'capacity':c.rules.city_officer_capacity,
                                           'free':women_debut.opening_free_count(c),
                                           'main_scenario':c.data.get('main_scenario'),
                                           'initial_owners':dict(c.data['initial_owners']),
                                           'active_cities':list(c.data['active_cities']),
                                           'city_names':city_names(c,c.data['start_year'],c.data['start_month']),
                                           'map_cities':list(c.map_cities.values()),
                                           'city_profiles':{key:{field:profile[field] for field in ('tier','kind') if field in profile}
                                               for key,profile in profiles_at(c.data,c.data['start_year'],c.data['start_month']).items()},
                                           'world':c.data.get('world'),
                                           'road_additions':c.data.get('road_additions',[]),
                                           'added_city_ids':c.data.get('added_city_ids',[]),
                                           'regional_roads':c.data.get('regional_roads',[]),
                                           'river_routes':c.data.get('river_routes',[]),
                                           'city_label_offsets':c.data.get('city_label_offsets',{}),
                                           'city_history':preview_city_history(c),
                                           'faction_resources':faction_resources(c),
                                           'faction_officers':faction_officer_counts(c),
                                           'faction_colors':faction_colors(c),
                                           'travel_hazards':c.data.get('travel_hazards'),
                                           'sea_routes':c.data.get('sea_routes',[]),
                                           'factions':[dict(f, ruler_person_id=c.by_id[c.data['faction_rulers'][f['id']]]['person_id'])
                                                       for f in visible_factions(c)]} for c in self.catalogs.values()]
            for row in self._opening_previews:
                counts = row['faction_officers']
                if self._preview_historical_women:
                    from . import historical_women
                    data = self.catalogs[row['id']].data
                    posts = historical_women.opening_posts(data)
                    for post in posts:
                        counts[data['initial_owners'][post['city']]] += 1
                    row['configured'] += len(historical_women.ROWS)
                    row['free'] += sum(int(b.rstrip('?')) + women_debut.SERVICE <= row['year'] < int(d.rstrip('?'))
                                       for _, _, _, b, d, *_ in historical_women.ROWS) - len(posts)
                row['serving'] = sum(counts.values())
                for faction in row['factions']:
                    faction['initial_officers'] = counts[faction['id']]
                data=self.catalogs[row['id']].data
                if self._world_pack:
                    row['steppe']=southern_xiongnu.opening(data)
                    row['xiyu_station'],row['xiyu_owner']=world_campaign.xiyu_opening(data)
                row['map_names']=map_names(data,row['year'],row['month'],row['city_names'],row['city_profiles'])
        # As for world_pack, the locked serializer only reads these static
        # summaries. No references escape an encoded reply.
        if encoding():
            return self._opening_previews
        return [dict(row, **({'steppe': deepcopy(row['steppe'])} if 'steppe' in row else {}),
            map_names=dict(row['map_names']),
            initial_owners=dict(row['initial_owners']),
            active_cities=list(row['active_cities']),
            city_names=dict(row['city_names']),
            map_cities=list(row['map_cities']),
            city_profiles={key:dict(profile) for key,profile in row['city_profiles'].items()},
            faction_resources={key:dict(values) for key,values in row['faction_resources'].items()},
            faction_officers=dict(row['faction_officers']),
            faction_colors=dict(row['faction_colors']),
            factions=[dict(faction) for faction in row['factions']]) for row in self._opening_previews]

    def command(self, kind, payload, revision):
        with self.lock:
            if kind=='new':
                if not isinstance(payload,dict): raise GameError('操作参数无效。')
                scenario=payload.get('scenario',self.game.catalog.data['id'])
                if not isinstance(scenario,str) or scenario not in self.catalogs:raise GameError('请选择有效的战役。')
                if type(revision) is not int or revision!=self.revision:raise GameError('进度已更新。',409)
                full=payload.get('full_world',False)
                if type(full) is not bool:
                    raise GameError('操作参数无效。')
                base=self.catalogs[scenario]
                catalog=self.surveyed_catalog(self.world_catalog(base) if full else base)
                if 'historic_roads' in payload:
                    if payload['historic_roads'] is not True or not catalog.data.get('chencang_road'):
                        raise GameError('歷史道路選項無效。')
                    catalog=historic_roads.apply(catalog)
                if 'historical_women' in payload:
                    from . import historical_women
                    if payload['historical_women'] is not True:
                        raise GameError('史實女性人物選項無效。')
                    catalog=historical_women.apply(catalog)
                candidate=Campaign(catalog, record_journal=self.record_journal)
                candidate.revision=self.revision
                result=candidate.command(kind,payload,revision)
                self.game=candidate
            else:result=self.game.command(kind,payload,revision)
            return self._decorate_view(result)

    def export_save(self, *, compact=False):
        with self.lock:return self.game.export_save(compact=compact)

    def preview_city(self, scenario, city):
        """Read opening data for one city without creating a game or drawing RNG."""
        with self.lock, grain_units.using():
            if not isinstance(scenario,str) or scenario not in self.catalogs:
                raise GameError('请选择有效的战役。')
            c=self.catalogs[scenario]
            if isinstance(city,str) and city in world_campaign.SITES:
                c=self.world_catalog(c)
            if self._preview_historical_women:
                from . import historical_women
                # A chapter switch or world expansion invalidates this one-entry cache.
                if self._preview_roster is None or self._preview_roster[0] is not c:
                    self._preview_roster = c, historical_women.apply(c)
                c = self._preview_roster[1]
            d=c.data
            if not isinstance(city,str) or city not in d['active_cities']:
                raise GameError('请选择本剧本开放的城池。')
            officers=[]
            stocks,troops=c.opening_garrisons
            stock=grain_units.stocks(stocks[city])
            from .equipment import initial_view
            from .city_development import opening_view
            from .facilities import opening_view as opening_facilities
            preview_game=self.game if c is self.game.catalog else Campaign(c)
            for row in d['initial_officers']:
                if row['city']!=city:continue
                ident=c.ids[row['person_id']];profile=c.profiles[ident]
                if women_debut.early(c,ident,d['start_year']):
                    stock['reserves']+=troops[row['person_id']]
                    continue
                person=c.by_id[ident]
                officers.append(dict(id=ident,person_id=row['person_id'],name=c.name(ident),martial_strength=profile.martial_strength,
                                     leadership=battle_command.profile_rating(profile),intellect=profile.intellect,politics=profile.politics,virtue=profile.virtue,troops=troops[row['person_id']],
                                     age=d['start_year']-person['birth_year'] if person.get('birth_year') else None,
                                     experience=0,tier=0,
                                     **opening_values(c,ident,
                                                         faction_id=d['initial_owners'][city],is_ruler=row.get('ruler',False)),
                                     is_ruler=bool(row.get('ruler')),equipment=initial_view(preview_game,row['person_id']),
                                     **({'regnal_title':person['regnal_title']} if 'regnal_title' in person else {})))
            owner=d['initial_owners'][city]
            treasure = opening_treasure_stock(d,city,owner,d['start_year'],d['start_month'])
            facilities=opening_facilities(d,city)
            facilities['services']=['hospital','market']+(['school','armory'] if facilities['town']>=2 else [])
            development = opening_view(c, city)
            income = opening_monthly_income(preview_game, city, development=development, facility=facilities)
            history=d.get('city_history',{}).get(city,{})
            neutral_name=history.get('neutral_label') or ('地方汉郡（中立）' if history.get('opening',{}).get('basis')=='unmapped_local_han_administration' else '无主')
            frontier=frontier_outposts_view(d).get(city)
            active = sum(o['troops'] for o in officers)
            upkeep = garrison_grain_cost(d, city, d['start_year'], d['start_month'], active,
                                        stock['reserves'])
            balance = grain_balance(income['grain'], upkeep, owner, development['population'], town=facilities['town'])
            factors = city_development.agriculture_details(preview_game, None, city, facilities['town'], opening=development)
            agriculture = None
            if factors is not None:
                ruler = d['faction_rulers'].get(owner)
                count = sum(officer['id'] != ruler for officer in officers) if owner != 'neutral' else 0
                wage = {key: value * count for key, value in payroll.officer_wage(0).items()}
                active_bill = garrison_grain_cost(d, city, d['start_year'], d['start_month'], active if owner != 'neutral' else 0, 0)
                agriculture = _agricultural_balance(factors, balance, 0, active_bill, wage, facilities)
            prefect = d.get('initial_governors', {}).get(city)
            governor = c.ids[prefect['person_id']] if prefect else None
            return dict(scenario=scenario,title=d['title'],year=d['start_year'],month=d['start_month'],
                capacity=c.rules.city_officer_capacity, grain_people_per_day=grain_units.denominator(),
                city=dict(id=city,owner=owner,treasure=treasure,governor=governor,facilities=facilities,city_development=development,owner_name=c.factions[owner]['name'] if owner!='neutral' else neutral_name,
                    terrain=c.map_cities[city].get('terrain'),officers=officers,agriculture=agriculture,
                    profile=profile_at(d,city,d['start_year'],d['start_month']),income=income, grain_balance=balance,
                    history=d.get('city_history',{}).get(city),frontier_outpost=frontier,
                    **stock))

    def _check_map_revision(self, revision):
        if (not isinstance(revision, str) or not 1 <= len(revision) <= 16
                or not revision.isascii() or not revision.isdecimal()):
            raise GameError('查询参数无效。')
        if int(revision) != self.revision:
            raise GameError('进度已更新，请重新选择操作。', 409)

    def industry_quote(self, city, good, count, revision, direction='buy'):
        from .merchandise import inquiry
        with self.lock:
            self._check_map_revision(revision)
            if self.game.state is None or self.game.state.phase!='city' or count not in ('1','2','3'):
                raise GameError('查詢參數無效。')
            if good in ('dried_meat','dried_fish','livestock'):
                from .food_trade import offers as inquiry
            return dict(revision=self.revision,offers=inquiry(self.game,self.game.state,city,good,int(count),direction))

    def lineage(self, revision):
        from .households import pending_cards
        with self.lock:
            self._check_map_revision(revision)
            if self.game.state is None:
                raise GameError('查询参数无效。')
            return dict(revision=self.revision, people=pending_cards(self.game, self.game.state))

    def military_map(self, revision):
        """Read a single committed campaign revision only on the military tab."""
        from .military_map import snapshot

        with self.lock:
            self._check_map_revision(revision)
            if self.game.state is None:
                raise GameError('查询参数无效。')
            return snapshot(self.game, self.game.state, self.revision)

    def preview_march(self, source, target, revision):
        """Quote from one player-owned city without spending a command or RNG."""
        from .march_preview import preview

        with self.lock, grain_units.using(self.game.state):
            self._check_map_revision(revision)
            state = self.game.state
            if (state is None or not isinstance(source, str) or not isinstance(target, str)
                    or source not in state.cities or target not in state.cities
                    or state.cities[source].owner != state.player
                    or 'travel_rules' not in self.game.catalog.data):
                raise GameError('查询参数无效。')
            return preview(self.game, state, source, target, self.revision)

    def preview_transfer(self, payload):
        """Quote a transfer choice against one current order selection."""
        from .march_preview import preview_transfer

        with self.lock, grain_units.using(self.game.state):
            if (not isinstance(payload, dict)
                    or set(payload) != {'source', 'target', 'officers', 'route_mode', 'revision'}
                    or type(payload['revision']) is not int):
                raise GameError('操作参数无效。')
            if payload['revision'] != self.revision:
                raise GameError('进度已更新，请重新选择操作。', 409)
            state = self.game.state
            if state is None or 'travel_rules' not in self.game.catalog.data:
                raise GameError('查询参数无效。')
            source, target, ids = self.game._transfer_selection(state, payload)
            return preview_transfer(self.game, state, source.id, target.id, ids,
                                    payload['route_mode'], self.revision)

    def preview_logistics(self, payload):
        from . import logistics
        from .march_preview import preview_logistics

        with self.lock, grain_units.using(self.game.state):
            fields={'source','target','officers','route_mode','purpose','cargo','reserves','revision'}
            state=self.game.state
            if (not isinstance(payload,dict) or set(payload)!=fields or type(payload['revision']) is not int
                    or state is None or 'travel_rules' not in self.game.catalog.data):
                raise GameError('查询参数无效。')
            if self.revision!=payload['revision']:
                raise GameError('进度已更新，请重新选择操作。',409)
            source,target,ids,mode,purpose,cargo,reserves=(
                payload[key] for key in ('source','target','officers','route_mode','purpose','cargo','reserves'))
            if (not isinstance(source,str) or not isinstance(target,str) or source==target
                    or source not in state.cities or target not in state.cities
                    or state.cities[source].owner!=state.player
                    or not isinstance(mode,str) or mode not in self.game._travel_modes()
                    or not isinstance(purpose,str) or purpose not in ('attack','transfer','convoy')
                    or not isinstance(ids,list) or not 1<=len(ids)<=100
                    or any(type(ident) not in (int,str) for ident in ids) or len(set(ids))!=len(ids)
                    or any(type(value) is not int or not 0<=value<=logistics.LIMIT for value in (cargo,reserves))
                    or purpose!='convoy' and (reserves or cargo and not (purpose=='attack' and state.extension.get('terrain_march')))
                    or purpose=='attack' and len(ids)>self.game.catalog.rules.battle_officers_per_side):
                raise GameError('查询参数无效。')
            city=state.cities[source]
            if purpose=='convoy':
                if any(ident not in logistics._eligible(self.game,state,city) for ident in ids):
                    raise GameError('请选择可参与运输的武将。')
            else:
                ids=[self.game._personnel_actor(state,city,ident).runtime_id for ident in ids]
            if purpose!='attack' and state.cities[target].owner!=state.player:
                raise GameError('请选择本方目的城。')
            return preview_logistics(self.game,state,source,target,ids,mode,purpose,cargo,reserves,self.revision)

    def preview_regional_market(self, payload):
        from . import regional_market

        with self.lock, grain_units.using(self.game.state):
            state=self.game.state
            if (state is None or not isinstance(payload,dict)
                    or set(payload)!={'target','qty','purpose','source','revision'}
                    or type(payload['revision']) is not int
                    or not isinstance(payload['target'],str) or not isinstance(payload['purpose'],str)
                    or payload['source'] is not None and not isinstance(payload['source'],str)):
                raise GameError(regional_market.INVALID_ORDER)
            if self.revision!=payload['revision']:
                raise GameError('进度已更新，请重新选择操作。',409)
            return regional_market.preview(self.game,state,state.player,payload['target'],payload['qty'],
                                           payload['purpose'],payload['source'])

    def preview_strategic_granary(self, payload):
        from . import granary_planning, strategic_granary
        with self.lock:
            if (not isinstance(payload,dict) or set(payload) != {'target','source','quantity','revision'}
                    or type(payload['revision']) is not int):
                raise GameError(strategic_granary.INVALID)
            if payload['revision'] != self.revision:
                raise GameError(strategic_granary.STALE,409)
            state = self.game.state
            if not state or state.phase != 'city' or state.player == 'observer':
                raise GameError(strategic_granary.INVALID)
            with grain_units.using(state):
                return granary_planning.preview(self.game,state,state.player,payload['target'],
                                                payload['quantity'],payload['source'])

    def preview_infrastructure(self,payload):
        from . import transport_infrastructure as infrastructure
        with self.lock, grain_units.using(self.game.state):
            state=self.game.state
            if (state is None or state.phase!='city' or not isinstance(payload,dict)
                    or set(payload)!={'route','source','batches','deadline','revision'}
                    or type(payload['revision']) is not int or type(payload['route']) is not str
                    or type(payload['source']) is not str or type(payload['batches']) is not list
                    or not 1<=len(payload['batches'])<=2 or type(payload['deadline']) is not int
                    or not (state.turn-1)*10<payload['deadline']<=(state.turn-1)*10+infrastructure.MAX_DEADLINE_DAYS):
                raise GameError(infrastructure.INVALID)
            if payload['revision']!=self.revision:
                raise GameError('进度已更新，请重新选择操作。',409)
            offer=infrastructure.quote(self.game,state,state.player,payload['route'],payload['source'],
                                       payload['batches'],payload['deadline'])
            if not offer['blocked'] or (infrastructure.cost_choice(state) and offer['blocked']=='deadline'):
                offer['direct']=infrastructure._direct_offer(self.game,state,offer['source'],offer['target'],
                                                            offer['requested'],offer['escort'])
                if infrastructure.cost_choice(state):
                    offer['comparison']=infrastructure.compare_costs(
                        offer,offer['direct'],offer['requested'],payload['deadline'],
                        funded=infrastructure.books_available(state,state.player))
            return offer

    def _save_catalog(self, base, digest):
        """Match immutable opening and route IDs before rebuilding any earlier roster."""
        from . import historical_women
        for full in (False,True):
            parent = world_campaign.identity(base.sha256) if full else base.sha256
            for old, south, outlets in ((False, False, False), (False, False, True), (False, True, False), (True, False, False)):
                regular = survey_march.identity(parent, punjab=full, prior_bohai=old, prior_south=south, prior_outlets=outlets)
                for roads in (False, True):
                    if roads and not base.data.get('chencang_road'):
                        continue
                    key = historic_roads.identity(regular) if roads else regular
                    women = digest == historical_women.identity(key)
                    legacy = not women and digest == historical_women.identity(key, legacy=True)
                    if women or legacy or (roads and digest == key):
                        current = self.surveyed_catalog(self.world_catalog(base) if full else base,
                                                        prior_bohai=old, prior_south=south, prior_outlets=outlets)
                        if roads:
                            current = historic_roads.apply(current)
                        return historical_women.apply(current, legacy=legacy) if women or legacy else current
        def routes(key, full=False):
            if digest == key:
                return 'plain'
            if digest == survey_march.identity(key, punjab=full):
                return 'survey'
            if digest == survey_march.identity(key, punjab=full, prior_outlets=True):
                return 'prior_outlets'
            if digest == survey_march.identity(key, punjab=full, prior_south=True):
                return 'prior_south'
            if digest == survey_march.identity(key, punjab=full, prior_bohai=True):
                return 'prior_bohai'
            if full and digest == survey_march.identity(key, prior_bohai=True):
                return 'prior_punjab'
            if digest == survey_march.identity(key, previous=True):
                return 'previous'
            return None

        def match(key):
            local = routes(key)
            if local:
                return local, False
            return routes(world_campaign.identity(key), full=True), True

        variant, full = match(base.sha256)
        if not variant and base.data.get('chencang_road'):
            variant, full = match(base.pre_roads_sha256)
            if variant:
                base = Catalog(base.path, playable=True, previous_roads=True)
        if not variant and base.data.get('diannong_seats'):
            variant, full = match(base.pre_seats_sha256)
            if variant:
                base = Catalog(base.path, playable=True, previous_seats=True)
        if not variant and base.data.get('han_authorities'):
            variant, full = match(base.pre_authorities_sha256)
            if variant:
                base = Catalog(base.path, playable=True, previous_authorities=True)
        if not variant and (base.data.get('han_court') or base.data.get('youzhou_opening')):
            # Only 184 has a distinct intermediate opening. Compare its IDs
            # without parsing the entire officer library and map a second time.
            if base.data.get('han_court') and base.data.get('youzhou_opening'):
                variant, full = match(base.pre_han_sha256)
            if variant:
                base = Catalog(base.path, playable=True, previous_han=True)
            else:
                base = Catalog(base.path)
                variant, full = match(base.sha256)

        if variant:
            catalog = self.world_catalog(base) if full else base
        elif self._world_pack:
            for legacy in (13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, True):
                key = getattr(base, 'pre_roads_sha256' if legacy == 13 else 'pre_seats_sha256', base.sha256)
                original = world_campaign.identity(key, legacy)
                if legacy < 7 and digest != original:
                    continue  # No surveyed routes in these worlds.
                variant = routes(original, full=True)
                # World 13 also shipped before the two mainland farming seats.
                if not variant and legacy == 13 and base.data.get('diannong_seats'):
                    variant = routes(world_campaign.identity(base.pre_seats_sha256, legacy), full=True)
                    if variant:
                        base = Catalog(base.path, playable=True, previous_seats=True)
                if variant:
                    catalog = world_campaign.expand(base, self._world_pack, legacy=legacy)
                    break
            else:
                # Pre-survey file hashes refer to the original graph.
                if base.data.get('diannong_seats'):
                    return Catalog(base.path, playable=True, previous_seats=True)
                return base  # Campaign.load_save checks historical file hashes.
        else:
            return base
        if variant == 'plain':
            return catalog
        return self.surveyed_catalog(catalog, previous=variant == 'previous',
                                     prior_punjab=variant == 'prior_punjab', prior_bohai=variant == 'prior_bohai',
                                     prior_south=variant == 'prior_south', prior_outlets=variant == 'prior_outlets')

    def load_save(self, save, revision):
        with self.lock:
            if type(revision) is not int or revision!=self.revision:raise GameError('进度已更新。',409)
            scenario=save.get('scenario') if isinstance(save,dict) else None
            if not isinstance(scenario, str) or scenario not in self.catalogs:
                verified_save_content(save)
                raise GameError('存档所属战役不可用，进度未改变。')
            catalog = self._save_catalog(self.catalogs[scenario], save.get('catalog_sha256'))
            candidate=Campaign(catalog, record_journal=self.record_journal)
            candidate.revision=self.revision
            result=candidate.load_save(save,revision)
            self.game=candidate
            return self._decorate_view(result)
