"""Compose the 279 campaign from the shared board assembled by build_campaigns."""
from copy import deepcopy


def assemble(base, spec):
    if spec['schema'] != 'tk2-jin-opening-v1' or base['id'] != spec['base']:
        raise ValueError('Invalid Jin campaign template')
    data = deepcopy(base)
    data.update(id=spec['id'], title='279年11月 · '+spec['title'], start_year=279, start_month=11,
                historical_successions={}, faction_rulers={}, initial_officers=[], initial_free_officers=[], initial_governors={},
                appearance_locations={}, appearance_windows={}, era_assignments={})
    data.pop('dlc_audit', None)
    data['coverage']['source_scenario'] = spec['id']
    data['placement_completion'] = dict(
        schema='tk2-placement-completion-v1', complete=True, pending=0, capacity=99,
        city_owner_corrections=[], source_snapshot_complete=False,
        source_boundary='Historical command appointments, inferred unit strengths and staging cities.')
    data['main_scenario'] = dict(
        group='supplement', title=spec['title'], fictional=False, category='historical',
        title_i18n={'zh-Hant':spec['title'], 'ja':'天下は晋に帰す'},
        summary=spec['summary'], summary_i18n={'zh-Hant':spec['summary'], 'ja':spec['ja']},
        official_source=spec['sources'][0], source_urls=spec['sources'], adaptation=True,
        setup_basis='jin_shu_six_fronts', city_economy='jin-mobilized-v1',
        profiles_complete=True, roster_complete=True,
        story_note_i18n={'zh-Hant':'各路配置為本作推演。','ja':'各軍の配置は本作の推定です。'})
    data['design_notes'] = [spec['summary']]
    # Retain the historical successor's engine key for routes, diplomacy and saves.
    data['factions'] = [
        dict(id='wei', name='西晉', captain='司马炎', city='henan', color='#916a47', standard=['晉',265,12]),
        dict(id='wu', name='孫吳', captain='孙皓', city='danyang', color='#9b4b3d', standard=['吳',229,4]),
        dict(id='guo_ma', name='郭馬', captain='郭马', city='nanhai', color='#317866')]
    owners = data['initial_owners']
    for key, side in owners.items():
        owners[key] = {'shu':'wei','lu_xing':'wu','goguryeo':'neutral'}.get(side,side)
    owners.update(ruyin='wei', zhangwu='wei', wuxing='wu', shian='wu', shixing='wu', nanhai='guo_ma')
    data['active_cities'] = [c['id'] for c in data['cities'] if c['id'] in owners]
    if len(spec['fronts']) != 6 or sum(row[2] for row in spec['fronts']) != 210000:
        raise ValueError('Expected six mobilized columns and 210,000 troops')
    posts = dict(spec['posts'])
    for city, direction, troops, commanders in spec['fronts']:
        if city in posts or owners[city]!='wei' or troops != 10000*len(commanders):
            raise ValueError('Invalid Jin column '+direction)
        posts[city] = commanders
        data['initial_city_resources'][city].update(grain=26000, gold=3600)
    stations = {name:city for city, names in posts.items() for name in names}
    if len(stations) != sum(map(len,posts.values())):
        raise ValueError('Duplicate Jin posting')
    rulers = {row['captain']:row['id'] for row in data['factions']}
    fronts = {row[0] for row in spec['fronts']}
    for person in data['people']:
        name, pid = person['name'], person['person_id']
        era = dict(source_status='dead', source_ruler=None, source_city=None, year_state='dead',
                   faction=None, city=None, placement_basis=None, status='chronology_excluded',
                   reason='Excluded at the November 279 opening.', death_year_resolved=False,
                   posting_reference=None, membership_revision=None, planning_complete=True,
                   placement_review=dict(basis='chronology', source_urls=[], note='不在開局任職。',
                       reference_date=None, reference_scenario=None, historical_certainty='chronology'),
                   appearance_plan=dict(start=None, end=None, city=None, status='excluded', basis='chronology'),
                   scenario_membership_basis=None, source_snapshot=spec['id'])
        data['era_assignments'][pid] = era
        data['appearance_windows'][pid] = []
        if person['death_year'] < 279:
            continue
        city = stations.pop(name, None)
        if not city:
            # Retired rulers, uncertain late affiliations and death-year cases.
            if person['death_year']==279:
                era.update(source_status='death_year_review', year_state='death_year_review',
                           reason='No confirmed service at the November opening.')
                continue
            city = base['appearance_locations'].get(pid,'henan')
            if city not in owners:
                city='henan'
            side, status = None, 'free'
            data['initial_free_officers'].append(dict(person_id=pid,city=city,resolve_death_year=False))
        else:
            side, status = owners[city], 'serving'
            if name in rulers:
                if rulers[name] != side:
                    raise ValueError('Mismatched ruler')
                data['faction_rulers'][side] = person['runtime_id']
            troops = 10000 if city in fronts else 6500 if side=='wu' else 4000
            data['initial_officers'].append(dict(person_id=pid,city=city,troops=troops,
                                                 ruler=name in rulers,resolve_death_year=False))
        data['appearance_locations'][pid] = city
        era.update(year_state='available', status=status, source_status=status, city=city, faction=side,
                   placement_basis='jin_campaign', reason=None,
                   placement_review=dict(basis='jin_campaign', source_urls=spec['sources'][:1],
                       historical_certainty='authorial_region_placement', note='晉吳前線與守備推定。',
                       reference_date=None,reference_scenario=None),
                   appearance_plan=dict(start=[279,11],end=[person['death_year'],12],city=city,
                                        status=status,basis='jin_campaign'))
    if stations or data['faction_rulers'].keys() != set(rulers.values()):
        raise ValueError(f'Unplaced Jin officers: {stations}')
    return data


if __name__ == '__main__':
    import json
    import sys
    from pathlib import Path
    here = Path(__file__).resolve().parent
    sys.path.insert(0, str(here))
    from build_campaigns import summarize_placement, encoded

    spec = json.loads((here/'config/supplements/279-11.json').read_text())
    data = assemble(json.loads((here/'data/campaigns/263-05.json').read_text()), spec)
    summarize_placement(data)
    target = here/'data/supplements/279-11.json'
    if '--check' in sys.argv:
        if target.read_bytes() != encoded(data):
            raise SystemExit('Rebuild the 279 campaign with game/jin_opening.py')
    else:
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(encoded(data))
