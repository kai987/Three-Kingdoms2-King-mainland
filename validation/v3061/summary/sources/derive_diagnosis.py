"""Read the sealed V3.0.6 source archive and recompute V3.0.6.1 D1–D4.

No game is advanced. The fixed source checkout is used only to authenticate
and expand the saves. The inherited raw verifier links all actual meals first.
"""
from argparse import ArgumentParser
from collections import Counter, defaultdict, deque
import csv
from fractions import Fraction
import gzip
import json
from pathlib import Path
import subprocess
import sys

ENGINE_SOURCE = '853d1c32cab7eade4e17e5c6ab81749d28aa26e8'
ENGINE_GAME = '8c720350460de34d75c921cdf8803f21210cb7c9'
PROTOCOL = '63fd756651d2e5fccd9af8500d5cc9cbcf320ffc11ab84e197d97b953746c1ab'
ARCHIVE = '9b50bc8f4593481128293afdf250884710207d93'
GROUPS = ('common', 'off_only', 'on_only', 'ambiguous')
METRICS = ('departures', 'ai_sorties', 'march_moving_days', 'outbound_completed', 'battles')


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def json_file(output, name, value):
    (output / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf8')


def csv_file(output, name, rows):
    columns = dict.fromkeys(k for row in rows for k in row)
    with (output / name).open('w', encoding='utf8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, lineterminator='\n')
        writer.writeheader()
        writer.writerows({key: canonical(value) if isinstance(value, (dict, tuple, list)) else value
                          for key, value in row.items()} for row in rows)


def epoch(r):
    return '.'.join(str(r['event_' + f]) for f in ('year','month','day'))


def read_save(directory, name):
    with gzip.open(directory / name, 'rt', encoding='utf8') as stream:
        return verified_save_content(json.load(stream))['state']


def verify_inputs(archive, repo):
    for name, tree in (('source', ENGINE_SOURCE), ('game', ENGINE_GAME)):
        head = subprocess.check_output(['git', '-C', str(repo), 'rev-parse', 'HEAD:' + name], text=True).strip()
        need(head == tree, ('source identity', name, head))
        result = subprocess.run(['git', '-C', str(repo), 'status', '--porcelain', '--', name],
                                check=True, capture_output=True, text=True)
        need(not result.stdout.strip(), ('modified source used to decode saves', name))
    index = subprocess.check_output(['git', 'show', ARCHIVE + ':validation/v306/SHA256SUMS.txt'],
                                    cwd=archive, text=True)
    members = {}
    for row in index.splitlines():
        hash_, name = row.split(maxsplit=1)
        name = name.removeprefix('./').removeprefix('*')
        need(checksum(archive / name) == hash_, ('V306 hash',name))
        members[name] = hash_
    return members


def city_accounts(directory, data, city):
    opening, closing = [read_save(directory, name)['cities'][city]
                        for name in ('opening.save.json.gz', 'terminal.save.json.gz')]
    grain, owner = opening['grain'], opening['owner']
    payments, ledger, meals = Counter(), [], []
    famine = garrison_accounts(directory, data['run'])
    windows = []
    for commit, events in data['legacy'].items():
        window_start = grain
        flows = Counter()
        meal = None
        pending = None
        for r in events:
            if r.get('city') != city:
                continue
            if r['kind'] == 'warehouse_posting':
                if r['resource'] == 'ownership':
                    need(r['balance_before'] == owner, (directory,city,r['sequence'],'opening owner'))
                    owner = r['balance_after']
                    ledger.append(dict(arm=directory.name, city=city, commit=commit, sequence=r['sequence'],
                                       phase=r['phase'], event_tick=r.get('event_tick'), date=epoch(r),
                                       owner=owner, kind='ownership', category=r['category'],
                                       before=r['balance_before'], after=owner))
                if r['resource'] != 'grain':
                    continue
                need(r['balance_before'] == grain and r['balance_after'] == grain + r['delta'],
                     (directory,city,r['sequence'],'unclosed grain'))
                if r['category'] == 'city_consumption':
                    need(pending is None, (directory,city,commit,'duplicate settlement debit'))
                    pending = r
                grain = r['balance_after']
                payments[r['category']] += r['delta']
                phase = 'after_city_meal' if meal is not None else 'through_city_meal'
                flows[(phase, r['category'])] += r['delta']
                ledger.append(dict(arm=directory.name, city=city, commit=commit, sequence=r['sequence'],
                                   phase=r['phase'], event_tick=r.get('event_tick'), date=epoch(r), owner=r['owner'],
                                   kind='grain', category=r['category'], before=r['balance_before'],
                                   delta=r['delta'], after=grain, convoy_id=r.get('convoy_id'),
                                   supply_channel=r.get('supply_channel'), site=r.get('site')))
            elif r['kind'] == 'city_meal_settled':
                need(meal is None and r['grain_after_settlement'] == grain and r['owner'] == owner,
                     (directory,city,commit,'city meal bounds'))
                independent = verify_city(r)
                if r['paid_grain']:
                    need(pending is not None and (pending['balance_before'], pending['delta']) ==
                         (r['grain_before_settlement'], -r['paid_grain']),
                         (directory,city,commit,'no real meal debit'))
                else:
                    need(pending is None, (directory,city,commit,'zero meal has debit'))
                active_slice = Fraction(r['active_garrison'] * 30 * 10, 5000)
                reserve_slice = Fraction(r['reserve_troops'] * 15 * 10, 5000)
                proof = famine.get((r['settlement_tick'],city,owner))
                combined_loss = verify_garrison(r, proof) if proof else 0
                need(bool(proof) == bool(r['missing_grain']), (directory,city,commit,'garrison observations'))
                reserve_losses = independent['reserve_losses']
                meal = dict(arm=directory.name, city=city, commit=commit, date=epoch(r), sequence=r['sequence'],
                            tick=r['settlement_tick'], owner=owner, population=r['population'],
                            active=r['active_garrison'], reserves=r['reserve_troops'],
                            resident_due=r['resident_due'], active_unrounded=str(active_slice),
                            reserve_unrounded=str(reserve_slice), garrison_due=r['garrison_due'],
                            joint_rounding=str(Fraction(r['garrison_due']) - active_slice - reserve_slice),
                            required=r['required_grain'], paid=r['paid_grain'], missing=r['missing_grain'],
                            grain_before=r['grain_before_settlement'], grain_after=grain,
                            debit_sequence=pending['sequence'] if pending else None,
                            resident_losses=independent['resident_losses'], active_losses=combined_loss-reserve_losses,
                            reserve_losses=reserve_losses, soldiers_before=proof['soldiers_before'] if proof else None,
                            soldiers_after=proof['soldiers_after'] if proof else None)
                meals.append(meal)
                pending = None
        need(pending is None and window_start + sum(flows.values()) == grain, (directory,city,commit,'commit closure'))
        windows.append(dict(arm=directory.name, city=city, commit=commit, owner_at_close=owner,
                            grain_at_open=window_start, grain_at_close=grain,
                            city_meal_sequence=meal['sequence'] if meal else None,
                            before_and_including_meal={k[1]:v for k,v in flows.items() if k[0]=='through_city_meal'},
                            after_meal={k[1]:v for k,v in flows.items() if k[0]=='after_city_meal'}))
    need((grain,owner) == (closing['grain'],closing['owner']) and opening['grain']+sum(payments.values()) == grain,
         (directory,city,'terminal save closure'))
    return ledger, meals, windows, dict(opening_grain=opening['grain'], terminal_grain=grain,
           opening_owner=opening['owner'], terminal_owner=owner, buckets=dict(payments),
           required=sum(r['required'] for r in meals), paid=sum(r['paid'] for r in meals),
           shortages=sum(bool(r['missing']) for r in meals), missing=sum(r['missing'] for r in meals),
           active_losses=sum(r['active_losses'] for r in meals),
           reserve_losses=sum(r['reserve_losses'] for r in meals),
           resident_losses=sum(r['resident_losses'] for r in meals))


def episode(r):
    raw = r['raw']
    return r['unit_id'], raw['start_tick'], r['source'], r['target']


def meal_inputs(r):
    raw, refill = r['raw'], r['refill'] or {}
    price = raw['price']
    mandatory, divisor = raw['mandatory'], raw['divisor']
    funded = raw['bag_before'] * divisor + raw['before_credit']
    bill = mandatory * raw['units']
    gap = max(0, bill-funded)
    return dict(commit=r['commit'], tick=r['tick'], sequence=r['sequence'],
                ration_order=raw['order'], legacy_anchor=raw['after_legacy_sequence'],
                unit=r['unit_id'], source=r['source'], target=r['target'], path=r['route'],
                owner=r['owner'], actors=raw['officers'], city=r['current_city'],
                next_legal_supply_node=r['next_legal_supply_node'], current_position=raw['position_before'],
                moved=raw['moved'], before_refill=raw['bag_before']-refill.get('actual_received_grain',0),
                after_refill=raw['bag_before'], after_meal=raw['bag_after'], credit=raw['before_credit'],
                due=r['required_grain'], paid=r['paid_grain'], missing=r['missing_grain'],
                losses=r['losses'], units=raw['units'], denominator=divisor, base=price['basic'] if price else None,
                projected=price['weight'] if price else None, projection_reason=price['reason'] if price else None,
                mandatory=mandatory, quoted=raw['quoted_weight'], enough=funded>=bill,
                weighted_shortfall=gap, whole_grain_shortfall=(gap+divisor-1)//divisor,
                hold_no_price_observation=price is None, road_order=raw['on_road_order'],
                retreat_requested=r['retreat_requested'], refill=r['refill'])


def stall_rows(arm, data):
    current, runs, ends = {}, [], set()
    for r in data['meals']:
        if r['unit_kind'] != 'march':
            continue
        key = episode(r)
        if r['unit_status'] != 'outbound' or key in ends:
            continue
        if r['raw']['moved']:
            current.pop(key, None)
        else:
            run = current.get(key)
            if run is None:
                run = current[key] = []
                runs.append(run)
            need(not run or run[-1]['tick']+1 == r['tick'], (arm,key,'gap inside frozen zero run'))
            run.append(meal_inputs(r))
        if r['reached_route_endpoint']:
            ends.add(key)
    spans, inputs = [], []
    for run in runs:
        if len(run) < 5:
            continue
        first, last = run[0], run[-1]
        spans.append(dict(arm=arm, unit=first['unit'], owner=first['owner'], actors=first['actors'],
                          source=first['source'], target=first['target'], path=first['path'], at=first['city'],
                          first_tick=first['tick'], last_tick=last['tick'], first_sequence=first['sequence'],
                          observed_days=len(run), counted_days=len(run)-4,
                          first_hunger_tick=next((r['tick'] for r in run if r['missing']),None),
                          missing=sum(r['missing'] for r in run), losses=sum(r['losses'] for r in run),
                          priced_insufficient_days=sum(r['base'] is not None and not r['enough'] for r in run),
                          priced_sufficient_days=sum(r['base'] is not None and r['enough'] for r in run),
                          absent_price_days=sum(r['base'] is None for r in run),
                          terminal_open=any(x['unit_kind']=='march' and x['unit_id']==first['unit']
                                            for x in data['assets'])))
        inputs.extend(dict(arm=arm, start=first['tick'], **r) for r in run)
    need(sum(r['counted_days'] for r in spans) == data['counts']['stalled_outbound_days'], (arm,'stagnation'))
    return spans, inputs


def task_key(row, creation):
    ids = tuple(sorted((str(p['id']) for p in row['people'])))
    return row['owner'], ids, row['source'], row['original_target'], tuple(row['path']), row['commit'], creation


def catalog_tasks(data):
    roots, ai_links, standalone_ai = {}, {}, []
    entries = defaultdict(set)
    returns = []
    for n, events in data['legacy'].items():
        previous = None
        for row in events:
            if row['kind'] == 'road_march_transition':
                action, unit = row['action'], row['unit_id']
                if action == 'departed':
                    need(unit not in roots, ('duplicate root',n,unit))
                    roots[unit] = row
                elif action == 'entered_battle':
                    entries[row['battle_id']].add(unit)
                elif action == 'battle_return_departed':
                    returns.append(row)
            elif row['kind'] == 'ai_sortie':
                # Recorder emits this after the actual departure event, never from rejected offers.
                if (previous is not None and previous['kind']=='road_march_transition' and previous['action']=='departed'
                        and (previous['owner'],previous['source'],previous['original_target']) ==
                        (row['owner'],row['source'],row['target'])):
                    need(previous['unit_id'] not in ai_links, ('duplicate sortie receipt',n))
                    ai_links[previous['unit_id']] = row
                else:
                    standalone_ai.append(row)
            previous = row
    identities = defaultdict(list)
    for unit,row in roots.items():
        creation = 'ai_sortie' if unit in ai_links else 'other_actual_departure'
        identities[task_key(row, creation)].append(unit)
    return roots, ai_links, standalone_ai, entries, returns, identities


def accumulate(arm, data, catalog, category):
    roots, ai, standalone, entries, returns, _ = catalog
    stats = {group: Counter(dict.fromkeys(METRICS,0)) for group in GROUPS}
    units = dict(category)
    unknown = {}
    battle_rows, sortie_rows, unassigned, details = [], [], [], []
    states = defaultdict(list)
    ends = set()
    for raw in returns:
        unit = raw['unit_id']
        proof = {str(p['id']) for p in raw.get('people', [])}
        if not proof:
            # Settlement is keyed by original battle identity and explicitly records its successor IDs.
            settlements = [r for r in data['legacy'][raw['commit']]
                           if r['kind']=='road_battle_route_settled' and r['battle_id']==raw['battle_id']]
            proof = {str(p['id']) for r in settlements for p in r.get('people', [])
                     if p['successor_march']==unit}
        candidates = [candidate for candidate in entries[raw['battle_id']] if candidate in roots
                      and roots[candidate]['owner']==raw['owner'] and
                      proof & {str(p['id']) for p in roots[candidate]['people']}]
        if len(candidates)==1:
            units[unit] = category[candidates[0]]
        else:
            unknown[unit] = 'battle_return_without_unique_outbound_parent'
    for hit in data['arrivals']:
        states[hit['unit_id']].append((hit['action'],hit['sequence']))
    open_assets = {row['unit_id']:row['state'] for row in data['assets'] if row['unit_kind']=='march'}
    for unit,row in roots.items():
        group = category[unit]
        stats[group]['departures'] += 1
        if unit in ai:
            stats[group]['ai_sorties'] += 1
        details.append(dict(arm=arm, category=group, unit=unit, sequence=row['sequence'], commit=row['commit'],
                            date=epoch(row), owner=row['owner'], actors=[p['id'] for p in row['people']],
                            source=row['source'], target=row['original_target'], path=row['path'],
                            creation='ai_sortie' if unit in ai else 'other_actual_departure', initial_bag=row['bag'],
                            first_status=states[unit][0][0] if states[unit] else None,
                            observed_statuses=states[unit], terminal_open_state=open_assets.get(unit)))
    for r in standalone:
        stats['ambiguous']['ai_sorties'] += 1
        sortie_rows.append(dict(arm=arm, category='ambiguous', reason='no adjacent matching departure', **r))
    for unit,r in ai.items():
        sortie_rows.append(dict(arm=arm, category=category[unit], unit=unit, **r))
    moves = Counter()
    for r in data['meals']:
        if r['unit_kind']!='march':
            continue
        unit = r['unit_id']
        group = units.get(unit,'ambiguous')
        if r['raw']['moved']>0:
            stats[group]['march_moving_days'] += 1
            moves[unit] += 1
        key = episode(r)
        if r['unit_status']=='outbound' and r['reached_route_endpoint'] and key not in ends:
            stats[group]['outbound_completed'] += 1
            ends.add(key)
    for unit in sorted(moves):
        if unit not in units:
            unassigned.append(dict(arm=arm, unit=unit, moving_days=moves[unit],
                                   reason=unknown.get(unit,'missing_unambiguous_departure_receipt'),
                                   terminal_open_state=open_assets.get(unit), transitions=states[unit],
                                   known_outbound_completed=sum(key[0]==unit for key in ends)))
    for row in details:
        unit = row['unit']
        row['unit_moving_days'] = moves[unit]
        row['unit_outbound_completed'] = sum(key[0]==unit for key in ends)
        actions = {action for action,_ in states[unit]}
        row['window_status'] = ('open' if unit in open_assets else 'failed' if actions & {
            'origin_lost','weather_army_lost','faction_surrendered','crew_left'} else 'completed'
            if row['unit_outbound_completed'] or actions & {'city_received','retreat_received',
            'settlement_founded', 'entered_battle'} else 'unknown')
    seen = set()
    for events in data['legacy'].values():
        for r in events:
            if r['kind']!='battle_settled':
                continue
            record=r['record']
            battle = record['details']['battle_id']
            need(battle not in seen, (arm,battle,'duplicate battle settlement'))
            seen.add(battle)
            matched=entries[battle]
            groups={units.get(unit,'ambiguous') for unit in matched}
            group=next(iter(groups)) if len(groups)==1 else 'ambiguous'
            stats[group]['battles'] += 1
            battle_rows.append(dict(arm=arm, category=group, battle_id=battle, source_record=record['id'],
                                    commit=r['commit'], sequence=r['sequence'], factions=record['factions'],
                                    cities=record['city_ids'], entrants=sorted(matched), outcome=record['details']['outcome'],
                                    ambiguity=None if group!='ambiguous' else (
                                        'mixed_entrants' if len(groups)>1 else 'no_unique_observed_entrant_category')))
    for metric in METRICS:
        expected = data['counts'][metric] if metric!='ai_sorties' else len(ai)+len(standalone)
        need(sum(g[metric] for g in stats.values())==expected,(arm,metric,'decomposition failed'))
    return stats, details, battle_rows, sortie_rows, unassigned


def compare_tasks(pair, old, new):
    catalogs = [catalog_tasks(arm) for arm in (old,new)]
    before, after = [r[-1] for r in catalogs]
    categories = [{}, {}]
    for key in before.keys() | after.keys():
        left, right = before.get(key,()), after.get(key,())
        group = ('ambiguous' if max(len(left),len(right))>1 else 'common' if left and right
                 else 'off_only' if left else 'on_only')
        for category, units in zip(categories,(left,right),strict=True):
            category.update(dict.fromkeys(units,group))
    arms = [accumulate(pair+'-'+mode, data, catalog, groups) for mode,data,catalog,groups in
            zip(('off','on'),(old,new),catalogs,categories,strict=True)]
    distribution = [dict(pair=pair, category=group, metric=metric, off=arms[0][0][group][metric],
                         on=arms[1][0][group][metric], delta=arms[1][0][group][metric]-arms[0][0][group][metric])
                    for group in GROUPS for metric in METRICS]
    items = [side[1] for side in arms]
    first = [next(row for row in rows if row['category']==category) if any(row['category']==category for row in rows) else None
             for rows,category in zip(items,('off_only','on_only'),strict=True)]
    common = [row for row in items[0] if row['category']=='common']
    other = {task_key(r, 'ai_sortie' if k in catalogs[1][1] else 'other_actual_departure'):r
             for k,r in catalogs[1][0].items() if categories[1][k]=='common'}
    changed = []
    for task in common:
        root = catalogs[0][0][task['unit']]
        row = other[task_key(root,task['creation'])]
        if task['initial_bag']!=row['bag']:
            changed.append(dict(commit=row['commit'], owner=row['owner'], actors=task['actors'], path=row['path'],
                                off_sequence=task['sequence'], on_sequence=row['sequence'],
                                off_bag=task['initial_bag'], on_bag=row['bag']))
    first_rng = next((a['index'] for a,b in zip(old['run']['commands'],new['run']['commands'],strict=True)
                      if a['rng']!=b['rng']),None)
    notes = dict(pair=pair, first_common_departure_funding_difference=changed[:8],
                 first_unpaired_old_new=first, first_rng=first_rng,
                 world=compare_natural(old,new)['first_world'],
                 no_longer_active=sorted(set(old['run']['surviving_factions'])-set(new['run']['surviving_factions'])),
                 terminal_open=[{k:[row for row in data['assets'] if row['unit_kind']==k] for k in ('march','convoy')}
                                for data in (old,new)])
    return distribution, notes, *([*arms[0][i],*arms[1][i]] for i in range(1,5))


def mode_proof(cases, arms):
    streams = []
    relevant = {'city_meal_settled','unit_meal_settled','battle_settled','ai_sortie','agricultural_income',
                'convoy_delivery','warehouse_posting','road_march_transition'}
    for case, arm in zip(cases,arms,strict=True):
        edges = [read_save(case, member) for member in ('opening.save.json.gz','terminal.save.json.gz')]
        metadata = []
        for state in edges:
            extension = state['extension']
            metadata.append({key:extension.pop(key,None) for key in ('route_safety_mode','route_safety')})
        receipts = [{k:r[k] for k in ('index','action','rng','turn')} for r in arm['run']['commands']]
        records = [{k:v for k,v in r.items() if k not in {'sequence','mode'}}
                   for rows in arm['legacy'].values() for r in rows if r['kind'] in relevant]
        streams.append(dict(edges=edges, metadata=metadata, receipts=receipts, records=records))
    return streams


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('source_checkout', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    global need, checksum, audit, verify_city, verify_garrison, garrison_accounts, compare_natural, verified_save_content
    sys.path[:0] = [str(args.archive/'summary/sources'), str(args.source_checkout/'source')]
    from verify_v306 import need, checksum, audit, verify_city, verify_garrison, garrison_accounts, compare_natural
    from remake.campaign import verified_save_content
    original = verify_inputs(args.archive,args.source_checkout)
    proto = args.archive/'summary/checks/frozen-protocol.json'
    need(checksum(proto)==PROTOCOL, 'unexpected V306 protocol')
    rules = json.loads(proto.read_bytes())
    args.out.mkdir(parents=True,exist_ok=True)
    data_files = defaultdict(list)
    notes = dict(archive=ARCHIVE, protocol=PROTOCOL, source_tree=ENGINE_SOURCE, game_tree=ENGINE_GAME,
                 source_archive_manifest=original, cities={}, activity=[], anchors={})
    for pair in ('N1','N2','N3'):
        cases = [args.archive/'raw'/f'{pair}-{arm}' for arm in ('off','on')]
        arms = [audit(case,rules['cases'][pair],arm,PROTOCOL) for case,arm in zip(cases,('off','on'),strict=True)]
        if pair=='N1':
            twin = mode_proof(cases,arms)
            continue
        if pair=='N2':
            actual = mode_proof(cases,arms)
            matched = []
            for mode, one, two in zip(('off','on'),twin,actual,strict=True):
                need(all(one[key]==two[key] for key in ('edges','receipts','records')),
                     ('N1/N2 gameplay evidence',mode))
                # Route-safety open episode registration is itself mode-specific.
                matched.append(dict(arm=mode, commands=len(one['receipts']), relevant_records=len(one['records']),
                    n1_terminal_route_episodes=sorted(one['metadata'][1]['route_safety']['episodes']),
                    n2_terminal_route_episodes=sorted(two['metadata'][1]['route_safety']['episodes'])))
            notes['N1_mode_equivalence'] = dict(seed=2026, matched=matched, independent_seed=False,
                reproduced=False, modes=['safety','full'], excluded_mode_metadata=['route_safety_mode','route_safety'],
                excluded_record_columns=['sequence','mode'], matching='all RNG and clocks, normalized save boundaries, selected exact ordered business ledgers')
            del twin
        activity, differences, tasks, battles, sorties, unassigned = compare_tasks(pair,*arms)
        notes['activity'].append(differences)
        for label, rows in zip(('activity-decomposition','departure-tasks','battle-identities',
                                'sortie-identities','ambiguous-movement'),(activity,tasks,battles,sorties,unassigned),strict=True):
            data_files[label].extend(rows)
        for case, arm in zip(cases,arms,strict=True):
            for city in (('fufeng','yiyang') if pair=='N2' else ('jiameng',)):
                ledger, meals, windows, totals = city_accounts(case,arm,city)
                notes['cities'][case.name+'/'+city] = totals
                for label, rows in zip(('city-ledger','city-meals','city-windows'),(ledger,meals,windows),strict=True):
                    data_files[label].extend(rows)
            if pair=='N3':
                spans,inputs=stall_rows(case.name,arm)
                data_files['stall-spans'].extend(spans)
                data_files['stall-daily-inputs'].extend(inputs)
            if case.name in ('N2-on','N3-on'):
                sequence = 86004 if pair=='N2' else 89699
                rations = [r for r in arm['meals'] if r['raw']['after_legacy_sequence']==sequence
                           and r['unit_kind']=='march' and r['refill'] and r['refill']['actual_received_grain']]
                need(len(rations)==1,(case,'causal pickup receipt'))
                anchor = notes['anchors'][case.name] = meal_inputs(rations[0])
                posting = next(row for row in arm['legacy'][anchor['commit']] if row['sequence']==sequence)
                need(posting['city']==anchor['city'] and -posting['delta']==anchor['refill']['actual_received_grain']
                     and posting['event_tick']==anchor['tick'], (case,'causal debit unlinked'))
    with (args.archive/'summary/data/natural-pairs.csv').open(newline='') as stream:
        frozen={(r['pair'],r['measurement']):(int(r['off']),int(r['on'])) for r in csv.DictReader(stream)}
    for pair in ('N2','N3'):
        for col in ('off','on'):
            i = ('off','on').index(col)
            for metric in METRICS:
                if metric=='ai_sorties':
                    continue
                actual=sum(row[col] for row in data_files['activity-decomposition']
                           if row['pair']==pair and row['metric']==metric)
                need(actual==frozen[(pair,metric)][i], (pair,col,metric,actual))
    for label,rows in data_files.items():
        csv_file(args.out,label+'.csv',rows)
    json_file(args.out,'original-analysis.json',notes)
    print('Verified sealed V306 inputs, city openings to terminals, all six raw arms, task totals and N3 stalls.')


if __name__=='__main__':
    main()
