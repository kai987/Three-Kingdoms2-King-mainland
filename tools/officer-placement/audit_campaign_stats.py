#!/usr/bin/env python3
"""Deterministically audit all current scenario openings, previews and saves.

Expected values are derived independently from the retained factual references
and reviewed exact-person relationship rules, not the runtime loyalty helpers.
Only the report is written;
no server, player session, campaign source or save file is modified.
"""
from __future__ import annotations

import argparse
import csv
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'source'))
from remake.session import CampaignSession

REPORT = ROOT / 'docs/officer-stat-scenarios-v1.json'
SEED = 2026
CANONICAL_FIELDS = ('person_id', 'runtime_id', 'name', 'birth_year', 'service_year',
                    'death_year', 'chronology_basis')
# The campaign applies these historical dates after reading the compiled source.
RUNTIME_SERVICE_YEARS = {'san14-candidate-0570': (223, 221),
                         'san14-candidate-0578': (253, 252)}
# Dated additions never enter the unchanged 1,083-person compiled library.
# Check the three reserved IDs independently of the engine's court table.
LING = 'historical-han-ling'
COURT = {
    LING: (1196, '刘宏', 156, 168, 189, 48),
    'historical-han-shao': (1197, '刘辩', 173, 189, 190, 52),
    'historical-han-xian': (1198, '刘协', 181, 189, 234, 72),
}


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(',', ':'), allow_nan=False).encode()


def check(condition, message):
    if not condition:
        raise ValueError(message)


def expected_free_people(catalog):
    """Derive dated eligible free IDs directly from opening/window data."""
    data = catalog.data
    year, month = data['start_year'], data['start_month']
    serving = {row['person_id'] for row in data['initial_officers']}
    free = {row['person_id']: row['city'] for row in data.get('initial_free_officers', [])}
    active = set(data['active_cities'])
    for row in data['people']:
        pid = row['person_id']
        if pid in serving or pid in free:
            continue
        if any(row['profile'][field] is None for field in
               ('health_max', 'martial_strength', 'intellect', 'virtue', 'terrain_affinity')):
            continue
        city = data['appearance_locations'].get(pid)
        windows = data.get('appearance_windows', {}).get(pid)
        resolve_death_year = False
        if windows is not None:
            current = next((window for window in windows if tuple(window['start'])
                            <= (year, month) <= tuple(window['end'])), None)
            if current is None:
                continue
            city = current['city']
            resolve_death_year = current.get('resolve_death_year') is True
        birth, service, death = (row[field] for field in ('birth_year', 'service_year', 'death_year'))
        if None in (birth, service, death) or birth > year or service > year or death < year:
            continue
        if death == year and not resolve_death_year:
            continue
        if city in active:
            free[pid] = city
    return free


def apply_household_dates(catalog, starts, free):
    """Account independently for household registration at 13 and service at 15."""
    from remake.households import WOMEN
    from remake.succession import parent_child_pairs
    data = catalog.data
    year = data['start_year']
    rulers = {pid: r['city'] for pid, r in starts.items() if r.get('ruler')}
    parents = {}
    for parent, child in parent_child_pairs():
        if parent in rulers:
            parents.setdefault(child, rulers[parent])
    waiting = {}
    for person in data['people']:
        pid = person['person_id']
        if pid not in WOMEN or person['birth_year'] is None:
            continue
        age = year - person['birth_year']
        if age >= 15 and (pid in starts or pid in free or year >= person['service_year']):
            continue
        posted = starts.pop(pid, None)
        city = posted['city'] if posted else free.pop(pid, None)
        if age < 13:
            continue
        owner = data['initial_owners'][city] if posted else None
        if not city and age < 15 and pid in parents:
            city = parents[pid]
            owner = data['initial_owners'][city]
        if not city:
            first = next(iter(data.get('appearance_windows', {}).get(pid, ())), {})
            city = first.get('city') or data['appearance_locations'].get(pid)
            owner = first.get('faction')
        if city not in data['active_cities']:
            continue
        if age < 15:
            waiting[pid] = dict(city=city, owner=None if owner == 'neutral' else owner)
        else:
            check(not owner, 'New early appointment requires a roster review: ' + pid)
            free[pid] = city
    return waiting


def loyalty_expectation(source, faction, ruler):
    if faction is None:
        return 0, 'free'
    if ruler:
        return 100, 'ruler'
    if source is None:
        return 80, 'no_source_default'
    if source['loyalty'] is None:
        return 80, 'source_ruler_marker_default'
    if faction in source['faction_ids']:
        return source['loyalty'], 'source_context_applied'
    return 80, 'source_context_mismatch_default'


def relationship_expectation(policy, ruler_id, person_id, year, baseline):
    """Independent data oracle: dated exceptions win, positive floors do not stack."""
    eligible = lambda item: (item['ruler_id'] == ruler_id and item['person_id'] == person_id
                            and item.get('start_year', 1) <= year <= item.get('end_year', 400))
    blocked = [item for item in policy['exceptions'] if eligible(item)]
    if blocked:
        item = sorted(blocked, key=lambda entry: entry['id'])[0]
        return baseline, dict(id=item['id'], ruler_id=ruler_id, kind=item['kind'], blocked=True)
    candidates = [item for item in policy['records'] if eligible(item)]
    if not candidates:
        return baseline, None
    item = sorted(candidates, key=lambda entry: (-entry['floor'], entry['id']))[0]
    check(type(item['floor']) is int and 1 <= item['floor'] <= 99, 'Invalid relationship floor')
    return max(baseline, item['floor']), dict(id=item['id'], ruler_id=ruler_id,
        kind=item['kind'], blocked=False, floor=item['floor'])


def reviewed_virtues(abilities):
    """Cross-check the accepted decisions independently of the runtime table."""
    changes = {}
    for group, name in (('A', 'map-547/review.tsv'), ('B', 'map-547-b/values.tsv')):
        with (ROOT / 'docs/verification' / name).open(encoding='utf-8', newline='') as source:
            rows = csv.reader(source, delimiter='\t')
            next(rows)
            for row in rows:
                if not row[0].startswith(group):
                    continue
                pid = row[1]
                old, new = (int(row[i].split()[4]) for i in (3, 5))
                if old != new:
                    check(pid not in changes and old == abilities[pid]['charisma'] and 1 <= new <= 99,
                          'Review did not match retained charisma: ' + pid)
                    changes[pid] = new
    check(len(changes) == 13, 'Unexpected charisma review coverage')
    return changes


def audit():
    index_path = ROOT / 'game/data/campaigns/index.json'
    index = read(index_path)
    people_path = ROOT / 'game/config/campaigns/people.json'
    source_path = ROOT / 'game/config/references/cnblogs-officer-stats.json'
    abilities_path = ROOT / 'game/config/references/san14-abilities.json'
    dlc_abilities_path = ROOT / 'game/config/references/san14-dlc-abilities.json'
    relationship_path = ROOT / 'game/config/references/officer-relations-v1.json'
    relationship_policy = read(relationship_path)
    check(relationship_policy['schema'] == 'tk2-officer-relations-v1'
          and relationship_policy['rules_version'] == 'officer-relations-v1', 'Unknown relationship policy')
    people = read(people_path)['people']
    reference = read(source_path)
    sources = {row['person_id']: row for row in reference['records'] if row['person_id']}
    original_abilities = {row['person_id']: row['stats'] for row in read(abilities_path)['abilities']}
    dlc_abilities = {row['person_id']: row['stats'] for row in read(dlc_abilities_path)['abilities']}
    check(len(original_abilities) == 1000 and len(dlc_abilities) == 4
          and not (original_abilities.keys() & dlc_abilities.keys()),
          'Unexpected SAN14 base or supplemental DLC coverage')
    abilities = original_abilities | dlc_abilities
    virtues = reviewed_virtues(abilities)
    check(len(index['catalogs']) == 29, 'Expected 29 current scenarios')
    check(len(people) == 1083 and len(sources) == 224
          and set(abilities) <= set(people) and set(sources) <= set(people),
          'Unexpected factual reference coverage')
    check(len(set(people) - set(abilities)) == 79
          and len(set(people) - set(sources)) == 859,
          'Unexpected charisma/initial-health default coverage')
    paths = [ROOT / 'game/data' / name for name in index['catalogs']]
    session = CampaignSession(paths)
    source_index = read(ROOT / 'game/config/campaigns/index.json')
    scenario_sources = {entry['id']: read(ROOT / 'game/config/campaigns' / entry['file'])
                        for entry in source_index['scenarios']}
    scenarios = []
    totals = Counter()
    for path in paths:
        compiled_catalog = read(path)
        scenario_id = compiled_catalog['id']
        catalog = session.catalogs[scenario_id]
        compiled_people = {person['person_id']: person for person in compiled_catalog['people']}
        data = catalog.data
        check(compiled_catalog['rules']['city_officer_capacity'] == 99, scenario_id + ': stored capacity changed')
        check(catalog.rules.city_officer_capacity == 100, scenario_id + ': city capacity changed')
        check(catalog.rules.battle_officers_per_side == 10, scenario_id + ': battle capacity changed')
        check(set(compiled_people) == set(people), scenario_id + ': canonical person set changed')
        guandu = scenario_id == 'mainland200-01'
        cai_yang = 'historical-cai-yang-runan'
        supplements = {cai_yang} if guandu else set()
        early_han = scenario_id in ('mainland184-02', 'mainland188-06')
        if early_han:
            supplements.update(COURT)
        check(set(catalog.definitions) == set(people) | supplements,
              scenario_id + ': unexpected runtime person set')
        if early_han:
            for pid, expected in COURT.items():
                person = catalog.by_id[catalog.ids[pid]]
                identity = tuple(person[k] for k in ('runtime_id', 'name', 'birth_year', 'service_year', 'death_year'))
                check((*identity, person['profile']['virtue']) == expected
                      and person['profile']['health_max'] == 80 and data['appearance_windows'][pid] == [],
                      scenario_id + ': unexpected imperial identity or free recruitment window: ' + pid)
                check(person['initialization'] == dict(schema='tk2-officer-initialization-v1', health=80,
                                                       default_loyalty=80, source_loyalty=None),
                      scenario_id + ': unexpected imperial initialization: ' + pid)
        if guandu:
            definition = catalog.definitions[cai_yang]
            expected_window = dict(start=[200, 7], end=[201, 9], city='yingchuan', faction='wei', resolve_death_year=True)
            check(catalog.ids[cai_yang] == 1199 and definition.name == '蔡阳'
                  and (definition.service_year, definition.death_year) == (200, 201)
                  and data['appearance_windows'][cai_yang] == [expected_window],
                  scenario_id + ': unexpected Cai Yang deployment window')
        override = scenario_sources[scenario_id].get('people_overrides', {})
        check(not (set(override) - {'update'}), scenario_id + ': unsupported person override shape')
        overrides = override.get('update', {})
        check(set(overrides) <= set(people), scenario_id + ': unknown person override')
        date_overrides = []
        charisma_count = fallback_count = 0
        for pid, canonical_person in people.items():
            person = catalog.by_id[catalog.ids[pid]]
            compiled = compiled_people[pid]
            patch = overrides.get(pid, {})
            check(not (set(patch) - {'set'}), scenario_id + ': unsupported individual override shape')
            expected_identity = {field: patch.get('set', {}).get(field, canonical_person[field])
                                 for field in CANONICAL_FIELDS}
            check(all(compiled[field] == expected_identity[field] for field in CANONICAL_FIELDS),
                  scenario_id + ': canonical person identity/date mismatch: ' + pid)
            correction = catalog.appearance_year_corrections.get(pid)
            if correction:
                expected_identity['service_year'] = correction[1]
                if correction == RUNTIME_SERVICE_YEARS.get(pid):
                    expected_identity['chronology_basis'] = 'historical_succession_appearance_correction'
            if guandu and pid == 'san14-candidate-0208':
                expected_identity.update(death_year=201,
                    chronology_basis='《資治通鑑》載建安六年曹操擊汝南時龔都部眾散去，龔都下落不詳。201年是本劇本的退場界線。')
            check(all(person[field] == expected_identity[field] for field in CANONICAL_FIELDS),
                  scenario_id + ': runtime person identity/date mismatch: ' + pid)
            check(all(person[field] == canonical_person[field]
                      for field in ('person_id', 'runtime_id', 'name')),
                  scenario_id + ': a scenario overrode stable identity: ' + pid)
            changed_dates = {field: dict(canonical=canonical_person[field], scenario=compiled[field])
                             for field in ('birth_year', 'service_year', 'death_year', 'chronology_basis')
                             if compiled[field] != canonical_person[field]}
            if changed_dates:
                date_overrides.append(dict(person_id=pid, name=person['name'], fields=changed_dates))
            source = sources.get(pid)
            health = source['health'] if source else 80
            prior_cap = canonical_person['pre_campaign_stat_policy_v1']['profile']['health_max']
            expected_virtue = min(99, abilities[pid]['charisma']) if pid in abilities else 60
            charisma_count += pid in abilities
            fallback_count += pid not in abilities
            check(person['profile']['virtue'] == expected_virtue,
                  scenario_id + ': incorrect charisma/default virtue: ' + pid)
            check(person['profile']['source_stats'] == canonical_person['profile']['source_stats'],
                  scenario_id + ': source abilities changed: ' + pid)
            if pid in abilities:
                check(person['profile']['source_stats'] == abilities[pid],
                      scenario_id + ': source abilities differ from the SAN14 reference: ' + pid)
            check(person['initialization']['health'] == health
                  and person['profile']['health_max'] == max(prior_cap, health),
                  scenario_id + ': incorrect independent health/cap policy: ' + pid)
            if source:
                expected_source = dict(value=source['loyalty'], display=source['loyalty_display'],
                    source_faction_label=source['faction_label'], faction_ids=source['faction_ids'],
                    reference='game/config/references/cnblogs-officer-stats.json',
                    source_row_id=source['source_row_id'])
                check(person['initialization']['source_loyalty'] == expected_source,
                      scenario_id + ': initial loyalty provenance changed: ' + pid)
            else:
                check(person['initialization']['source_loyalty'] is None,
                      scenario_id + ': unbound source incorrectly applied: ' + pid)
        check((charisma_count, fallback_count) == (len(abilities), len(people) - len(abilities)),
              scenario_id + ': virtue coverage changed')
        player = next(iter(catalog.factions))
        session.command('new', dict(scenario=scenario_id, faction=player, seed=SEED), session.revision)
        game, state = session.game, session.game.state
        check(set(state.cities) == set(data['active_cities']), scenario_id + ': active cities changed')
        starts = {row['person_id']: row for row in data['initial_officers']}
        expected_free = expected_free_people(catalog)
        waiting = apply_household_dates(catalog, starts, expected_free)
        check(state.extension['women_debut'] == {str(catalog.ids[k]): v for k,v in waiting.items()},
              scenario_id + ': household registration changed')
        actual_people = {officer.person_id for officer in state.officers.values()}
        if early_han:
            check(actual_people.intersection(COURT) == {LING} and starts[LING]['city'] == 'henan'
                  and starts[LING]['ruler'] and data['initial_owners']['henan'] == 'han'
                  and data['faction_rulers']['han'] == state.extension['leaders']['han'] == COURT[LING][0],
                  scenario_id + ': unexpected imperial opening')
        check(not (set(starts) & set(expected_free)), scenario_id + ': serving/free collision')
        check(actual_people == set(starts) | set(expected_free) | set(waiting), scenario_id + ': opening population changed')
        counts = Counter()
        changes = []
        expected_rosters = {city: [] for city in state.cities}
        for pid, row in starts.items():
            expected_rosters[row['city']].append(catalog.ids[pid])
        for city_id, city in state.cities.items():
            check(city.owner == data['initial_owners'][city_id], scenario_id + ': opening ownership changed')
            check(city.roster.officer_ids == expected_rosters[city_id], scenario_id + ': opening roster changed')
            check(len(city.roster.officer_ids) <= catalog.rules.city_officer_capacity, scenario_id + ': city over capacity')
        for ident, officer in sorted(state.officers.items()):
            pid = officer.person_id
            if pid == LING:
                expected_id, name, _, _, _, base_virtue = COURT[pid]
                prior_health = 80
            else:
                person = people[pid]
                expected_id, name = person['runtime_id'], person['name']
                prior_health = person['pre_campaign_stat_policy_v1']['profile']['health_max']
                base_virtue = min(99, abilities[pid]['charisma']) if pid in abilities else 60
            row, source = starts.get(pid), sources.get(pid)
            ruler = bool(row and row.get('ruler'))
            role = 'ruler' if ruler else 'serving' if row else 'free'
            if pid in waiting:
                role = 'waiting'
                check(str(ident) not in state.extension['free_locations'], scenario_id + ': minor available for hire')
            city = waiting[pid]['city'] if pid in waiting else row['city'] if row else expected_free[pid]
            faction = data['initial_owners'][city] if row else None
            expected_health = source['health'] if source else 80
            expected_loyalty, reason = loyalty_expectation(source, faction, ruler)
            relationship = None
            if faction is not None and not ruler:
                leader = data['faction_rulers'].get(faction)
                leader_pid = catalog.by_id[leader]['person_id'] if leader in catalog.by_id else None
                baseline = expected_loyalty
                expected_loyalty, relationship = relationship_expectation(relationship_policy,
                    leader_pid, pid, data['start_year'], baseline)
                counts['relationship_matches'] += relationship is not None
                counts['relationship_exceptions'] += bool(relationship and relationship['blocked'])
                counts['relationship_loyalty_increased'] += expected_loyalty > baseline
            prior_loyalty = 100 if ruler else 80 if row else 0
            check(officer.runtime_id == ident == expected_id,
                  scenario_id + ': runtime person ID changed: ' + pid)
            check(officer.faction_id == faction, scenario_id + ': officer ownership changed: ' + pid)
            check(officer.health == expected_health and officer.loyalty == expected_loyalty,
                  scenario_id + ': independent runtime health/loyalty mismatch: ' + pid)
            check(officer.profile.virtue == virtues.get(pid, base_virtue),
                  scenario_id + ': runtime virtue mismatch: ' + pid)
            if role == 'free':
                check(state.extension['free_locations'][str(ident)] == city,
                      scenario_id + ': free appearance city changed: ' + pid)
            counts[role] += 1
            if reason not in ('ruler', 'free'):
                counts[reason] += 1
            counts['initial_health_changed'] += officer.health != prior_health
            counts['health_cap_increased'] += officer.profile.health_max > prior_health
            counts['ordinary_loyalty_changed'] += role == 'serving' and officer.loyalty != 80
            if officer.health != prior_health or officer.loyalty != prior_loyalty:
                changed = dict(person_id=pid, runtime_id=ident, name=name, role=role,
                    city=city, faction=faction, source_row_id=source['source_row_id'] if source else None,
                    previous_initial_health=prior_health, initial_health=officer.health,
                    previous_health_max=prior_health, health_max=officer.profile.health_max,
                    previous_loyalty=prior_loyalty, loyalty=officer.loyalty, loyalty_reason=reason)
                if relationship:
                    changed['relationship'] = relationship
                changes.append(changed)
        saved = session.export_save()
        saved_bytes = canonical(saved)
        rng_before = (state.rng.state, state.rng.draws)
        for city_id, city in state.cities.items():
            response = session.preview_city(scenario_id, city_id)
            preview = response['city']
            check((response['scenario'], response['year'], response['month'], response['capacity'])
                  == (scenario_id, state.year, state.month, catalog.rules.city_officer_capacity), scenario_id + ': preview date/capacity mismatch')
            check(preview['owner'] == city.owner, scenario_id + ': preview owner mismatch')
            check(all(preview[field] == getattr(city, field) for field in ('gold', 'grain', 'reserves')),
                  scenario_id + ': preview stocks mismatch')
            check([row['id'] for row in preview['officers']] == city.roster.officer_ids,
                  scenario_id + ': preview roster mismatch')
            for row in preview['officers']:
                officer = state.officers[row['id']]
                check((row['person_id'], row['health'], row['loyalty'], row['virtue'], row['troops'])
                      == (officer.person_id, officer.health, officer.loyalty, officer.profile.virtue, officer.troops),
                      scenario_id + ': preview officer attributes mismatch')
                check(row['is_ruler'] == bool(starts[officer.person_id].get('ruler')),
                      scenario_id + ': preview ruler role mismatch')
        check(rng_before == (state.rng.state, state.rng.draws), scenario_id + ': previews consumed RNG')
        check(canonical(session.export_save()) == saved_bytes, scenario_id + ': previews mutated the save')
        # A fresh game uses the dated survey overlay. Resolve that identity
        # independently through the same loader used for imported saves.
        restored = CampaignSession([path])
        restored.load_save(saved, restored.revision)
        twin = restored.game
        check(twin.catalog.sha256 == game.catalog.sha256, scenario_id + ': route version changed')
        check(canonical(twin.export_save()) == saved_bytes, scenario_id + ': save roundtrip changed state')
        check(all((officer.health, officer.loyalty) == (twin.state.officers[ident].health, twin.state.officers[ident].loyalty)
                  for ident, officer in state.officers.items()), scenario_id + ': save roundtrip reset officer attributes')
        result = dict(scenario=scenario_id, title=data['title'], year=state.year, month=state.month,
            player=player, seed=SEED, cities=len(state.cities), serving=counts['serving'] + counts['ruler'],
            rulers=counts['ruler'], ordinary_serving=counts['serving'], free=counts['free'], waiting=counts['waiting'],
            total_instantiated=len(state.officers), initial_health_changed=counts['initial_health_changed'],
            health_cap_increased=counts['health_cap_increased'],
            ordinary_loyalty_changed=counts['ordinary_loyalty_changed'],
            source_context_applied=counts['source_context_applied'],
            source_context_mismatch_defaults=counts['source_context_mismatch_default'],
            source_ruler_marker_nonruler_defaults=counts['source_ruler_marker_default'],
            no_source_loyalty_defaults=counts['no_source_default'],
            relationship_matches=counts['relationship_matches'],
            relationship_exceptions=counts['relationship_exceptions'],
            relationship_loyalty_increased=counts['relationship_loyalty_increased'],
            virtue_coverage=dict(san14_charisma=charisma_count, missing_charisma_default60=fallback_count),
            city_capacity=catalog.rules.city_officer_capacity, battle_capacity=catalog.rules.battle_officers_per_side,
            preview_cities_checked=len(state.cities), preview_officers_checked=len(starts),
            preview_rng_unchanged=True, preview_save_bytes_unchanged=True,
            save_roundtrip_bytes_equal=True, save_health_loyalty_preserved=True,
            canonical_ids_match=True, declared_source_dates_match=True,
            declared_person_date_overrides=date_overrides, opening_ownership_rosters_match=True,
            rng=dict(state=state.rng.state, draws=state.rng.draws),
            opening_save_sha256=hashlib.sha256(saved_bytes).hexdigest(), changed_people=changes)
        for field in ('cities', 'serving', 'rulers', 'ordinary_serving', 'free', 'waiting', 'total_instantiated',
                      'initial_health_changed', 'health_cap_increased', 'ordinary_loyalty_changed',
                      'source_context_applied', 'source_context_mismatch_defaults',
                      'source_ruler_marker_nonruler_defaults', 'no_source_loyalty_defaults',
                      'relationship_matches', 'relationship_exceptions', 'relationship_loyalty_increased',
                      'preview_cities_checked', 'preview_officers_checked'):
            totals[field] += result[field]
        scenarios.append(result)
    return dict(schema='tk2-officer-stat-scenario-audit-v1', policy_id='campaign-officer-stats-v1',
        seed=SEED, scenario_count=len(scenarios),
        methodology='Fresh normal-difficulty game in every catalog. Expected health/loyalty are independently '
                    'derived from the pinned cnblogs reference, explicit faction context and a separate exact-person '
                    'dated relationship-policy oracle with exception precedence and non-stacking floors; virtue is checked '
                    'against retained SAN14 facts at import and the 13 reviewed charisma changes in play. '
                    'The two early Han openings independently check the three supplemental imperial identities, '
                    'their recruitment exclusions and the reigning emperor. Every city preview is compared with runtime state '
                    'without RNG/save mutation, then the complete save is loaded into a fresh same-version campaign.',
        scope='Opening verification only, not historical certification of existing placements or a migration of older saves. '
              'Changed-person lists contain initial health/loyalty changes only; full virtue changes are in officer-stat-changes-v1.json.',
        references=dict(people='game/config/campaigns/people.json',
            virtue_reviews=['docs/verification/map-547/review.tsv', 'docs/verification/map-547-b/values.tsv'],
            cnblogs='game/config/references/cnblogs-officer-stats.json',
            cnblogs_archive_sha256=reference['source']['archive_sha256'],
            cnblogs_factual_records_sha256=reference['source']['factual_records_sha256'],
            san14='game/config/references/san14-abilities.json',
            san14_dlc=dlc_abilities_path.relative_to(ROOT).as_posix(),
            san14_dlc_sha256=hashlib.sha256(dlc_abilities_path.read_bytes()).hexdigest(),
            officer_relations='game/config/references/officer-relations-v1.json',
            officer_relations_sha256=hashlib.sha256(relationship_path.read_bytes()).hexdigest()),
        summary=dict(totals), scenarios=scenarios)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Check the report byte-for-byte without writing')
    args = parser.parse_args()
    report = audit()
    rendered = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
    if args.check:
        check(REPORT.read_text(encoding='utf-8') == rendered, 'Scenario-stat audit report is stale')
    else:
        REPORT.write_text(rendered, encoding='utf-8')
    print(json.dumps(dict(check=args.check, scenarios=report['scenario_count'], **report['summary']), ensure_ascii=False))


if __name__ == '__main__':
    main()
