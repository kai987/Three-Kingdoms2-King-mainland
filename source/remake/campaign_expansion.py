"""Independent mainland mechanics: personnel,16 tactics, duels and campaign AI.

Names/capacities reference the research; effects and balance below are explicit
remake designs. No original engine, ROM tables or control IR are loaded.
"""
from contextlib import contextmanager
from dataclasses import replace
from .errors import GameError
from . import grain_units, historical_campaigns, history_arc, observer, southern_mission, three_visits
from . import ability_review, battle_command, battle_experience, field_ambush, scholarship
from . import presentation, equipment, command_books, battle_grid, siege, battle_allegiance, battle_services, officer_relations, battle_supply, battle_conditions, battle_placement, battle_auto_deployment
from . import battle_reinforcements, route_hazards, women_debut
from .officers import (YearState, experience_tier, initialize_officer, integer,
                       recruitment_loyalty, select_deployment, year_state,
                       parse_officer_ref, deserialize_officer_ref, ref_sort_key, is_generated_ref, appearance_values)

TACTICS = (
    ('火計', 6, 'fire', '目標須在森林或平地；五格內單隊兵損'),
    ('陥穽', 5, 'trap', '目標須在森林或山地；五格內單隊體力損傷'),
    ('虚兵', 4, 'confuse', '目標須在森林或山地；限制戰術移動，按日界消退'),
    ('要撃', 6, 'strike', '目標須在森林或山地；五格內單隊兵損'),
    ('乱水', 7, 'water', '目標須在河流；五格內單隊兵損'),
    ('火箭', 8, 'supply', '五格內敵方主將；燒毀敵方部分隨軍兵糧'),
    ('偽撃転殺', 8, 'feint', '須四鄰接敵，目標在城砦；兵損並擾亂'),
    ('共殺', 8, 'area', '目標在森林或山地且鄰接敵隊；命中目標與四鄰敵軍'),
    ('籠絡', 10, 'surrender', '五格內非城砦敵隊；成功後武將帶兵立即加入本軍'),
    ('落石', 9, 'rock', '由山地或城砦向四鄰非城砦敵隊施放'),
    ('連環', 9, 'chain', '目標及四鄰另一敵隊在河流；封鎖連通水上敵隊的移動，按日界消退'),
    ('十面埋伏', 10, 'ambush', '本隊在森林且至少100兵；設置一支伏兵'),
    ('水攻', 10, 'flood', '目標及四鄰另一敵隊在河流；攻擊接觸連通的水上敵隊'),
    ('連弩', 8, 'crossbow', '本隊在城砦並四鄰接敵；攻擊所選單隊'),
    ('劫火', 12, 'inferno', '非城砦敵隊四鄰相接；攻擊該接觸連通集合'),
    ('奇門遁甲', 10, 'guard', '五格內非河流、非城砦敵隊；封鎖移動，諸葛亮在場時按日界損兵'))


class ExpandedCampaign:
    def _initialize_expansion(self, state):
        state.extension = {women_debut.FIELD: {}, 'free_locations': {}, 'officer_actions': {},
                           'leaders': dict(self.catalog.data['faction_rulers']),
                           'ended_factions': [], 'ai_queue': [], 'ai_cursor': 0,
                           'ai_attacks': 0, 'ai_reports': [], 'outcome': None, 'pending_succession': {}}
        # A dated source snapshot can resolve the otherwise ambiguous death year
        # at scenario start. Later entry still uses the normal annual rules.
        for row in self.catalog.data.get('initial_free_officers', []):
            pid = row['person_id']; ident = self.catalog.ids[pid]
            if women_debut.early(self.catalog, ident, state.year):
                continue
            if ident in state.officers or row['city'] not in state.cities:
                raise ValueError('duplicate or unlocated initial free officer')
            state.officers[ident] = initialize_officer(
                self.catalog.definitions[pid], ident, self.catalog.profiles[ident],
                **appearance_values(self.catalog.profiles[ident], self.catalog.by_id[ident].get('initialization')),
                year=state.year, rules=self.catalog.rules,
                resolve_death_year=row.get('resolve_death_year', False))
            state.extension['free_locations'][str(ident)] = row['city']
        self._spawn_eligible(state)
        from . import dated_events
        dated_events.initialize(self.catalog, state)

    def _ruler_child_appearance_cities(self, state):
        """Index living ruler parents and their current friendly cities."""
        from . import succession
        from .march_supply import current_city

        leaders = state.extension['leaders']
        ruler_ids = set(leaders.values()) - {None}
        locations = {ident: city.id for city in state.cities.values()
                     for ident in city.roster.officer_ids if ident in ruler_ids}
        for march in state.extension.get('travel', {}).get('marches', ()):
            for ident in ruler_ids.intersection(march['officers']):
                locations[ident] = current_city(march)
        for convoy in state.extension.get('logistics', {}).get('convoys', ()):
            for ident in ruler_ids.intersection(convoy['officers']):
                locations[ident] = current_city(convoy['journeys'][-1])

        rulers = {}
        for owner, ident in leaders.items():
            officer = state.officers.get(ident)
            if officer and officer.alive and officer.faction_id == owner:
                city = state.cities.get(locations.get(ident))
                rulers[officer.person_id] = (owner, city.id if city and city.owner == owner else None)

        children = {}
        pairs=succession.parent_child_pairs()
        if self.catalog.data.get('historical_women'):
            from . import historical_women
            pairs.extend((a,b) for kind,a,b in historical_women.family() if kind=='parent_child')
        for parent, child in pairs:
            if parent in rulers:
                children.setdefault(child, []).append(rulers[parent])
        return children

    def _spawn_eligible(self, state):
        """Annual eligibility never fills missing stats or revives existing IDs."""
        from . import dated_events

        ruler_children = self._ruler_child_appearance_cities(state)
        placements = {}
        if self.catalog.data.get('historical_women'):
            from . import historical_women
            placements = historical_women.arrivals(self.catalog, state)
        if women_debut.FIELD in state.extension:
            women_debut.advance(self, state, ruler_children, placements)
        foundings = state.extension.get('dated_events', {}).get('foundings', {})
        founding_members = {person_id for rule in dated_events.foundings(self.catalog)
                            if rule['id'] not in foundings for person_id in rule['members']}
        for ident, row in self.catalog.by_id.items():
            if ident in state.officers or self.catalog.profiles[ident].missing:
                continue
            if women_debut.FIELD in state.extension and women_debut.early(self.catalog, ident, state.year):
                continue
            person = self.catalog.definitions[row['person_id']]
            city = self.catalog.data['appearance_locations'].get(person.person_id)
            windows = self.catalog.data.get('appearance_windows', {}).get(person.person_id)
            # A pre-2.22 later opening may still lack the two returned envoys.
            # Their original paid voyages must land first. Never revive an officer.
            if person.person_id in southern_mission.ENVOYS:
                if state.extension.get(southern_mission.COMMAND, {}).get('stage') == 'survey':
                    continue
                era = self.catalog.data.get('era_assignments', {}).get(person.person_id, {})
                if not windows and era.get('status') == 'serving':
                    plan = era['appearance_plan']
                    windows = [dict(plan, faction=era['faction'], resolve_death_year=True)]
            resolve_death_year = False
            faction = None
            if windows is not None:
                current = next((w for w in windows if tuple(w['start']) <=
                    (state.year, state.month) <= tuple(w['end'])), None)
                if current is None:
                    continue
                city = current['city']
                resolve_death_year = current.get('resolve_death_year') is True
                faction = current.get('faction')
            if person.person_id in placements:
                city, faction = placements[person.person_id]
            ys = year_state(person, state.year)
            if ys != YearState.AVAILABLE and not (ys == YearState.DEATH_YEAR_REVIEW and resolve_death_year):
                continue
            # Named founding events require their local free roster.
            parents = ruler_children.get(person.person_id)
            if parents and city in self.catalog.map_cities and person.person_id not in founding_members:
                authored = state.cities.get(city)
                if not authored or all(authored.owner != owner for owner, _ in parents):
                    city = next((home for _, home in parents if home), city)
            if faction:
                # Prefer the authored post. A captured or full city can be
                # replaced by another city that the appointing faction holds.
                eligible = (home for home in state.cities.values() if home.owner == faction
                            and self._city_occupancy(state, home) < self.catalog.rules.city_officer_capacity)
                home = min(eligible, key=lambda home: (home.id != city, home.id), default=None)
                if home is None:
                    continue
                city = home.id
            if city not in state.cities:
                continue
            state.officers[ident] = initialize_officer(person, ident, scholarship.base(self.catalog, state, ident),
                **appearance_values(self.catalog.profiles[ident], row.get('initialization'), faction_id=faction),
                faction_id=faction,
                year=state.year, rules=self.catalog.rules, resolve_death_year=resolve_death_year)
            city_name = self.catalog.map_cities[city]['name']
            if faction:
                home.roster.officer_ids.append(ident)
                if person.person_id in southern_mission.ENVOYS:
                    self._note(state, f'{person.name}出使歸來，在{city_name}歸隊。')
                else:
                    self._note(state, f'{person.name}已到登场年代，在{city_name}出仕。')
            else:
                state.extension['free_locations'][str(ident)] = city
                self._note(state, f'{person.name}已到登场年代，在{city_name}待访。')

    def _runtime_year_state(self, state, person):
        # Existing officers can outlive their normal window, but an opening
        # never gains people who had already died in an earlier year.
        ignore_death = (state.extension.get('lifespan') == 'none'
                        and person.death_year is not None
                        and person.death_year >= self.catalog.data['start_year'])
        person = three_visits.runtime_definition(state, person)
        if women_debut.FIELD in state.extension and self.catalog.ids.get(person.person_id) in self.catalog.women:
            person = replace(person, service_year=person.birth_year + women_debut.SERVICE)
            return year_state(person, state.year, ignore_death=ignore_death)
        correction = self.catalog.appearance_year_corrections.get(person.person_id)
        if correction and correction[0] <= state.year < correction[1]:
            ident = self.catalog.ids[person.person_id]
            if ident in state.officers:
                # A save may already contain someone born and recruited under
                # the older debut date. Future spawns still use the new date.
                person = replace(person, service_year=correction[0])
        return year_state(person, state.year, ignore_death=ignore_death)

    def _neighbors(self, city, state=None):
        # Neighbor scans only need the directional predicate. Keep this cheap
        # check on the host instead of serializing the same rules for each edge.
        routes = self._known_routes(state)
        phase = getattr(self, '_ai_routes', None)
        if state is not None and phase is not None and phase[0] is self.catalog.data:
            # _known_routes retains each dated, discovered and ice-filtered list for
            # this AI phase. Ownership is checked live by callers, not by this index.
            return list(self._directional_neighbors(routes, phase[1]).get(city, ()))
        neighbors = set()
        for route in routes:
            if city not in (route['from'],route['to']):continue
            target=route['to'] if city==route['from'] else route['from']
            if route_hazards._python_route_allowed(self.catalog.data,route,city,target):neighbors.add(target)
        return sorted(neighbors)

    def _directional_neighbors(self, routes, cache):
        key = ('neighbors', id(routes))
        if key not in cache:
            adjacent = {}
            for route in routes:
                a, b = route['from'], route['to']
                for source, target in ((a, b), (b, a)):
                    if route_hazards._python_route_allowed(self.catalog.data, route, source, target):
                        adjacent.setdefault(source, set()).add(target)
            cache[key] = {node: tuple(sorted(ends)) for node, ends in adjacent.items()}
        return cache[key]

    def _personnel_actor(self, state, city, ident):
        ident = parse_officer_ref(ident, self.catalog.rules)
        if ident in self._march_ids(state): raise GameError('这名武将正在行军。')
        if ident not in city.roster.officer_ids or not state.officers[ident].alive or state.officers[ident].health < 1:
            raise GameError('请选择本城健康的武将。')
        return state.officers[ident]

    def _free_candidates(self, state, city):
        near = {city.id} | {k for k in self._neighbors(city.id,state) if k in state.cities and state.cities[k].owner in {city.owner, 'neutral'}}
        return [i for i, o in state.officers.items() if o.alive and o.faction_id is None
                and state.extension['free_locations'].get(str(i)) in near
                and i not in state.extension.get('civil_staff', {}).get('discharges', {})
                and self._runtime_year_state(state, self.person_definition(state, i))
                in {YearState.AVAILABLE, YearState.DEATH_YEAR_REVIEW}]

    def _recruit_officer(self, state, payload):
        city = self._owned_city(state, payload.get('city'), action=True)
        actor = self._personnel_actor(state, city, payload.get('actor'))
        self._attempt_recruitment(state, city, actor, payload.get('officer'))

    def _staff_recruit(self, state, payload):
        city = self._owned_city(state, payload.get('city'), action=True)
        self._staff_recruit_for_owner(state, city, payload.get('actor'), payload.get('officer'), state.player)

    def _staff_recruit_for_owner(self, state, city, actor_id, target_id, owner):
        if state.phase not in {'city', 'ai'} or city.owner != owner or owner == 'neutral':
            raise GameError('当前不能由地方文吏执行寻访。')
        command_books.require(state, owner, 'staff_recruit')
        person = state.extension['civil_staff']['people'].get(actor_id) if isinstance(actor_id, str) else None
        if (not person or person['city'] != city.id or person['owner'] != owner
                or not person['working'] or person['health'] < 1):
            raise GameError('请选择本城健康且正常任职的文吏。')
        actor = self._personnel_actor(state, city, actor_id)
        self._attempt_recruitment(state, city, actor, target_id)

    def _attempt_recruitment(self, state, city, actor, target_id, *, sponsored=False):
        """Historical officers and hired clerks use the same personnel formula."""
        command_books.require(state, city.owner, 'recruit_officer')
        ident = parse_officer_ref(target_id,self.catalog.rules)
        if ident not in self._free_candidates(state, city):
            raise GameError('目标尚未登场、已仕官，或不在本城及可访问的邻城。')
        if self._city_occupancy(state, city) >= self.catalog.rules.city_officer_capacity:
            raise GameError(f'本城已满{self.catalog.rules.city_officer_capacity}人，招募未执行。')
        fee = self.catalog.data['rules']['recruit_officer_gold']
        if city.gold < fee: raise GameError('招募金钱不足。')
        from .domestic import can_attempt,record_attempt
        if not can_attempt(state,city.owner,ident):raise GameError('本势力本旬已尝试招募该武将。')
        candidate = state.officers[ident]
        from .domestic import personnel_chance
        chance = personnel_chance(actor,candidate,'recruit_officer',state=state,sponsored=sponsored)
        success = state.rng.next()%100 < chance
        record_attempt(state,city.owner,ident,success)
        city.gold -= fee; command_books.spend(state, city, 'recruit_officer')
        state.extension['officer_actions'][str(actor.runtime_id)] = state.turn
        if success:
            from . import officer_bonds
            officer_bonds.allegiance(state,actor.runtime_id,ident)
            candidate.faction_id=city.owner
            leader = state.extension['leaders'].get(city.owner)
            virtue = state.officers[leader].profile.virtue if leader in state.officers else actor.profile.virtue
            candidate.loyalty=recruitment_loyalty(virtue,candidate.loyalty)
            officer_relations.apply(self,state,ident)
            city.roster.officer_ids.append(ident)
            state.extension['free_locations'].pop(str(ident),None)
            state.extension['officer_actions'][str(ident)] = state.turn
        actor_name = self.person_name(state, actor.runtime_id)
        self._note(state,f'{actor_name}寻访{self.person_name(state, ident)}，招募{"成功" if success else "未获应允"}，花费{fee}金。')

    def _persuadable(self, state, city):
        enemies = [state.cities[key] for key in sorted(set(self._neighbors(city.id, state)))
                   if key in state.cities and state.cities[key].owner not in (city.owner, 'neutral')]
        if not enemies:
            return []
        marching = self._march_ids(state)
        rulers = set(state.extension['leaders'].values())
        return [ident for enemy in enemies for ident in enemy.roster.officer_ids
                if state.officers[ident].alive and state.officers[ident].loyalty < 100
                and ident not in marching and ident not in rulers]

    def _persuade_officer(self,state,payload):
        city=self._owned_city(state,payload.get('city'),action=True)
        actor=self._personnel_actor(state,city,payload.get('actor'))
        ident=parse_officer_ref(payload.get('officer'),self.catalog.rules)
        if ident not in self._persuadable(state,city):raise GameError('只能劝降邻城的非君主敌将。')
        if self._city_occupancy(state, city)>=self.catalog.rules.city_officer_capacity:
            raise GameError(f'本城已满{self.catalog.rules.city_officer_capacity}人，劝降未执行。')
        fee=self.catalog.data['rules']['persuade_officer_gold']
        if city.gold<fee:raise GameError('劝降金钱不足。')
        from .domestic import can_attempt,record_attempt
        if not can_attempt(state,city.owner,ident):raise GameError('本势力本旬已尝试招募该武将。')
        self._attempt_defection(state,city,actor,ident)
        self._reconcile_factions(state)

    def _attempt_defection(self,state,city,actor,ident):
        command_books.require(state, city.owner, 'persuade_officer')
        fee=self.catalog.data['rules']['persuade_officer_gold']
        if city.gold<fee:raise GameError('劝降金钱不足。')
        from .domestic import can_attempt, personnel_chance, record_attempt
        if not can_attempt(state,city.owner,ident):raise GameError('本势力本旬已尝试招募该武将。')
        target=state.officers[ident]
        chance=personnel_chance(actor, target, 'persuade_officer',state=state)
        success=state.rng.next()%100<chance
        record_attempt(state,city.owner,ident,success)
        city.gold-=fee;command_books.spend(state, city, 'persuade_officer')
        state.extension['officer_actions'][str(actor.runtime_id)]=state.turn
        if success:
            origin=next(c for c in state.cities.values() if ident in c.roster.officer_ids)
            origin.roster.officer_ids.remove(ident);city.roster.officer_ids.append(ident)
            from . import officer_bonds
            officer_bonds.allegiance(state,actor.runtime_id,ident,target.faction_id)
            target.faction_id=city.owner
            leader=state.extension['leaders'][city.owner]
            target.loyalty=recruitment_loyalty(state.officers[leader].profile.virtue,target.loyalty)
            officer_relations.apply(self,state,ident)
            state.extension['officer_actions'][str(ident)]=state.turn
        self._note(state,f'{self.person_name(state, actor.runtime_id)}劝说{self.person_name(state, ident)}，{"转属成功" if success else "遭到拒绝"}，花费{fee}金。')

    def _transfer_selection(self, state, payload, *, action=False):
        source = self._owned_city(state, payload.get('source'), action=action)
        destination = self._owned_city(state, payload.get('target'))
        ids = payload.get('officers')
        if (source.id == destination.id or not isinstance(ids, list)
                or not 1 <= len(ids) <= self.catalog.rules.city_officer_capacity):
            raise GameError('请选择不同的目的城和不重复的调动名单。')
        ids = [self._personnel_actor(state, source, ident).runtime_id for ident in ids]
        if len(ids) != len(set(ids)):
            raise GameError('请选择不同的目的城和不重复的调动名单。')
        return source, destination, ids

    def _transfer(self,state,payload):
        source, destination, ids = self._transfer_selection(state, payload, action=True)
        supply_detour = payload.get('supply_detour', False)
        if type(supply_detour) is not bool:
            raise GameError('请选择有效的行军路线。')
        self._queue_march(state,source,destination,ids,'transfer',payload.get('route_mode','fastest'),
                          supply_detour=supply_detour)

    def _start_expanded_battle(self,state,source,target,ids,*,paid=False,march_supply=None,arrival_city=None,
                               manual_deployment=False,coalition=None,empty_capture_actor=None,arrival_road=None):
        if not paid: command_books.require(state, source.owner, 'depart')
        if coalition is None:
            selected=select_deployment(source.roster,ids,state.officers)
        else:
            selected=tuple(ids)
            if (not paid or not 1<=len(selected)<=self.catalog.rules.battle_officers_per_side
                    or len(set(selected))!=len(selected) or {str(i) for i in selected}!=set(coalition['sources'])):
                raise ValueError('Invalid coalition deployment')
            for city_id in set(coalition['sources'].values()):
                members=[i for i in selected if coalition['sources'][str(i)]==city_id]
                select_deployment(state.cities[city_id].roster,members,state.officers)
        cost=0 if paid else grain_units.amount(max(1,sum(state.officers[i].troops for i in selected)//25))
        if not paid and source.grain<cost: raise GameError('出征粮食不足。')
        marching=self._march_ids(state)
        defenders=sorted((i for i in target.roster.officer_ids if i not in marching and state.officers[i].troops>0 and state.officers[i].health>0),key=lambda i:(-state.officers[i].troops,ref_sort_key(i)))[:10]
        def units(ids): return [{'id':i,'troops':state.officers[i].troops,'start':state.officers[i].troops,'martial':state.officers[i].profile.martial_strength} for i in ids]
        support={str(i):{'health':state.officers[i].health,'energy':18,'stunned':0,'guard':0} for i in [*selected,*defenders]}
        from .domestic import unit_morale
        from . import seismic_damage, epidemic_effects, public_works
        wall_bonus = public_works.benefit(state, target.id, 'fort')
        if arrival_road and self.catalog.data.get('historic_roads'):
            from . import road_stations
            wall_bonus += road_stations.defence(state,target.id,arrival_road)
        road_bonus = (public_works.road_bonus(state, source.id, target.id, route=arrival_road)
                      if source.id == 'hanzhong' else 0)
        penalty = seismic_damage.spirit_penalty(seismic_damage.wall_loss(state, target.id))
        attacking = epidemic_effects.battle_penalty(state,source.id,target.id,source.owner)
        defending = epidemic_effects.spirit_penalty(state,target.id,target.owner)
        for ident in [*selected,*defenders]:
            bonus = road_bonus // 2 if ident in selected else wall_bonus
            support[str(ident)]['morale'] = min(100, unit_morale(self, state, ident) + bonus)
            if ident in selected and paid:
                spirit = state.extension.get('domestic', {}).get('march_spirit', {}).get(str(ident), 100)
            else:
                home = source.id if ident in selected else target.id
                spirit = state.extension.get('city_development', {}).get('cities', {}).get(home, {}).get('garrison_spirit', 100)
            spirit = max(0, spirit-(attacking if ident in selected else defending))
            if penalty and ident in defenders:
                spirit = max(0, spirit-penalty)
            if spirit < 100:
                support[str(ident)]['garrison_spirit'] = spirit
        state.battle_counter+=1
        state.battle={'id':f'battle-{state.battle_counter}','source':source.id,'target':target.id,'attacker':source.owner,'defender':target.owner,
                      'attackers':units(selected),'defenders':units(defenders),'used':[],'round':1,'outcome':None,'supply_cost':cost,
                      'log':[f'{self.catalog.map_cities[source.id]["name"]}向{self.catalog.map_cities[target.id]["name"]}出征。'],
                      'extended':{'support':support,'duel':None,'duel_history':[],'ambush':None,'surrenders':{},'withdrawn':None}}
        if coalition is not None:
            state.battle['extended']['coalition']=coalition
            if not defenders and empty_capture_actor is not None:
                state.battle['extended']['capture_actor']=empty_capture_actor
        battle_experience.initialize(state.battle)
        battle_grid.initialize(self,state,state.battle,directional=True,arrival_city=arrival_city)
        if state.extension.get(field_ambush.FIELD) == field_ambush.VERSION:
            state.battle['extended'][field_ambush.SLOTS] = {}
        if not paid:
            source.grain-=cost
            command_books.spend(state, source, 'depart')
        battle_supply.initialize(state,state.battle,march_supply=march_supply)
        state.phase='battle'
        state.extension['officer_actions'].update({str(i):state.turn for i in selected})
        self._note(state,state.battle['log'][0])
        from . import seismic_field
        seismic_field.battle_day(self, state, state.battle)
        observing = state.player == observer.SEAT
        if observing or state.player in (source.owner,target.owner):
            self._emit_event(state,'battle_started',person_ids=[state.officers[i].person_id for i in [*selected[:1],*defenders[:1]]],
                city_ids=[source.id,target.id],factions=[source.owner,target.owner],
                details=dict(battle_id=state.battle['id'],attacker=source.owner,defender=target.owner),
                audience='world' if observing else 'player')
        if not defenders: state.battle['outcome']='victory';state.phase='result'
        # Deployment makes participants unavailable for local civil duties.
        from . import treasures
        treasures.synchronize(self,state)
        # Only an interactive arrival requests this new setup stage. Private
        # preconfigured battle constructors keep their existing ready layout.
        if manual_deployment and state.phase=='battle':
            battle_auto_deployment.initialize(self,state,state.battle)
        if state.phase=='battle' and state.player==target.owner and not battle_placement.pending(state.battle):
            self._run_tactical_ai_turn(state)

    def _battle_place(self,state,payload):
        b=state.battle
        if (state.phase!='battle' or not b or payload.get('battle_id')!=b['id']
                or set(payload)!={'battle_id','actor','x','y'} or not battle_placement.pending(b)):
            raise GameError('目前沒有待確認的武將布陣。')
        try:
            ident=parse_officer_ref(payload.get('actor'),self.catalog.rules)
        except (TypeError,ValueError):
            raise GameError('請選擇目前待布陣的武將。') from None
        battle_placement.confirm(self,state,b,ident,payload['x'],payload['y'])
        # Attacker-first remains the battle rule. A defending human gets to
        # place everyone before this one existing opening AI phase can run.
        if not battle_placement.pending(b) and state.player==b['defender']:
            self._run_tactical_ai_turn(state)

    def _player_sides(self,state):
        if battle_grid.player_side(state,state.battle)=='attackers':
            return 'attackers','defenders'
        return 'defenders','attackers'

    def _battle_selection(self,state,payload,*,allow_duel=False):
        b=state.battle
        if state.phase!='battle' or not b or payload.get('battle_id')!=b['id']:
            raise GameError('当前没有待操作的战斗。')
        if b['extended']['duel'] and not allow_duel: raise GameError('请先完成或退出当前单挑。')
        if b['extended'].get('siege'):raise GameError('請先完成目前的攻城戰。')
        own,foe=self._player_sides(state)
        a_id=parse_officer_ref(payload.get('actor'),self.catalog.rules)
        t_id=parse_officer_ref(payload.get('target'),self.catalog.rules)
        actor=next((u for u in b[own] if u['id']==a_id and u['troops']>0),None)
        target=next((u for u in b[foe] if u['id']==t_id and u['troops']>0),None)
        modern='tactical' in b['extended']
        if actor is None or target is None or (not modern and actor['id'] in b['used']):
            raise GameError('请选择可行动的本方部队与有效敌军。')
        if not battle_grid.player_controls(state,b,actor):
            raise GameError(battle_grid.ALLY_CONTROL_REASON)
        if modern and b['extended']['tactical']['side']!=own:
            raise GameError('目前不是本方的戰術行動階段。')
        return b,actor,target,own,foe

    def _battle_result(self,state,*,claimant=None):
        b=state.battle
        battle_conditions.drop_removed(b)
        attacking=any(u['troops']>0 for u in b['attackers'])
        defending=any(u['troops']>0 for u in b['defenders'])
        if not attacking and not defending:
            b['outcome']='retreat';b['log'].append('双方部队均已败退，城池归属不变。')
        elif not defending: b['outcome']='victory'
        elif not any(u['troops']>0 for u in b['attackers']): b['outcome']='defeat'
        if b['outcome']:
            battle_grid.record_coalition_capture(b,claimant)
            state.phase='result';b['extended']['duel']=None
        b['log'][:]=b['log'][-80:]

    def _counter(self,state,foe,actor):
        from .difficulty import get_settings
        from .tactical_ai import choose_action
        b=state.battle
        if 'tactical' in b['extended']:return
        if actor['troops']<=0:return
        own='defenders' if foe=='attackers' else 'attackers'
        choice=choose_action(state,b,foe,own,self.catalog.map_cities[b['target']]['terrain'],TACTICS,
            game=self,settings=get_settings(state),damage_percent=self.catalog.data['rules']['battle_damage_percent'],responding=True)
        if choice:self._perform_battle_action(state,choice,foe,own,finish=False,counter=True)

    def _trigger_ambush(self,state,actor,own,*,counter=False,path=None):
        """A trap belongs to its actor's side; only an opposing action trips it."""
        b=state.battle;x=b['extended']
        if field_ambush.SLOTS in x:
            side = 'defenders' if own == 'attackers' else 'attackers'
            if side not in x[field_ambush.SLOTS]:
                return
            if path is None:
                path = [x['tactical']['positions'][str(actor['id'])]]
            trap = field_ambush.take(b, side, path)
            if trap is None:
                return
            ambusher = next(u for u in b[side] if u['id'] == trap['actor'])
        else:
            trap=x['ambush']
            if not trap:return
            side=next((key for key in ('attackers','defenders') if any(u['id']==trap['actor'] for u in b[key])),None)
            ambusher=next((u for key in ('attackers','defenders') for u in b[key] if u['id']==trap['actor']),None)
            if ambusher is None or ambusher['troops']<=0:x['ambush']=None;return
            if side==own:return
            if 'tactical' in x:
                points=x['tactical']['positions']
                a,t=points[str(ambusher['id'])],points[str(actor['id'])]
                if max(abs(a['x']-t['x']),abs(a['y']-t['y']))>5:return
            x['ambush']=None
        before=presentation.snapshot(self,state)
        loss=min(actor['troops'],max(1,state.officers[trap['actor']].profile.intellect*2))
        actor['troops']-=loss
        battle_experience.attack(b,ambusher['id'],actor['id'],loss,ordinary=False,cause='ambush')
        if field_ambush.SLOTS in x:
            b['log'].append(f'第{b["round"]}日伏兵觸發，{self.person_name(state,actor["id"])}損兵{loss}。')
        else:
            b['log'].append(f'十面埋伏触发，{self.person_name(state, actor["id"])}损兵{loss}。')
        presentation.record(self,state,before,kind='ambush',actor=ambusher['id'],
            target=actor['id'],own=side,counter=counter,tactic=11,effect='ambush')

    def _perform_battle_action(self,state,choice,own,foe,*,finish=False,counter=False):
        b=state.battle
        if choice['kind']=='retreat':
            from . import battle_doctrine
            if not battle_doctrine.exhausted(state,b,own):return False
            b['extended']['withdrawn']=own
            battle_experience.voluntary_withdrawal(b)
            b['outcome']='retreat'
            state.phase='result'
            b['log'].append('攻軍糧將盡，兵力懸殊，主將下令撤軍。')
            return True
        if choice['kind']=='wait':
            self._end_tactical_side(state)
            return True
        actor=next((u for u in b[own] if u['id']==choice['actor'] and u['troops']>0),None)
        if actor is None:return False
        if choice['kind']=='move':
            self._execute_battle_move(state,actor,choice['x'],choice['y'],own,foe,finish=finish)
            return True
        if choice['kind']=='facility':
            fields={'battle_id','actor','action','batches','slot','item'}
            battle_services.execute(self,state,{key:value for key,value in choice.items() if key in fields},side=own)
            return True
        target=next((u for u in b[foe] if u['id']==choice['target'] and u['troops']>0),None)
        if target is None:return False
        if choice['kind']=='tactic':
            self._execute_tactic(state,actor,target,own,foe,choice['tactic'],finish=finish,counter=counter)
        else:self._execute_attack(state,actor,target,own,foe,finish=finish,counter=counter)
        return True

    def _end_tactical_side(self,state):
        b=state.battle
        if battle_placement.pending(b):
            raise GameError(battle_placement.REASON)
        battle_supply.ensure(state,b)
        battle_reinforcements.auto_dispatch(self, state, b, b['extended']['tactical']['side'])
        change=battle_grid.end_side(state,b)
        b['used']=[]
        if change['advanced_day']:
            field_ambush.end_day(b)
            battle_supply.end_day(self,state,b)
            from . import seismic_field
            seismic_field.battle_day(self, state, b)
            battle_grid.record_coalition_capture(b)
        if change['timed_out'] and state.phase=='battle':
            b['extended']['withdrawn']='attackers'
            b['outcome']='retreat';state.phase='result'
            b['log'].append('三十日戰期已滿，攻方撤退。')
        if change['advanced_day']:
            source=battle_conditions.qimen_source(state,b)
            old_experience=state.officers[source].experience if source is not None else 0
            before=presentation.snapshot(self,state)
            changes=battle_conditions.advance_daily(state,b)
            ticks=[]
            for change_row in changes:
                ident=deserialize_officer_ref(change_row['id'],self.catalog.rules)
                if change_row['kind']=='qimen':
                    ticks.append({key:change_row[key] for key in ('id','before','remaining','troops_before','troops_after','loss')})
                    b['log'].append(f'{self.person_name(state,ident)}受到奇門日界效果，損兵{change_row["loss"]}，剩餘計數{change_row["remaining"]}。')
                if not change_row['remaining']:
                    label={'chain':'連環','qimen':'奇門遁甲'}.get(change_row['kind'],'虛兵')
                    b['log'].append(f'{self.person_name(state,ident)}的{label}效果消退。')
            if ticks:
                gain=state.officers[source].experience-old_experience
                self._battle_result(state,claimant=source)
                if hasattr(self,'_emit_event') and battle_grid.player_side(state,b):
                    people=list(dict.fromkeys([state.officers[source].person_id]+[
                        state.officers[deserialize_officer_ref(tick['id'],self.catalog.rules)].person_id for tick in ticks]))
                    self._emit_event(state,'tactic',person_ids=people,city_ids=[b['target']],
                        factions=[b['attacker'],b['defender']],details=dict(tactic=15,success=True,
                            condition='qimen',qimen_phase='daily',qimen_ticks=ticks,
                            experience_id=str(source),experience_gain=gain))
                source_side=next(side for side in battle_grid.SIDES if any(u['id']==source for u in b[side]))
                presentation.record(self,state,before,kind='tactic',actor=source,
                    target=deserialize_officer_ref(ticks[0]['id'],self.catalog.rules),own=source_side,
                    tactic=15,effect='qimen_daily',success=True)
        if change['advanced_day']:
            if state.phase == 'battle':
                battle_reinforcements.arrive(self, state, b)
            elif b['extended']['withdrawn']:
                battle_experience.withdraw_side(b)
        b['log'][:]=b['log'][-80:]
        return change

    def _run_tactical_ai_turn(self,state,*,release_allies=False):
        """Finish the allied handoff and the opposing side within shared AP."""
        from .difficulty import get_settings
        from .tactical_ai import choose_action
        b=state.battle
        if not b or 'tactical' not in b['extended'] or battle_placement.pending(b):return
        player_side,_=self._player_sides(state)
        for _ in range(128):  # maximum60 AP, bounded paid facility visits, and pass
            if state.phase!='battle' or b['extended']['duel'] or b['extended'].get('siege'):return
            side=b['extended']['tactical']['side']
            allowed=None
            if side==player_side:
                if not release_allies:return
                allowed={unit['id'] for unit in b[side] if not battle_grid.player_controls(state,b,unit)}
            else:
                release_allies=False
            foe='defenders' if side=='attackers' else 'attackers'
            if b['extended']['tactical']['points'][side]<=0:
                self._end_tactical_side(state);continue
            choice=choose_action(state,b,side,foe,self.catalog.map_cities[b['target']]['terrain'],TACTICS,
                game=self,settings=get_settings(state),damage_percent=self.catalog.data['rules']['battle_damage_percent'],
                allowed_actors=allowed)
            if choice is None or choice['kind']=='wait':
                self._end_tactical_side(state)
            elif not self._perform_battle_action(state,choice,side,foe,finish=False,counter=True):
                raise GameError('敵方沒有可執行的戰術行動。')
            self._battle_result(state)
        raise GameError('敵方戰術行動未能在機動力範圍內結束。')

    def _finish_action(self,state,actor,own,foe,*,respond=True,claimant=None):
        b=state.battle
        if claimant is None and own=='attackers':
            claimant=actor['id']
        if b['extended'].get('siege'):
            if not b['extended']['duel']:siege.finish_duel(self,state)
            return
        if 'tactical' in b['extended']:
            # used is an activity record, never a per-unit action cap.
            if (own==self._player_sides(state)[0] and battle_grid.player_controls(state,b,actor)
                    and actor['id'] not in b['used']):
                b['used'].append(actor['id'])
            self._battle_result(state,claimant=claimant)
            if state.phase=='battle' and not b['extended']['duel']:
                if b['extended']['tactical']['points'][own]<=0:
                    self._end_tactical_side(state)
                if state.phase=='battle':self._run_tactical_ai_turn(state)
            b['log'][:]=b['log'][-80:]
            return
        if actor['id'] not in b['used']: b['used'].append(actor['id'])
        self._battle_result(state)
        if state.phase=='battle' and respond:self._counter(state,foe,actor)
        self._battle_result(state)
        if state.phase=='battle' and all(u['id'] in b['used'] for u in b[own] if u['troops']>0):
            b['used']=[];b['round']+=1
            battle_supply.end_day(self,state,b)
            from . import seismic_field
            seismic_field.battle_day(self, state, b)
            for s in b['extended']['support'].values():s['energy']=min(18,s['energy']+4)
        b['log'][:]=b['log'][-80:]

    def _battle_move(self,state,payload):
        b=state.battle
        if state.phase!='battle' or not b or payload.get('battle_id')!=b['id'] or b['extended']['duel'] or b['extended'].get('siege'):
            raise GameError('目前沒有可移動的戰鬥。')
        own,foe=self._player_sides(state)
        ident=parse_officer_ref(payload.get('actor'),self.catalog.rules)
        actor=next((u for u in b[own] if u['id']==ident and u['troops']>0),None)
        if actor is None:raise GameError('請選擇仍可作戰的本方部隊。')
        if not battle_grid.player_controls(state,b,actor):
            raise GameError(battle_grid.ALLY_CONTROL_REASON)
        self._execute_battle_move(state,actor,payload.get('x'),payload.get('y'),own,foe,finish=True)

    def _execute_battle_move(self,state,actor,x,y,own,foe,*,finish=False):
        b=state.battle
        battle_supply.ensure(state,b)
        if b['extended']['tactical']['side']!=own:
            raise GameError('目前不是本方的戰術行動階段。')
        before=presentation.snapshot(self,state)
        quote=battle_grid.move(self,state,b,actor,x,y)
        b['log'].append(f'{self.person_name(state,actor["id"])}移動至（{x+1},{y+1}），消耗機動力{quote["cost"]}。')
        presentation.record(self,state,before,kind='move',actor=actor['id'],own=own,
            counter=own!=self._player_sides(state)[0],
            move=dict(path=quote['path'],cost=quote['cost'],map_id=b['extended']['tactical']['map_id']))
        self._trigger_ambush(state,actor,own,path=quote['path'][1:])
        camp=battle_grid._field(b)['camp']
        if own=='attackers' and (x,y)==camp and actor['troops']>0:
            b['extended']['occupation']=dict(actor=actor['id'],side=own,x=x,y=y)
            b['outcome']='victory';state.phase='result'
            b['log'].append(f'{self.person_name(state,actor["id"])}進入空城砦，攻方取得勝利。')
            b['log'][:]=b['log'][-80:]
            return quote
        if finish:self._finish_action(state,actor,own,foe)
        else:self._battle_result(state,claimant=actor['id'] if own=='attackers' else None)
        return quote

    def _battle_facility(self,state,payload):
        return battle_services.execute(self,state,payload)

    def _battle_wait(self,state,payload):
        b=state.battle
        if state.phase!='battle' or not b or payload.get('battle_id')!=b['id'] or b['extended']['duel'] or b['extended'].get('siege'):
            raise GameError('目前不能結束戰術行動。')
        own,_=self._player_sides(state)
        if b['extended']['tactical']['side']!=own:
            raise GameError('目前不是本方的戰術行動階段。')
        if (own=='attackers' and 'coalition' in b['extended']
                or any(not battle_grid.player_controls(state,b,unit) for unit in b[own])):
            self._run_tactical_ai_turn(state,release_allies=True)
        else:
            self._end_tactical_side(state)
            if state.phase=='battle':self._run_tactical_ai_turn(state)

    def _expanded_attack(self,state,payload):
        b,actor,target,own,foe=self._battle_selection(state,payload)
        self._execute_attack(state,actor,target,own,foe)

    def _siege_command(self,kind):
        handlers={'siege_form':siege.form,'siege_orders':siege.orders,
                  'siege_step':siege.step,'siege_withdraw':siege.withdraw}
        return lambda state,payload:handlers[kind](self,state,payload)

    def _synchronize_siege(self,state):
        siege.synchronize_duel(state)

    def _execute_attack(self,state,actor,target,own,foe,*,finish=True,counter=False):
        b=state.battle
        battle_supply.ensure(state,b)
        modern='tactical' in b['extended']
        if modern:
            reason=battle_grid.attack_reason(b,actor,target,own)
            if reason:raise GameError(reason)
            battle_grid.spend(b,own,battle_grid.ATTACK_COST)
            self._clear_phantom(state,target['id'])
        context=battle_grid.encounter_context(b,actor,target)
        self._trigger_ambush(state,actor,own,counter=counter)
        if modern and context and actor['troops']>0 and not b['extended']['support'][str(actor['id'])]['stunned']:
            siege.begin(self,state,actor,target,context)
            if not siege.player_engaged(state):siege.auto(self,state)
            return
        receipt_context=({key:context[key]for key in ('fort','map_id','cell')}
                         if context and context.get('mode','siege')=='siege' else None)
        attacked=self._attack_hit(state,actor,target,own,counter=counter,siege=receipt_context)
        if modern and attacked:
            # Contact enters the two-sided soldier encounter. The surviving
            # defending unit may answer within that same paid encounter; this
            # is not a free whole-side AI action or a recursively paid attack.
            self._contact_retaliation(state,target,actor,foe,siege=receipt_context)
        claimant = actor['id'] if own=='attackers' else target['id']
        if finish:self._finish_action(state,actor,own,foe,claimant=claimant)
        else:self._battle_result(state,claimant=claimant)

    def _attack_hit(self,state,actor,target,own,*,counter=False,siege=None):
        """One authoritative blow using the same damage/status kernel either way."""
        b=state.battle
        before=presentation.snapshot(self,state)
        if actor['troops']<=0:
            presentation.record(self,state,before,kind='attack',actor=actor['id'],
                target=target['id'],own=own,counter=counter,success=False,skipped=True,
                effect='siege' if siege else None,siege=siege)
            return False
        s=b['extended']['support'][str(actor['id'])]
        skipped=bool(s['stunned'])
        if skipped:
            s['stunned']-=1;b['log'].append(f'{self.person_name(state, actor["id"])}受扰乱，行动跳过。')
        else:
            loss=self._damage(state,actor,target)
            defense=b['extended']['support'][str(target['id'])]
            if defense['guard']:loss=max(1,loss//2);defense['guard']-=1
            target['troops']-=loss;b['log'].append(f'{self.person_name(state, actor["id"])}{"反击" if counter else "攻击"}{self.person_name(state, target["id"])}，损兵{loss}。')
            battle_experience.attack(b,actor['id'],target['id'],loss,cause='counterattack' if counter else 'attack')
        presentation.record(self,state,before,kind='attack',actor=actor['id'],
            target=target['id'],own=own,counter=counter,success=not skipped,skipped=skipped,
            effect='siege' if siege else None,siege=siege)
        return not skipped

    def _contact_retaliation(self,state,defender,attacker,side,*,siege=None):
        """Only this surviving contact opponent replies; no AP, policy or ambush."""
        b=state.battle;support=b['extended']['support']
        if (defender['troops']<=0 or attacker['troops']<=0
                or support[str(defender['id'])]['health']<=0
                or support[str(attacker['id'])]['health']<=0
                or str(defender['id']) in b['extended']['surrenders']):
            return False
        return self._attack_hit(state,defender,attacker,side,counter=True,siege=siege)

    def _tactic(self,state,payload):
        b,actor,target,own,foe=self._battle_selection(state,payload)
        tid=integer(payload.get('tactic'),0,15,'tactic')
        self._execute_tactic(state,actor,target,own,foe,tid)

    def _clear_phantom(self,state,ident):
        # This existing hook now clears either native low-state movement lock.
        # A sibling unit can already be removed inside this transaction;
        # clear() permits that narrow state until the result hook cleans it.
        kind=state.battle['extended'].get('conditions',{}).get('units',{}).get(str(ident),{}).get('kind')
        if battle_conditions.clear(state.battle,ident):
            label={'chain':'連環','qimen':'奇門遁甲'}.get(kind,'虛兵')
            state.battle['log'].append(f'{self.person_name(state,ident)}的{label}效果解除。')

    def _execute_tactic(self,state,actor,target,own,foe,tid,*,finish=True,counter=False):
        battle_supply.ensure(state,state.battle)
        from .tactical_ai import tactic_reason
        b=state.battle
        title,cost,effect,_=TACTICS[tid];x=b['extended'];support=x['support'];a=support[str(actor['id'])]
        terrain=self.catalog.map_cities[b['target']]['terrain']
        reason=tactic_reason(state,b,actor,target,own,foe,terrain,TACTICS[tid])
        if reason:raise GameError(reason)
        if 'tactical' in x:
            battle_grid.spend(b,own,battle_grid.TACTIC_COSTS[tid])
            # The paid confirmation clears the actual target before effect
            # adjudication, including an interruption by the remake's ambush.
            # ID11 selects self; sharing this with AI is a declared adaptation.
            self._clear_phantom(state,actor['id'] if tid==11 else target['id'])
        self._trigger_ambush(state,actor,own,counter=counter)
        before=presentation.snapshot(self,state)
        if actor['troops']<=0:
            presentation.record(self,state,before,kind='tactic',actor=actor['id'],
                target=target['id'],own=own,counter=counter,tactic=tid,effect=effect,
                success=False,skipped=True)
            if finish:self._finish_action(state,actor,own,foe)
            else:self._battle_result(state)
            return
        enemies=[u for u in b[foe] if u['troops']>0];p=state.officers[actor['id']].profile;t=state.officers[target['id']]
        if 'tactical' not in x:a['energy']-=cost
        from .tactic_effects import success_chance
        chance=success_chance(state,b,actor,target)
        effect_details={}
        modern_qimen=tid==15 and 'tactical' in x
        if effect not in {'ambush','guard'} or modern_qimen:
            battle_experience.attack(b,actor['id'],target['id'])
        if modern_qimen:
            effect_details=dict(condition='qimen',condition_count=0,qimen_phase='cast')
        elif effect=='confuse' and 'tactical' in x:
            effect_details=dict(condition='phantom',condition_count=0)
        elif effect=='chain' and 'tactical' in x:
            effect_details=dict(condition='chain',condition_counts=[])
        elif effect=='surrender':
            from .tactic_effects import conversion_chance
            chance=conversion_chance(state.officers[actor['id']],t,state=state)
            effect_details=dict(success_percent=chance,target_loyalty=t.loyalty,guaranteed_failure=chance==0)
        elif effect=='supply':
            grain=battle_supply.available(state,b,foe)
            effect_details=dict(affected_side=foe,grain_before=grain,grain_after=grain,grain_loss=0)
        success=(effect in {'ambush','guard'} and not modern_qimen) or chance>0 and state.rng.next()%100<chance
        if not success:b['log'].append(f'{self.person_name(state, actor["id"])}施放{title}，未能奏效。')
        elif effect=='ambush' and field_ambush.SLOTS in x:
            if actor['troops'] >= field_ambush.COST:
                field_ambush.place(b,actor,own)
                point=x[field_ambush.SLOTS][own]
                b['log'].append(f'第{b["round"]}日，{self.person_name(state,actor["id"])}在（{point["x"]+1},{point["y"]+1}）設伏，支出100兵，有效五個戰日。')
            else:
                success=False
                b['log'].append('受伏擊後兵力不足100，設伏未成。')
        elif effect=='ambush':x['ambush']={'actor':actor['id']};b['log'].append('十面埋伏已設置，等待接近的敵軍行動。')
        elif modern_qimen:
            count=battle_conditions.apply_qimen(b,target['id'],own,state.rng.next()%4)
            battle_experience.effect(b,actor['id'],target['id'])
            effect_details['condition_count']=count
            b['log'].append(f'{self.person_name(state,target["id"])}受到奇門遁甲，移動封鎖計數{count}。')
        elif effect=='guard':a['guard']=2;b['log'].append(f'{title}使本队获得两次减伤。')
        elif effect=='confuse' and 'tactical' in x:
            count=battle_conditions.apply(b,target['id'],own)
            battle_experience.effect(b,actor['id'],target['id'])
            effect_details['condition_count']=count
            b['log'].append(f'{self.person_name(state,target["id"])}受到虛兵，移動封鎖計數{count}。')
        elif effect=='chain' and 'tactical' in x:
            # Keep the recovered BFS water-filtered order. Non-water bridges
            # are not victims and must not consume duration draws.
            for victim in battle_grid.affected_units(b,target,tid,foe):
                count=battle_conditions.apply_chain(b,victim['id'],own,state.rng.next()%2)
                battle_experience.attack(b,actor['id'],victim['id'])
                battle_experience.effect(b,actor['id'],victim['id'])
                effect_details['condition_counts'].append(dict(id=str(victim['id']),remaining=count))
                b['log'].append(f'{self.person_name(state,victim["id"])}受到連環，移動封鎖計數{count}。')
        elif effect in {'confuse','chain'}:
            victims=(battle_grid.affected_units(b,target,tid,foe) if 'tactical' in b['extended']
                else [target] if effect=='confuse' else [target]+[u for u in enemies if u is not target][:2])
            for u in victims:
                if not support[str(u['id'])]['stunned']:
                    battle_experience.effect(b,actor['id'],u['id'])
                support[str(u['id'])]['stunned']=1
                battle_experience.attack(b,actor['id'],u['id'])
            b['log'].append(f'{title}扰乱{len(victims)}隊，下次普通攻擊失效。')
        elif effect=='surrender':
            battle_allegiance.convert(self,state,b,actor,target,own,foe)
        elif effect=='supply':
            from .tactic_effects import fire_arrow_requested
            amount=fire_arrow_requested(battle_supply.available(state,b,foe),p.intellect,state.rng.next()%5)
            loss=battle_supply.destroy(state,b,foe,amount)
            if loss:
                battle_experience.effect(b,actor['id'],target['id'])
            effect_details.update(grain_after=battle_supply.available(state,b,foe),grain_loss=loss)
            b['log'].append(f'火箭燒毀敵軍隨軍兵糧{loss}。')
        else:
            victims=(battle_grid.affected_units(b,target,tid,foe) if 'tactical' in b['extended'] else
                ([target]+[u for u in enemies if u is not target])[:3 if effect=='area' else 2 if effect=='crossbow' else 20 if effect in {'flood','inferno'} else 1])
            burst = battle_command.burst(p)
            for u in victims:
                before_troops, injured = u['troops'], False
                loss=min(u['troops'],max(1,burst + (state.rng.next()%31)))
                if effect=='trap':loss=0
                u['troops']-=loss
                if effect in {'trap','rock'}:
                    hp=support[str(u['id'])]
                    previous_health=hp['health']
                    hp['health']=max(1,previous_health-max(1,p.intellect//4))
                    injured=hp['health']<previous_health
                    if hp['health']==1:u['troops']=0
                battle_experience.attack(b,actor['id'],u['id'],before_troops-u['troops'],injured=injured,ordinary=False,cause=effect)
                if injured and before_troops == u['troops']:
                    battle_experience.effect(b,actor['id'],u['id'])
                if effect=='feint':support[str(u['id'])]['stunned']=1
                b['log'].append(f'{title}命中{self.person_name(state, u["id"])}，损兵{loss}。')
        if hasattr(self,'_emit_event') and battle_grid.player_side(state,b):
            self._emit_event(state,'tactic',person_ids=[state.officers[actor['id']].person_id,state.officers[target['id']].person_id],city_ids=[b['target']],
                factions=[b['attacker'],b['defender']],
                details={'tactic':tid,'success':success,**effect_details})
        presentation.record(self,state,before,kind='tactic',actor=actor['id'],
            target=target['id'],own=own,counter=counter,tactic=tid,effect='qimen' if modern_qimen else effect,success=success)
        if finish:self._finish_action(state,actor,own,foe,respond=effect!='ambush')
        else:self._battle_result(state,claimant=actor['id'] if own=='attackers' else None)

    def _duel_start(self,state,payload):
        b,actor,target,own,foe=self._battle_selection(state,payload)
        a=state.officers[actor['id']].profile.martial_strength;t=state.officers[target['id']].profile.martial_strength
        if b['extended']['support'][str(actor['id'])]['stunned']:raise GameError('受扰乱部队不能挑战单挑。')
        if 'tactical' in b['extended']:
            reason=battle_grid.attack_reason(b,actor,target,own)
            if reason:raise GameError(reason)
            battle_grid.spend(b,own,battle_grid.DUEL_COST)
        before=presentation.snapshot(self,state)
        # An opponent is free to refuse; refusal consumes the challenger's action.
        if state.rng.next()%100>=max(15,min(90,70+(t-a))):
            b['log'].append(f'{self.person_name(state, target["id"])}拒绝单挑。')
            presentation.record(self,state,before,kind='duel_start',actor=actor['id'],target=target['id'],own=own,success=False)
            self._finish_action(state,actor,own,foe);return
        b['extended']['duel']={'actor':actor['id'],'target':target['id'],'round':1,'log':['双方接受单挑。']}
        battle_experience.attack(b,actor['id'],target['id'])
        b['log'].append(f'{self.person_name(state, actor["id"])}与{self.person_name(state, target["id"])}开始单挑。')
        presentation.record(self,state,before,kind='duel_start',actor=actor['id'],target=target['id'],own=own)

    def _duel_action(self,state,payload):
        b=state.battle
        if state.phase!='battle' or not b or payload.get('battle_id')!=b['id'] or not b['extended']['duel']:raise GameError('当前没有单挑。')
        move=payload.get('move')
        if move not in {'strike','guard','feint','withdraw','desperate'}:raise GameError('单挑动作无效。')
        if self.catalog.data.get('equipment_rules',{}).get('combat_enabled',True):
            return self._equipment_duel_action(state,move)
        x=b['extended'];d=x['duel'];own,foe=self._player_sides(state)
        actor=next(u for u in b[own] if u['id']==d['actor']);target=next(u for u in b[foe] if u['id']==d['target'])
        a=x['support'][str(actor['id'])];t=x['support'][str(target['id'])]
        before=presentation.snapshot(self,state);reply=None;success=True
        if move=='withdraw':result='退出单挑'
        else:
            # A wounded AI may replace its ordinary strike with the same risk
            # move. Reuse the existing choice draw: policy never samples RNG.
            reply=('strike','guard','feint')[state.rng.next()%3]
            if t['health']<=30 and reply=='strike':reply='desperate'
            def hit(first,second,attack,defense):
                # ROM bank23 category6: quality<30 doubles the strike; otherwise
                # the actor loses10..30 HP from low-five-bit rejection sampling.
                # The Web game keeps its established damage/equipment model and
                # health1=rout boundary rather than importing NES byte wrapping.
                quality=state.rng.next()%100 if attack=='desperate' else None
                martial=state.officers[first['id']].profile.martial_strength
                other=state.officers[second['id']].profile.martial_strength
                base=max(2,10+(martial-other)//6+state.rng.next()%7)
                from .facility_equipment import duel_adjustment
                equipped=state.officers[first['id']];protected=state.officers[second['id']]
                attack_bonus=duel_adjustment(equipped.weapon_id,equipped.armor_id,martial)['attack']
                defense_bonus=duel_adjustment(protected.weapon_id,protected.armor_id,other)['defense']
                base=max(2,base+attack_bonus-defense_bonus)
                if attack=='desperate':
                    if quality<30:base*=2
                    else:
                        while True:
                            loss=state.rng.next()&31
                            if loss<21:return 0,loss+10,False
                if attack=='guard':base=max(1,base//3)
                if defense=='guard':base=max(1,base//3) if attack!='feint' else base+4
                if attack=='feint' and defense=='strike':base=max(1,base//2)
                return base,0,True
            damage,self_loss,success=hit(actor,target,move,reply)
            received,enemy_self_loss,enemy_success=hit(target,actor,reply,move)
            health_before = {actor['id']: a['health'], target['id']: t['health']}
            t['health']=max(1,t['health']-damage-enemy_self_loss);a['health']=max(1,a['health']-received-self_loss)
            for first, second, harm, own_harm in ((actor,target,damage,enemy_self_loss),
                                                   (target,actor,received,self_loss)):
                prior = max(1, health_before[second['id']]-own_harm)
                battle_experience.duel_hit(b,state,first['id'],second['id'],prior,max(1,prior-harm))
            knocked_out = {unit['id'] for unit, hp, harm, own_harm in (
                (actor,a,received,self_loss), (target,t,damage,enemy_self_loss))
                if hp['health']==1 and harm>0 and health_before[unit['id']]-own_harm>1}
            battle_experience.attack(b,actor['id'],target['id'],injured=(
                a['health']<health_before[actor['id']] or t['health']<health_before[target['id']]))
            labels={'strike':'突击','guard':'防守','feint':'佯攻','desperate':'舍命一击'}
            if move=='desperate' and not success:d['log'].append(f'本方舍命一击失手，自损体力{self_loss}。')
            if reply=='desperate' and not enemy_success:d['log'].append(f'对方舍命一击失手，自损体力{enemy_self_loss}。')
            d['log'].append(f'本方{labels[move]}，对方{labels[reply]}；体力损伤{received+self_loss}/{damage+enemy_self_loss}。');d['log'][:]=d['log'][-10:]
            d['round']+=1
            self._duel_casualties(b,actor,target,knocked_out)
            result='双方负伤退场' if a['health']==1 and t['health']==1 else '本方单挑胜出' if t['health']==1 else '本方负伤败退' if a['health']==1 else '二十合未分胜负' if d['round']>20 else None
        if result:
            x['duel_history'].append({'actor':actor['id'],'target':target['id'],'result':result});x['duel_history'][:]=x['duel_history'][-20:]
            b['log'].append(result);x['duel']=None
        presentation.record(self,state,before,kind='duel_action',actor=actor['id'],
            target=target['id'],own=own,move=move,reply=reply,success=success)
        if result:self._finish_action(state,actor,own,foe,respond=False)

    def _equipment_duel_action(self,state,move):
        """One authoritative weighted exchange for both human and AI riders."""
        b=state.battle;x=b['extended'];d=x['duel'];own,foe=self._player_sides(state)
        actor=next(u for u in b[own] if u['id']==d['actor'])
        target=next(u for u in b[foe] if u['id']==d['target'])
        support=x['support'];a=support[str(actor['id'])];t=support[str(target['id'])]
        before=presentation.snapshot(self,state);reply=None;success=True;result=None
        def current(unit):
            return replace(state.officers[unit['id']],health=support[str(unit['id'])]['health'])
        if move=='withdraw':
            loss=equipment.retreat_cost(current(actor),state.rng.next()%100)
            previous_health=a['health']
            a['health']=max(1,a['health']-loss)
            d['log'].append(f'退出单挑，装备负重使体力减少{previous_health-a["health"]}。')
            result='退出单挑'
        else:
            knocked_out = set()
            health_before = (a['health'], t['health'])
            reply=('strike','guard','feint')[state.rng.next()%3]
            if t['health']<=30 and reply=='strike':reply='desperate'
            order=[(equipment.duel_initiative(current(actor),state.rng.next()%11),0,actor,target,move,reply),
                   (equipment.duel_initiative(current(target),state.rng.next()%11),1,target,actor,reply,move)]
            order.sort(key=lambda row:(-row[0],row[1]))
            d['log'].append(f'{self.person_name(state,order[0][2]["id"])}先手。')
            for _,side,first,second,attack,defense in order:
                first_hp=support[str(first['id'])];second_hp=support[str(second['id'])]
                if first_hp['health']<=1 or second_hp['health']<=1:continue
                if attack=='desperate' and state.rng.next()%100>=30:
                    while True:
                        loss=state.rng.next()&31
                        if loss<21:break
                    loss+=10;first_hp['health']=max(1,first_hp['health']-loss)
                    d['log'].append(f'{self.person_name(state,first["id"])}舍命一击失手，自损体力{loss}。')
                    if side==0:success=False
                    continue
                attacking,defending=current(first),current(second)
                chance=equipment.duel_hit_chance(attacking,defending)
                if state.rng.next()%100>=chance:
                    d['log'].append(f'{self.person_name(state,first["id"])}未命中（命中率{chance}%）。')
                    if side==0:success=False
                    continue
                first_stats=equipment.combat_stats(attacking);second_stats=equipment.combat_stats(defending)
                damage=max(2,10+(attacking.profile.martial_strength-defending.profile.martial_strength)//6+
                    state.rng.next()%7+first_stats['attack_bonus']-second_stats['defense_bonus'])
                if attack=='desperate':damage*=2
                if attack=='guard':damage=max(1,damage//3)
                if defense=='guard':damage=max(1,damage//3) if attack!='feint' else damage+4
                if attack=='feint' and defense=='strike':damage=max(1,damage//2)
                previous_health=second_hp['health']
                second_hp['health']=max(1,previous_health-damage)
                battle_experience.duel_hit(b,state,first['id'],second['id'],previous_health,second_hp['health'])
                if second_hp['health']==1:
                    knocked_out.add(second['id'])
                d['log'].append(f'{self.person_name(state,first["id"])}命中，造成体力损伤{damage}。')
            d['round']+=1
            battle_experience.attack(b,actor['id'],target['id'],injured=(
                a['health']<health_before[0] or t['health']<health_before[1]))
            self._duel_casualties(b,actor,target,knocked_out)
            result=('双方负伤退场' if a['health']==1 and t['health']==1 else
                '本方单挑胜出' if t['health']==1 else '本方负伤败退' if a['health']==1 else
                '二十合未分胜负' if d['round']>20 else None)
            if result=='本方单挑胜出':equipment.duel_loot(self,state,b,actor['id'],target['id'])
            elif result=='本方负伤败退':equipment.duel_loot(self,state,b,target['id'],actor['id'])
        d['log'][:]=d['log'][-10:]
        if result:
            x['duel_history'].append(dict(actor=actor['id'],target=target['id'],result=result))
            x['duel_history'][:]=x['duel_history'][-20:]
            b['log'].append(result);x['duel']=None
        presentation.record(self,state,before,kind='duel_action',actor=actor['id'],target=target['id'],
            own=own,move=move,reply=reply,success=success)
        if result:self._finish_action(state,actor,own,foe,respond=False)

    def _duel_casualties(self,battle,actor,target,knocked_out):
        support = battle['extended']['support']
        for unit, opponent in ((actor,target), (target,actor)):
            if support[str(unit['id'])]['health']==1:
                battle_experience.duel_defeat(battle,opponent['id'],unit['id'],unit['troops'],
                                              opposing=unit['id'] in knocked_out)
                unit['troops']=0

    def _expanded_retreat(self,state,payload):
        b=state.battle
        if state.phase!='battle' or not b or payload.get('battle_id')!=b['id']:raise GameError('当前不能退却。')
        if battle_reinforcements.supporting_side(b):
            raise GameError('全軍撤退由主戰勢力決定。')
        if b['extended'].get('siege'):raise GameError('請先退出目前的攻城交鋒。')
        battle_supply.ensure(state,b)
        own,_=self._player_sides(state)
        before=presentation.snapshot(self,state)
        b['extended']['duel']=None;b['extended']['withdrawn']=own
        battle_experience.voluntary_withdrawal(b)
        b['outcome']='retreat' if own=='attackers' else 'victory';state.phase='result'
        battle_grid.record_coalition_capture(b)
        presentation.record(self,state,before,kind='retreat',own=own)

    def _experience_result(self, battle, status):
        journal = battle['extended'][battle_experience.V1_FIELD]
        key = (battle['id'], journal)
        cached = self._experience_receipt
        if cached is None or cached[0] != key:
            cached = (key, battle_experience.result(battle, 'pending'))
            self._experience_receipt = cached
        report, awards = cached[1]
        return dict(report, status=status), awards

    def _expanded_settle(self,state,payload,*,runan_refuge=None):
        from . import allied_assault, diplomacy, runan_campaign
        b=state.battle
        if state.phase!='result' or not b or payload.get('battle_id')!=b['id']:raise GameError('没有待接收的战果。')
        source,target=state.cities[b['source']],state.cities[b['target']];x=b['extended']
        coalition=x.get('coalition')
        attackers=set(coalition['provisions'] if coalition else [b['attacker']])
        participants=attackers|{b['defender']}
        participants.update(row['owner'] for row in battle_reinforcements.joined(b).values())
        distribution=None
        captor=b['attacker']
        if coalition and b['outcome']=='victory':
            occupant=allied_assault.capture_actor(state,b)
            if occupant is not None:
                captor=state.officers[occupant].faction_id
        if self.catalog.data.get('equipment_rules',{}).get('combat_enabled',True):
            routed=['defenders'] if b['outcome']=='victory' else ['attackers'] if b['outcome']=='defeat' else [x['withdrawn']] if x['withdrawn'] else ['attackers','defenders']
            for side in routed:
                for unit in b[side]:
                    hp=x['support'][str(unit['id'])]
                    if hp['health']<=1:continue
                    loss=equipment.retreat_cost(replace(state.officers[unit['id']],health=hp['health']),state.rng.next()%100)
                    previous_health=hp['health']
                    hp['health']=max(1,hp['health']-loss)
                    if previous_health>hp['health'] and state.player in participants:
                        self._note(state,f'{self.person_name(state,unit["id"])}退却，装备负重消耗体力{previous_health-hp["health"]}。')
        lost=sum(u['start']-u['troops'] for u in b['attackers']+b['defenders'])-sum(x['surrenders'].values())
        if lost<0:raise GameError('战果兵员账本异常。')
        units = b['attackers']+b['defenders']
        from . import logistics_strategy, occupation_budget, war_recovery
        if lost and logistics_strategy.war_recovery(state):
            homes={ident:c.id for c in state.cities.values() for ident in c.roster.officer_ids}
            for unit in units:
                ident=unit['id']
                count=unit['start']-unit['troops']-x['surrenders'].get(str(ident),0)
                owner=state.officers[ident].faction_id
                if count>0 and owner in self.catalog.factions:
                    war_recovery.record(state,owner,homes.get(ident,b['target']),'battle',count)
        experience_report = None
        if battle_experience.V1_FIELD in x:
            experience_report, awards = self._experience_result(b,'settled')
            increments = {ident: points * battle_experience.RAW_PER_POINT for ident, points in awards.items()}
        elif battle_experience.FIELD in x:
            awards = battle_experience.awards(state,b,lost)
            increments = {ident: points * battle_experience.RAW_PER_POINT for ident, points in awards.items()}
        else:
            awards = {}
            increments = dict.fromkeys((unit['id'] for unit in units), max(1,lost//max(1,len(units))))
        experience_log = []
        log_experience = state.player == observer.SEAT or state.player in participants
        applied = dict.fromkeys(map(str, awards), 0)
        for u in units:
            o=state.officers[u['id']];o.troops=u['troops'];o.health=x['support'][str(u['id'])]['health']
        for ident, increment in increments.items():
            o = state.officers.get(ident)
            if o is None or not o.alive:
                continue
            before = o.experience
            o.experience = min(49999, before + increment)
            o.tier = experience_tier(o.experience)
            if ident in awards:
                change = o.experience//battle_experience.RAW_PER_POINT - before//battle_experience.RAW_PER_POINT
                applied[str(ident)] = change
                if log_experience and change:
                    experience_log.append(f'{self.person_name(state,ident)}＋{change}')
        state.soldiers['lost']+=lost
        diplomacy.battle_relations(self,state,b)
        from . import realm_support
        last = realm_support.last_city(state,target) if b['outcome']=='victory' else None
        for key,amount in x['surrenders'].items():
            ident=deserialize_officer_ref(key,self.catalog.rules)
            owner_city=next(city for city in state.cities.values() if ident in city.roster.officer_ids)
            owner_city.reserves+=amount;owner_city.roster.officer_ids.remove(ident)
            o=state.officers[ident];o.faction_id=None;o.loyalty=0;o.troops=0
            diplomacy.displace(state, key, owner_city.id, owner_city.owner)
        withdrawing = None
        if b['outcome']=='victory':
            selected=[u['id'] for u in b['attackers'] if str(u['id']) not in x['surrenders']]
            defeated={u['id'] for u in b['defenders']} if x['withdrawn']!='defenders' else set()
            if captor == 'wei':
                runan_refuge = runan_refuge or runan_campaign.refuge_plan(self, state, b)
                if runan_refuge is not None:
                    withdrawing = runan_campaign.settle_refuge(self, state, runan_refuge)
                    # The historical evacuation may restore a seat to Shu or
                    # remove evacuees from another defender's roster.
                    if last is not None:
                        last = realm_support.last_city(state, target)
                elif runan_campaign.refuge_leader(self, state, b) is not None:
                    state.extension[historical_campaigns.RECEIPTS][runan_campaign.PENDING] = state.turn
            retreats = realm_support.retreat(self,state,target,source) if last is None else ()
            for ident, home in retreats:
                o = state.officers[ident]
                if home is not None:
                    home.roster.officer_ids.append(ident)
                else:
                    held=(ident in defeated and diplomacy.capture(state,o,city=target.id,
                          captor=captor,origin=b['defender']))
                    target.reserves+=o.troops;o.troops=0;o.faction_id=None;o.loyalty=0
                    if not held:
                        diplomacy.displace(state, str(ident), target.id, b['defender'])
            recalled = x.get('runan_columns', {})
            occupiers=[ident for ident in selected if state.officers[ident].faction_id==captor
                       and not (str(ident) in recalled and runan_campaign.displaced(state, captor, recalled[str(ident)]))]
            target.roster.officer_ids[:]=occupiers
            for city in state.cities.values():
                if city.id!=target.id:
                    city.roster.officer_ids[:]=[ident for ident in city.roster.officer_ids if ident not in occupiers]
            target.owner=captor;target.action_used=True
            occupation_budget.captured(state,target)
            if coalition:
                distribution=allied_assault.settle_capture(self,state,b,target,captor,selected)
                claimants=[occupant] if occupant is not None else occupiers[:1]
            else:
                claimants=occupiers[:1] or selected[:1]
            if last is not None:
                realm_support.settle_last_city(self,state,target,b['defender'],last)
            self._note(state,f'{self.faction_name(state,captor)}攻占{self.catalog.map_cities[target.id]["name"]}。')
            self._emit_event(state,'city_captured',person_ids=[state.officers[i].person_id for i in claimants],
                city_ids=[target.id],factions=[captor,b['defender']],
                details=dict(previous_owner=b['defender']),audience='world')
        coalition_returns={distribution['ally']: distribution['returns']} if distribution else None
        runan_campaign.settle_repulse(self, state, b)
        runan_campaign.settle_cai_defeat(self, state, b)
        battle_supply.settle(self,state,b,coalition_returns=coalition_returns,
                             refuge_members=withdrawing)
        battle_reinforcements.withdraw(state,b,game=self)
        state.settled_battles.append(b['id'])
        incoming=state.player not in attackers
        self._note(state,f'战果已结算，合计损兵{lost}，劝降兵员{sum(x["surrenders"].values())}入城。')
        if experience_log:
            self._note(state,('戰後經驗（經）　'+'、'.join(experience_log))[:460])
        from . import seismic_belts
        if seismic_belts.refugees(state):
            from . import refugees
            refugees.after_battle(state, b)
        observing = state.player == observer.SEAT
        if observing or state.player in participants:
            details=dict(battle_id=b['id'],outcome=b['outcome'],lost=lost,surrendered=sum(x['surrenders'].values()))
            if distribution is not None:
                details['coalition']=distribution
            if experience_report is not None:
                details['experience']=battle_experience.archive_report(experience_report, applied)
            self._emit_event(state,'battle_result',city_ids=[b['source'],b['target']],
                person_ids=[state.officers[u['id']].person_id for u in (b['attackers'][:1]+b['defenders'][:1])],
                factions=[b['attacker'],b['defender']],
                details=details,
                audience='world' if observing else 'player')
        self._experience_receipt = None
        state.battle=None;state.phase='ai' if incoming else 'city'
        travel=state.extension['travel']
        if travel['battle_arrival']:
            travel['battle_arrival']=False;state.phase='arrivals'
        self._prune_marches(state)
        self._reconcile_factions(state)

    def _unified(self, state):
        return all(city.owner == state.player or (city.owner == 'neutral'
                   and self.catalog.map_cities[city.id].get('settlement_site'))
                   for city in state.cities.values())

    def _reconcile_factions(self,state,*,declined_recruit=None):
        from . import dated_events, diplomacy, succession
        x=state.extension
        # A succession can recruit a free nominee and an elimination can
        # neutralize cities. Neither moves a member to another pending faction.
        # Rebuild on EVERY call, including a second action in this same turn.
        rosters, holdings = {}, {}
        for ident, officer in state.officers.items():
            if officer.alive:
                rosters.setdefault(officer.faction_id, []).append(ident)
        for city in state.cities.values():
            holdings.setdefault(city.owner, []).append(city)
        for faction in sorted(self.catalog.factions):
            if dated_events.dormant(self.catalog,state,faction):
                continue
            alive = rosters.get(faction, [])
            cities = holdings.get(faction, [])
            previous=x['leaders'].get(faction)
            heir=None
            if cities and previous not in alive:
                pending=x['pending_succession'].get(faction, {})
                recruit=pending.get('recruit')
                declined=list(recruit['declined']) if recruit else []
                if faction==state.player and declined_recruit is not None:
                    declined.append(declined_recruit)
                heir=succession.preferred_successor(self,state,faction,previous,alive,excluded=declined)
                if heir is not None:
                    city=succession.nominee_city(self,state,faction,heir)
                    if (city is not None and faction==state.player
                            and previous in state.officers and not state.officers[previous].alive):
                        # Preserve the deceased ruler's identity until the player agrees
                        # to recruit the heir. No serving roster changes while awaiting consent.
                        offer=dict(officer=heir,city=city.id,declined=declined)
                        if offer!=recruit:
                            x['pending_succession'][faction]=dict(previous=previous,candidates=[heir],
                                provisional=None,previous_loyalty=0,recruit=offer)
                            self._note(state,f'请确认是否征召{self.person_name(state, heir)}继任君主。')
                        continue
                    if not succession.admit_nominee(self,state,faction,heir):
                        heir=None
            if not cities or (not alive and heir is None):
                ended_name=self.faction_name(state,faction)
                for c in cities:c.owner='neutral'
                x['leaders'][faction]=None
                x['pending_succession'].pop(faction,None)
                if faction not in x['ended_factions']:
                    x['ended_factions'].append(faction);self._note(state,f'{ended_name}退出战役。')
            elif previous not in alive:
                if heir is not None:
                    candidates=[heir]
                else:
                    relatives=succession.family_priorities(state,previous,alive)
                    candidates=sorted(relatives or alive,key=lambda i:(relatives.get(i,0),-state.officers[i].profile.virtue,
                        -state.officers[i].profile.intellect,-state.officers[i].experience,ref_sort_key(i)))
                leader=candidates[0];x['leaders'][faction]=leader
                old_loyalty=state.officers[leader].loyalty
                state.officers[leader].loyalty=100
                if faction==state.player:
                    x['pending_succession'][faction]=dict(previous=previous,candidates=candidates,
                        provisional=leader,previous_loyalty=old_loyalty)
                    self._note(state,'请为本方选择继承君主。')
                else:
                    officer_relations.apply_faction(self,state,faction)
                    self._note(state,f'{self.person_name(state, leader)}接任势力主将。')
        for faction,pending in x['pending_succession'].items():
            if 'recruit' not in pending:
                pending['candidates']=[i for i in pending['candidates'] if i in state.officers and state.officers[i].alive and state.officers[i].faction_id==faction]
        diplomacy.synchronize(self,state)
        if state.player == observer.SEAT:
            result = observer.outcome(state)
            if result is not None and x['outcome'] is None:
                state.phase = 'finished'
                x['outcome'] = result
                winner = observer.winner(state)
                self._note(state, f'{self.faction_name(state, winner)}统一{len(state.cities)}城。'
                           if winner else '各势力均已退出战役。')
        elif state.player in x['ended_factions']:
            state.phase='finished';x['outcome']='defeat'
        elif self._unified(state):
            count = sum(city.owner == state.player for city in state.cities.values())
            state.phase='finished';x['outcome']='victory';self._note(state,f'{count}城归一，战役胜利。')
        if 'civil_staff' in x:
            from .civil_staff import synchronize
            synchronize(self, state, checks=False)
        if 'logistics' in x:
            from . import logistics,domestic
            logistics.synchronize(self,state)
            domestic.synchronize(self,state)
        if 'treasury' in x:
            from . import treasures
            treasures.synchronize(self,state)
        if 'facilities' in x:
            from . import facilities
            facilities.synchronize(self,state)
        if 'city_development' in x:
            from . import city_development
            city_development.synchronize(self,state)
        if 'equipment' in x:
            from . import equipment
            equipment.synchronize(self,state)

    def _choose_successor(self,state,payload):
        pending=state.extension['pending_succession'].get(state.player)
        if state.phase!='city' or not pending:
            raise GameError('当前没有待选择的继承君主。')
        recruit=pending.get('recruit')
        decline='decline_recruit' in payload
        if (set(payload) not in ({'officer'}, {'officer','decline_recruit'})
                or (decline and (recruit is None or payload['decline_recruit'] is not True))):
            raise GameError('继承指令参数无效。')
        ident=parse_officer_ref(payload['officer'],self.catalog.rules)
        if recruit is not None:
            from . import succession
            city=succession.nominee_city(self,state,state.player,ident)
            if ident!=recruit['officer'] or city is None or city.id!=recruit['city']:
                raise GameError('该继承人已无法在己方城池征召。')
            if decline:
                self._note(state,f'未征召{self.person_name(state, ident)}继任君主。')
                self._reconcile_factions(state,declined_recruit=ident)
                return
            if not succession.admit_nominee(self,state,state.player,ident):
                raise GameError('该继承人已无法在己方城池征召。')
        elif (ident not in pending['candidates'] or not state.officers[ident].alive
                or state.officers[ident].faction_id!=state.player):
            raise GameError('请选择本方存活的继承人。')
        provisional=pending['provisional']
        if provisional!=ident and provisional in state.officers and state.officers[provisional].faction_id==state.player:
            state.officers[provisional].loyalty=min(99,pending['previous_loyalty'])
        state.extension['leaders'][state.player]=ident
        state.officers[ident].loyalty=100
        state.extension['pending_succession'].pop(state.player)
        officer_relations.apply_faction(self,state,state.player)
        previous=pending['previous']
        self._emit_event(state,'succession',person_ids=[state.officers[ident].person_id],factions=[state.player],
            details=dict(previous=state.officers[previous].person_id if previous in state.officers else None),audience='world')
        self._note(state,f'{self.person_name(state, ident)}接任势力主将。')

    def _report_ai(self,state,city,action,target=None):
        state.extension['ai_reports'].append({'turn':state.turn,'city':city.id,'faction':city.owner,'action':action,'target':target})
        state.extension['ai_reports'][:]=state.extension['ai_reports'][-200:]

    @contextmanager
    def _strategy_routes(self):
        # Every faction scans the same road network many times in one AI phase.
        # Keep it local to this transaction, including on rejected commands.
        self._ai_routes = (self.catalog.data, {})
        self._supply_search = dict(catalog=self.catalog.data, legs={}, trees={},
                                   road_book=self.__dict__.setdefault('_road_book', {}))
        try:
            yield
        finally:
            del self._supply_search, self._ai_routes

    def _expanded_ai(self,state,payload):
        from .strategic_ai import run
        with self._strategy_routes():
            return run(self,state,payload)

    def _expanded_catalog_view(self,state):
        from . import marriage_register, runan_campaign, troop_types, view_transport
        library=[]
        # Only the locked wire serializer may borrow catalog-owned nested data.
        templates = self.catalog.__dict__.setdefault('_wire_person_templates', {}) if view_transport.encoding() else {}
        prisoners = state.extension.get('diplomacy', {}).get('prisoners', {}) if state else {}
        runan_refuge = state and runan_campaign.REFUGE in state.extension.get(historical_campaigns.RECEIPTS, {})
        date = state.year if state else self.catalog.data['start_year']
        for ident, row in self.catalog.by_id.items():
            person = self.catalog.definitions[row['person_id']]
            profile = self.catalog.profiles[ident]
            if ident not in templates:
                templates[ident] = dict(id=ident, person_id=person.person_id, name=person.name,
                    birth=person.birth_year, service=person.service_year, death=person.death_year,
                    missing=list(profile.missing), leadership=battle_command.profile_rating(profile), martial=profile.martial_strength,
                    virtue=profile.virtue, charisma=profile.charisma,
                    base_intellect=profile.intellect, health_max=profile.health_max,
                    politics_source=row.get('politics_source',
                        'san14' if profile.source_stats.get('politics') is not None else 'estimated'),
                    affinity=troop_types.effective_affinity(person.person_id, profile.terrain_affinity),
                    affinity_source=troop_types.metadata(person.person_id, profile.terrain_affinity),
                    equipment=equipment.initial_view(self, person.person_id),
                    aliases=sorted(set(row.get('aliases', []) + self.catalog.data.get(
                        'additional_person_aliases', {}).get(person.person_id, []))),
                    configuration=row.get('configuration', {}), ability_source=row.get('ability_source', {}),
                    chronology_basis=row.get('chronology_basis'), chronology_design=row.get('chronology_design'),
                    virtue_design=row.get('virtue_design'), initialization=row.get('initialization'),
                    era_assignment=self.catalog.data.get('era_assignments', {}).get(person.person_id))
                if profile.reviewed:
                    if person.person_id in ability_review.GROUP_B:
                        templates[ident]['review_version'] = '5.50'
                    templates[ident]['review_547'] = {
                        key: [profile.source_stats[key], score] for key, score in profile.reviewed.items()}
                    if 'politics' in profile.reviewed:
                        templates[ident]['politics_source'] = 'review_547'
                if 'regnal_title' in row:
                    templates[ident]['regnal_title'] = row['regnal_title']
            officer = state.officers.get(ident) if state else None
            intellect = officer.profile.intellect if officer else profile.intellect
            person = history_arc.definition(state,person)
            entry = dict(templates[ident], death=person.death_year,
                politics=officer.profile.politics if officer else profile.politics,
                year_state=(self._runtime_year_state(state, person) if officer and officer.alive
                            else year_state(person, date)).value,
                faction=officer.faction_id if officer else None, alive=officer.alive if officer else None,
                location=(state.extension['free_locations'].get(str(ident)) if state else
                          self.catalog.data['appearance_locations'].get(person.person_id)),
                intellect=intellect, study_gain=state.extension['facilities']['study'].get(str(ident), 0) if officer else 0)
            if state and person.person_id in scholarship.PATHS:
                track = scholarship.path(self.catalog, state, ident)
                if track:
                    stage = scholarship.rating(track, date)
                    entry['career'] = dict(base=stage, final=track[-1][1],
                        next_year=next((yr for yr, _ in track if yr > date), None))
                    if officer is None:
                        entry['intellect'] = stage
            if ident in self.catalog.women:
                entry.update(debut=person.birth_year + women_debut.DEBUT, service=person.birth_year + women_debut.SERVICE)
                waiting = state and state.extension.get(women_debut.FIELD, {}).get(str(ident))
                if waiting and date < entry['debut']:
                    entry.update(year_state='not_appeared', alive=None, location=None)
                elif waiting:
                    entry.update(year_state='uncommissioned', location=waiting['city'])
            if runan_refuge and person.person_id == runan_campaign.GONG_DU:
                entry['retirement_reason'] = 'whereabouts_unknown'
            if str(ident) in prisoners:
                entry['prisoner'] = dict(prisoners[str(ident)])
            library.append(entry)
        widows = marriage_register.opening_widows(self.catalog, state)
        return {'coverage':self.catalog.data['coverage'],'library':library,
                **({'opening_widows': widows} if widows else {}),
                'tactics':[{'id':i,'name':t[0],'cost':t[1],'effect':t[2],'description':t[3]} for i,t in enumerate(TACTICS)],
                'persuadable':{c.id:self._persuadable(state,c) for c in state.cities.values() if c.owner==state.player} if state else {},
                'recruitable':{c.id:self._free_candidates(state,c) for c in state.cities.values() if c.owner==state.player} if state else {}}

    def _validate_expansion(self,state):
        from . import economy_rules, grain_market, logistics_rules, logistics_strategy, market_pricing, occupation_budget, payroll, route_safety, staging_supply, transport_emergency, war_recovery, winter_climate, winter_weather
        x=state.extension
        fields={'free_locations','officer_actions','leaders','ended_factions','ai_queue','ai_cursor','ai_attacks','ai_reports','outcome','travel','difficulty','ai_strategy','events','civil_staff','pending_succession','domestic','logistics','treasury','facilities','equipment','command_books'}
        from . import road_disasters, public_granary
        if 'han_autonomy' in x:
            from . import han_autonomy
            fields.add(han_autonomy.FIELD)
            han_autonomy.validate(self,state)
        if women_debut.FIELD in x:
            fields.add(women_debut.FIELD)
            women_debut.validate(self, state)
        if 'households' in x:
            from . import households
            fields.add(households.FIELD)
            households.validate(self,state)
        if 'observer_control' in x:
            fields.add('observer_control')
            observer.validate_control(self.catalog,state)
        from . import agriculture
        if 'city_revenue' in x:
            from . import city_revenue
            fields.add(city_revenue.FIELD)
            city_revenue.validate(state)
        if 'taxation' in x:
            from . import taxation
            fields.add(taxation.FIELD)
            taxation.validate(self,state)
        if 'fiscal_balance' in x:
            from . import fiscal
            fields.add(fiscal.FIELD)
            if not fiscal.compatible(state, x[fiscal.FIELD]):
                raise ValueError('Invalid fiscal balance rules')
        if 'operational_rules' in x:
            from . import operations
            fields.add(operations.FIELD)
            operations.validate(self, state)
        if 'civic_affairs' in x:
            from . import civic_affairs
            fields.add(civic_affairs.FIELD)
            civic_affairs.validate(self, state)
        if 'grain_delivery' in x:
            from . import grain_delivery
            fields.add(grain_delivery.FIELD)
            if not grain_delivery.compatible(state, x[grain_delivery.FIELD]):
                raise ValueError('Invalid grain delivery rules')
        if 'food' in x:
            from . import food
            fields.add(food.FIELD)
            food.validate(self,state)
        if 'farmland' in x and (agriculture.FIELD not in x or 'city_development' not in x):
            raise ValueError('Missing district economy')
        for flag in ('terrain_march','farmland'):
            if flag in x:
                if x[flag] is not True:
                    raise ValueError('Invalid campaign rules')
                fields.add(flag)
        if agriculture.FIELD in x:
            fields.add(agriculture.FIELD)
            agriculture.validate(self, state)
        if public_granary.POOL in x:fields.add(public_granary.POOL)
        if road_disasters.POOL in x:fields.add(road_disasters.POOL)
        if 'city_development' in x:fields.add('city_development')
        if payroll.FIELD in x:fields.add(payroll.FIELD)
        if economy_rules.FIELD in x:fields.add(economy_rules.FIELD)
        if logistics_rules.FIELD in x:fields.add(logistics_rules.FIELD)
        for key in (winter_weather.FIELD, winter_weather.POOL, winter_climate.FORECAST_FIELD,
                    transport_emergency.FIELD, transport_emergency.EXPERIMENT, route_safety.FIELD, route_safety.MODE, route_safety.POOL):
            if key in x:fields.add(key)
        for key in (logistics_strategy.FIELD, logistics_strategy.PRESSURE, logistics_strategy.POLICY, war_recovery.FIELD):
            if key in x:fields.add(key)
        logistics_strategy.validate(self, state)
        if staging_supply.FIELD in x:fields.add(staging_supply.FIELD)
        staging_supply.validate(state)
        if occupation_budget.FIELD in x:fields.add(occupation_budget.FIELD)
        occupation_budget.validate(self,state)
        if grain_market.FIELD in x:fields.add(grain_market.FIELD)
        fields.update({market_pricing.FIELD, market_pricing.STAGE, market_pricing.AUTOMATION, market_pricing.POOL} & x.keys())
        from . import army_ration_budget, node_refill, node_wait, personnel_reservation, grain_timing, monsoon_cargo, monsoon_followup, strategic_granary
        from . import transport_capacity, transport_coordination, transport_infrastructure, transshipment
        fields.update({'battle_rules_version', field_ambush.FIELD, army_ration_budget.FIELD, node_refill.FIELD, node_wait.FIELD, personnel_reservation.FIELD, grain_timing.FIELD, grain_timing.POOL, monsoon_cargo.FIELD, monsoon_followup.FIELD,
                       strategic_granary.FIELD, strategic_granary.POOL} & x.keys())
        fields.update({transport_capacity.FIELD, transport_capacity.POOL} & x.keys())
        fields.update({transshipment.FIELD, transshipment.POOL} & x.keys())
        fields.update({transport_infrastructure.FIELD, transport_infrastructure.POOL} & x.keys())
        fields.update({transport_coordination.FIELD, transport_coordination.POOL} & x.keys())
        if battle_reinforcements.RETURNS in x:fields.add(battle_reinforcements.RETURNS)
        from . import dated_events, succession
        if dated_events.enabled(self.catalog):fields.add('dated_events')
        if historical_campaigns.RECEIPTS in x:
            fields.add(historical_campaigns.RECEIPTS)
            if history_arc.REPRIEVES in x:
                fields.add(history_arc.REPRIEVES)
        from . import runan_campaign
        if runan_campaign.SOUTHWARD in x:
            fields.add(runan_campaign.SOUTHWARD)
            if x[runan_campaign.SOUTHWARD] is not True or runan_campaign.REFUGE not in x.get(historical_campaigns.RECEIPTS, {}):
                raise ValueError('Runan relocation order')
        if runan_campaign.AUDIENCE in x:
            fields.add(runan_campaign.AUDIENCE)
            runan_campaign.validate_audience(self, state)
        if three_visits.COMMAND in x:fields.add(three_visits.COMMAND)
        if southern_mission.COMMAND in x:fields.add(southern_mission.COMMAND)
        if 'diplomacy' in x:fields.add('diplomacy')
        if 'campaign_id' in x:fields.add('campaign_id')
        if grain_units.FIELD in x:
            if type(x[grain_units.FIELD]) is not int or x[grain_units.FIELD] != grain_units.CURRENT:
                raise ValueError('Invalid grain denomination')
            fields.add(grain_units.FIELD)
        if grain_units.RATION_FIELD in x:
            if (type(x[grain_units.RATION_FIELD]) is not int
                    or x[grain_units.RATION_FIELD] != grain_units.RATION_VERSION
                    or grain_units.FIELD not in x):
                raise ValueError('Invalid grain ration rules')
            fields.add(grain_units.RATION_FIELD)
        if 'lifespan' in x:
            if x['lifespan'] != 'none':raise ValueError('Invalid lifespan mode')
            fields.add('lifespan')
        from . import strategy
        if strategy.KEY in x:
            fields.add(strategy.KEY)
            strategy.validate(self, state)
        if not isinstance(x,dict) or set(x)!=fields:raise ValueError('expanded state fields')
        dated_events.validate_state(self,state)
        historical_campaigns.validate_state(self.catalog,state)
        three_visits.validate_state(self.catalog,state)
        southern_mission.validate_state(self.catalog,state)
        self._validate_travel(state)
        if not isinstance(x['free_locations'],dict) or not isinstance(x['officer_actions'],dict):raise ValueError('personnel state')
        for key,city in x['free_locations'].items():
            ident=deserialize_officer_ref(key,self.catalog.rules)
            if str(ident)!=key or ident not in state.officers or city not in state.cities or state.officers[ident].faction_id is not None:raise ValueError('free officer location')
        prisoners=x.get('diplomacy',{}).get('prisoners',{})
        waiting=x.get(women_debut.FIELD,{})
        for ident,o in state.officers.items():
            if o.faction_id is None and str(ident) in waiting:
                continue
            if (o.alive and o.faction_id is None and str(ident) not in x['free_locations']
                    and str(ident) not in prisoners):raise ValueError('unlocated free officer')
            if o.alive and self._runtime_year_state(state, self.person_definition(state, ident)) not in {YearState.AVAILABLE,YearState.DEATH_YEAR_REVIEW}:raise ValueError('unborn or retired free officer')
        for key,turn in x['officer_actions'].items():
            if deserialize_officer_ref(key,self.catalog.rules) not in state.officers:raise ValueError('officer action identity')
            integer(turn,1,state.turn,'officer action turn')
        if not isinstance(x['leaders'],dict) or set(x['leaders'])!=set(self.catalog.factions):raise ValueError('leader identities')
        if not isinstance(x['ended_factions'],list) or len(set(x['ended_factions']))!=len(x['ended_factions']) or not set(x['ended_factions'])<=set(self.catalog.factions):raise ValueError('ended factions')
        pending_succession=x['pending_succession']
        if not isinstance(pending_succession,dict) or not set(pending_succession)<={state.player}:raise ValueError('pending succession faction')
        for faction,ident in x['leaders'].items():
            pending=pending_succession.get(faction)
            if dated_events.dormant(self.catalog,state,faction):
                if (ident is not None or faction in x['ended_factions']
                        or any(c.owner==faction for c in state.cities.values())
                        or any(o.faction_id==faction for o in state.officers.values())):
                    raise ValueError('Dormant faction already holds people or cities')
            elif faction in x['ended_factions']:
                if ident is not None or any(c.owner==faction for c in state.cities.values()):raise ValueError('ended faction retains holdings')
            elif not (isinstance(pending,dict) and 'recruit' in pending):
                self.catalog.rules.officer_id(ident)
                if ident not in state.officers or not state.officers[ident].alive or state.officers[ident].faction_id!=faction or state.officers[ident].loyalty!=100:raise ValueError('living leader required')
        succession_fields={'previous','candidates','provisional','previous_loyalty'}
        for faction,pending in pending_succession.items():
            if (not isinstance(pending,dict) or set(pending) not in (succession_fields,succession_fields|{'recruit'})
                    or not isinstance(pending['candidates'],list) or not pending['candidates']
                    or len(pending['candidates'])!=len(set(pending['candidates']))):raise ValueError('pending succession choices')
            integer(pending['previous_loyalty'],0,100,'provisional previous loyalty')
            if pending['previous'] is not None:
                parse_officer_ref(pending['previous'],self.catalog.rules)
                if pending['previous'] not in state.officers:raise ValueError('unknown previous ruler')
            for ident in pending['candidates']:
                parse_officer_ref(ident,self.catalog.rules)
            if 'recruit' in pending:
                succession.validate_recruit_offer(self,state,faction,pending)
            elif (pending['provisional']!=x['leaders'][faction]
                    or any(i not in state.officers or not state.officers[i].alive or state.officers[i].faction_id!=faction for i in pending['candidates'])):raise ValueError('pending succession choices')
        if x['outcome'] not in {None,'victory','defeat'} or (state.phase=='finished')!=(x['outcome'] is not None):raise ValueError('campaign ending')
        if state.player == observer.SEAT:
            if x['outcome'] != observer.outcome(state):raise ValueError('false observer result')
        else:
            if x['outcome']=='victory' and not self._unified(state):raise ValueError('false mainland victory')
            if x['outcome']=='defeat' and state.player not in x['ended_factions']:raise ValueError('false mainland defeat')
        queue=x['ai_queue']
        if not isinstance(queue,list) or len(queue)!=len(set(queue)) or not set(queue)<=set(state.cities):raise ValueError('AI queue')
        from .difficulty import attack_budget, faction_attack_budget
        from .strategic_ai import validate_strategies
        validate_strategies(self,state)
        integer(x['ai_cursor'],0,len(queue),'AI cursor')
        limit = attack_budget(self.catalog,state)
        attacks = x['ai_attacks']
        if isinstance(attacks,dict):
            books = x['command_books']['factions']
            if not attacks.keys() <= books.keys() - {state.player, 'neutral'}:
                raise ValueError('AI attack factions')
            for owner, count in attacks.items():
                integer(count, 1, faction_attack_budget(limit, books[owner]['city_count']), 'AI faction attacks')
        else:
            integer(attacks, 0, limit, 'AI attacks')
        if queue and state.phase=='city':raise ValueError('AI continuation in city phase')
        if not isinstance(x['ai_reports'],list) or len(x['ai_reports'])>200:raise ValueError('AI report bounds')
        for r in x['ai_reports']:
            if set(r)!={'turn','city','faction','action','target'} or r['city'] not in state.cities or r['faction'] not in self.catalog.factions or r['action'] not in {'attack','recruit_officer','persuade_officer','recruit_soldiers','transfer','hire_staff','staff_recruit'}:raise ValueError('AI report fields')
            integer(r['turn'],1,state.turn,'AI report turn')
            if r['target'] is not None and not isinstance(r['target'],str):raise ValueError('AI report target')
        b=state.battle
        if not b:return
        e=b['extended']
        expected={'support','duel','duel_history','ambush','surrenders','withdrawn','tactical'}
        if not expected<=set(e) or set(e)-expected-{field_ambush.SLOTS,'siege','defections','occupation','supply','deployment','conditions','placement','auto_deployment','coalition','capture_actor','runan_columns',battle_experience.FIELD,battle_experience.V1_FIELD,battle_reinforcements.FIELD}:raise ValueError('battle extended fields')
        if 'runan_columns' in e:
            from . import runan_campaign
            columns = e['runan_columns']
            original_owners = {}
            for side in ('attackers','defenders'):
                for unit in b[side]:
                    key = str(unit['id'])
                    origin = e.get('defections', {}).get(key, {})
                    if origin.get('original_side', side) == 'attackers':
                        original_owners[key] = (state.cities[origin['original_city']].owner if origin
                                                else state.officers[unit['id']].faction_id)
            if (not isinstance(columns, dict) or not columns or not columns.keys() <= original_owners.keys()
                    or any(not runan_campaign.displaced(state, original_owners[key], origin)
                           or b['target'] not in self._neighbors(origin, state) for key, origin in columns.items())):
                raise ValueError('Displaced Runan attack column')
        battle_reinforcements.validate(self,state,b)
        battle_grid.validate(self,state,b)
        field_ambush.validate(state,b)
        battle_conditions.validate(b)
        battle_supply.validate(state,b)
        siege.validate(self,state,b)
        battle_allegiance.validate(self,state,b)
        if 'coalition' in e:
            self._validate_battle_coalition(state,b)
        units={u['id']:u for u in b['attackers']+b['defenders']}
        if set(e['support'])!={str(i) for i in units}:raise ValueError('battle support identities')
        for key,s in e['support'].items():
            if 'garrison_spirit' in s:integer(s['garrison_spirit'],0,100,'garrison spirit')
            if set(s)-{'garrison_spirit'}!={'health','energy','stunned','guard','morale'}:raise ValueError('battle support fields')
            integer(s['morale'],0,100,'battle morale')
            integer(s['health'],1,state.officers[deserialize_officer_ref(key,self.catalog.rules)].health,'battle HP')
            integer(s['energy'],0,18,'battle energy');integer(s['stunned'],0,1,'battle confusion');integer(s['guard'],0,2,'battle shield')
        if e['withdrawn'] not in {None,'attackers','defenders'}:raise ValueError('battle withdrawal')
        if e['withdrawn']=='defenders' and b['outcome']!='victory':raise ValueError('defender withdrawal outcome')
        if e['withdrawn']=='attackers' and b['outcome']!='retreat':raise ValueError('attacker withdrawal outcome')
        if e['ambush'] is not None:
            if set(e['ambush'])!={'actor'} or not (type(e['ambush']['actor']) is int or is_generated_ref(e['ambush']['actor'])) or e['ambush']['actor'] not in units:raise ValueError('ambush identity')
        if not isinstance(e['surrenders'],dict):raise ValueError('surrender records')
        for key,troops in e['surrenders'].items():
            if deserialize_officer_ref(key,self.catalog.rules) not in units or units[deserialize_officer_ref(key,self.catalog.rules)]['troops']!=0:raise ValueError('surrender identity')
            integer(troops,1,units[deserialize_officer_ref(key,self.catalog.rules)]['start'],'surrendered troops')
        battle_experience.validate(b)
        if not isinstance(e['duel_history'],list) or len(e['duel_history'])>20:raise ValueError('duel history')
        for item in e['duel_history']:
            if set(item)!={'actor','target','result'} or item['actor'] not in units or item['target'] not in units or item['result'] not in {'退出单挑','本方单挑胜出','本方负伤败退','二十合未分胜负','双方负伤退场'}:raise ValueError('duel result')
        d=e['duel']
        if d is not None:
            own,foe=self._player_sides(state)
            if set(d)!={'actor','target','round','log'} or state.phase!='battle' or d['actor'] not in {u['id'] for u in b[own]} or d['target'] not in {u['id'] for u in b[foe]}:raise ValueError('duel participants')
            if units[d['actor']]['troops']<=0 or units[d['target']]['troops']<=0:raise ValueError('duel with routed participant')
            integer(d['round'],1,20,'duel round')
            if not isinstance(d['log'],list) or len(d['log'])>10 or any(not isinstance(v,str) or len(v)>500 for v in d['log']):raise ValueError('duel log')

    def _validate_battle_coalition(self,state,battle):
        from .march_supply import denominator, LIMIT
        from .battle_supply import credit_scale

        ext=battle['extended']
        coalition=ext['coalition']
        if (not isinstance(coalition,dict) or set(coalition)!={'sources','provisions'}
                or not isinstance(coalition['sources'],dict) or not isinstance(coalition['provisions'],dict)):
            raise ValueError('Invalid coalition battle metadata')
        sources=coalition['sources']
        original=[]
        for side in ('attackers','defenders'):
            for unit in battle[side]:
                key=str(unit['id'])
                if key in battle_reinforcements.joined(battle):
                    continue
                defection=ext.get('defections',{}).get(key)
                if (defection['original_side'] if defection else side)=='attackers':
                    original.append(key)
                    if defection and defection['original_city']!=sources.get(key):
                        raise ValueError('Changed coalition source after battlefield defection')
        if (set(sources)!=set(original) or len(sources)>self.catalog.rules.battle_officers_per_side
                or battle['source'] not in sources.values()):
            raise ValueError('Invalid coalition attack roster')
        owners=set()
        for city_id in set(sources.values()):
            city=state.cities.get(city_id)
            if not city or (battle['target'] not in self._neighbors(city_id,state)
                            and not all(i in ext.get('runan_columns', {}) for i, source in sources.items() if source == city_id)):
                raise ValueError('Invalid coalition starting city')
            owners.add(city.owner)
        if (len(owners)!=2 or battle['attacker'] not in owners or battle['defender'] in owners
                or 'neutral' in owners or battle['defender']=='neutral'
                or not historical_campaigns.allied(state,*sorted(owners))
                or any(historical_campaigns.allied(state,owner,battle['defender']) for owner in owners)):
            raise ValueError('Invalid coalition factions')
        provisions=coalition['provisions']
        if set(provisions)!=owners or 'supply' not in ext:
            raise ValueError('Invalid coalition provision owners')
        for amount in provisions.values():
            integer(amount,0,(LIMIT+1)*denominator()*credit_scale(ext['supply'])*len(sources)-1,'coalition provisions')
        supply=ext['supply']['sides']['attackers']
        if sum(provisions.values())!=supply['loaded']*denominator()*credit_scale(ext['supply'])+supply['initial_credit']:
            raise ValueError('Invalid coalition provision balance')
