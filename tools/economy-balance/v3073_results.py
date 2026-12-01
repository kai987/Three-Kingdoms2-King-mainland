"""Read sealed V3073 outputs and verify live branches against the ordered ledgers."""
from collections import Counter
import gzip
import json
from copy import deepcopy

import common  # Resolve the same source tree as the historical runner.
from remake.campaign import digest, verified_save_content
from v3072_evidence import OriginalArm, compare_command, frozen_member, gzip_rows, spans
from v3073_protocol import file_identity, read, require
from v3073_trace import AUTO, DANGEROUS, ELIGIBLE, PRESENT, PREVIEW, RATIONS, SAFE, TRANSFER

FIELD = 'domestic_transfer_rules_version'
STREAMS = ('events', 'actual-meals')
COMMAND_FILES = ('actual-receipt.json', 'state.save.json.gz', 'coverage.json', 'sidecar.jsonl.gz',
                 'eligibility.json', 'execution-files.json', 'events.jsonl.gz', 'actual-meals.jsonl.gz')


def original_d(inputs):
    previous = inputs['previous_archive']
    original = OriginalArm(inputs, {'history': {'arms': ['D']}}, 'D')
    for command in range(65, 69):
        prefix = f'raw/D/attempt-1/{command}/'
        receipt = json.loads(frozen_member(previous, prefix+'actual-receipt.json'))
        require((receipt['case'], receipt['arm'], receipt['command']) == ('N3', 'D', command)
                and receipt['actual'] == original.receipts[command], ('Old D receipt identity', command))
        for label in STREAMS:
            raw = frozen_member(previous, prefix + label + '.jsonl.gz')
            require(gzip_rows(raw) == original.window(label, command), ('Old D mirror differs', command, label))
    return original


def comparable(world):
    value = deepcopy(world)
    value['extension'].pop(FIELD, None)
    return digest(value)


def ordered(rows, command, key):
    require(bool(rows) and all(type(row[key]) is int and row['commit'] == command for row in rows),
            ('Empty or misidentified stream', command, key))
    if key == 'sequence':
        require([row[key] for row in rows] == list(range(rows[0][key], rows[0][key]+len(rows))),
                ('Unordered events', command))
    else:
        require(all(a[key] <= b[key] for a, b in zip(rows, rows[1:])), ('Unordered meals', command))
    return rows


def checked_entries(rows, coverage, events):
    """Reject incomplete call/marker records before interpreting a negative edge."""
    counts = coverage['eligibility_counts']
    labels = set(coverage['eligibility_registered'])
    require({AUTO, PREVIEW, TRANSFER, PRESENT, SAFE, ELIGIBLE, RATIONS, DANGEROUS} <= labels,
            'Incomplete global observer inventory')
    for name in labels:
        require(counts.get(name+':entered', 0) == counts.get(name+':normal', 0)
                and not counts.get(name+':exception'), ('unmatched global return', name))
    require(counts.get(AUTO+':entered', 0) == len(rows) and
            counts.get(PREVIEW+':entered', 0) == sum(len(row['preview']) for row in rows) and
            counts.get(TRANSFER+':entered', 0) == sum(len(row['transfers']) for row in rows),
            'Global call coverage mismatch')
    expected = tuple(coverage[key] for key in ('case','arm','command'))
    previous_anchor = events[0]['sequence'] - 1
    result = []
    for ordinal, row in enumerate(rows, 1):
        require(tuple(row[key] for key in ('case','arm','command')) == expected and row['ordinal'] == ordinal
                and previous_anchor <= row['entry_anchor'] <= row['result']['anchor'] <= events[-1]['sequence']
                and len(row['preview']) <= 1 and row['result']['outcome'] == 'normal',
                ('Global call identity/order', row))
        previous_anchor = row['result']['anchor']
        if 'candidate' not in row:
            continue
        candidate = row['candidate']
        require(not row['non_grain'] and len(row['preview']) == 1
                and row['preview'][0]['reason'] == 'already_dispatched'
                and row['preview'][0]['anchor'] <= candidate['anchor'] <= row['result']['anchor'],
                ('Entry without the actual ordinary blocker', row))
        floor_ok = all(live >= floor for live, floor in candidate['floors'].values())
        require(set(candidate['floors']) == {'gold','grain','reserves'} and
                floor_ok == ('passed_floors' in candidate) == bool(row['transfers'])
                and len(row['transfers']) <= 1, ('Resource floor evidence', row))
        old, new = candidate['before'], candidate['after']
        if not row['result']['value']:
            require(old == new, ('Rejection changed resources or occupancy', row))
            if not floor_ok:
                reason = 'resource_floor'
            else:
                transfer, = row['transfers']
                marks = transfer['marks']
                calculates = transfer['calculations']
                if 'slots' not in marks:
                    reason = 'invalid_target' if 'target' in marks else 'transfer_preconditions'
                elif marks['slots']['slots'] == 0:
                    require(set(marks) == {'target','inbound','slots'} and
                            [item['function'] for item in calculates] == [PRESENT], ('Zero slot follow-up', row))
                    reason = 'no_slots'
                elif not any(item['function'] == SAFE and item['value'] for item in calculates):
                    reason = 'no_safe_route'
                elif any(item['function'] == DANGEROUS and item['value'] for item in calculates):
                    reason = 'route_risk'
                elif 'risk' in marks and 'crew' not in marks:
                    reason = 'no_travel_quote'
                else:
                    reason = 'rations' if any(item['function'] == RATIONS for item in calculates) else 'no_eligible'
                require(transfer['result']['value'] is False and 'created' not in transfer,
                        ('Rejected transfer left a column', row))
            result.append(dict(row, decision=reason, route_not_evaluated=reason in
                               ('resource_floor','invalid_target','transfer_preconditions','no_slots'),
                               transfer_observation='not_called' if not floor_ok else 'observed'))
            continue

        transfer, = row['transfers']
        created = transfer['created']
        present, = [item for item in transfer['calculations'] if item['function'] == PRESENT]
        slots = transfer['marks']['slots']
        require(transfer['result']['value'] is True and created['kind'] == 'transfer'
                and (created['source'], created['owner']) == (row['city'], row['owner'])
                and len(set(created['officers'])) == len(created['officers'])
                and len(created['officers']) <= slots['slots']
                and set(created['officers']).isdisjoint(present['absent_from_source'])
                and present['value'] - len(created['officers']) >= slots['reserve_officers']
                and new['orders'] - old['orders'] == 1 and old['grain'] - new['grain'] == created['loaded']
                and new['march_counter'] == old['march_counter'] + 1 == created['id']
                and all(new[key] == old[key] for key in ('gold','reserves','dispatch_mark','convoy_count','roster')),
                ('Creation changed an unrelated resource or overbooked a shared officer', row))
        window = [value for value in events if candidate['anchor'] < value['sequence'] <= row['result']['anchor']]
        spends = [value for value in window if value['kind'] == 'book_spend' and value['city'] == row['city']
                  and value['owner'] == row['owner'] and value['action'] == 'transfer']
        postings = [value for value in window if value['kind'] == 'warehouse_posting'
                    and value['city'] == row['city'] and value['resource'] == 'grain'
                    and value['site'] == 'travel._queue_march']
        roads = [value for value in window if value['kind'] == 'road_march_transition'
                 and value['action'] == 'departed' and value['unit_id'] == created['id']]
        missions = [value for value in window if value['kind'] == 'v307_created_kind'
                    and value['unit_id'] == created['id']]
        require((len(spends),len(postings),len(roads),len(missions)) == (1,1,1,1),
                ('Missing exact creation postings', row, window))
        book, grain, road, mission = (values[0] for values in (spends,postings,roads,missions))
        require(book['amount'] == 1 and grain['delta'] == -created['loaded']
                and {str(member['id']):member['troops'] for member in road['people']} == created['departure_troops']
                and (road['source'], road['target'], road['tick'], road['path'], road['bag']) ==
                    (created['source'],created['target'],created['tick'],created['path'],created['loaded'])
                and mission['mission_kind'] == 'transfer'
                and book['sequence'] < grain['sequence'] < road['sequence'] < mission['sequence'],
                ('Creation postings disagree with formal queue', row, window))
        result.append(dict(row, decision='created', transfer_observation='observed', posting=book,
                           warehouse=grain, departure=road, mission=mission))
    return result


def validate_files(folder, entries):
    require(entries and all((folder / name).is_file() and file_identity(folder / name) == expected
                            for name, expected in entries.items()), ('Missing or changed sealed evidence', str(folder)))


def read_command(path, arm, command, producer):
    seal = read(path / 'seal.json')
    require((seal['case'],seal['arm'],seal['command'],seal['producer']) == ('N3',arm,command,producer)
            and set(seal['files']) == set(COMMAND_FILES), ('Wrong command seal', str(path)))
    validate_files(path, seal['files'])
    receipt = read(path / 'actual-receipt.json')
    coverage = read(path / 'coverage.json')
    for record in (receipt, coverage):
        require(tuple(record[key] for key in ('case','arm','command')) == ('N3',arm,command), 'Wrong receipt arm')
    require(receipt['producer'] == producer, 'Wrong receipt producer')
    spans(gzip_rows((path / 'sidecar.jsonl.gz').read_bytes()), coverage)
    envelope = json.loads(gzip.decompress((path / 'state.save.json.gz').read_bytes()))
    world = verified_save_content(envelope)['state']
    stored = world['extension'].get(FIELD)
    require((arm == 'T' and stored == 3073 or arm == 'D0' and FIELD not in world['extension'])
            and receipt['actual']['state'] == digest(world)
            and receipt['actual']['rng'] == world['rng'] and receipt['save_checksum'] == envelope['checksum']
            and receipt['comparable_state'] == comparable(world)
            and receipt['actual']['turn'] == world['turn'] == command+1
            and receipt['actual']['index'] == command and receipt['actual']['action'] == 'observe_turn'
            and receipt['after_revision'] == receipt['before_revision']+1, ('Invalid state evidence', path))
    streams = {key: gzip_rows((path / (key+'.jsonl.gz')).read_bytes()) for key in STREAMS}
    ordered(streams['events'], command, 'sequence')
    require(streams['actual-meals'] and all(row['commit'] == command for row in streams['actual-meals'])
            and len(streams['actual-meals']) == receipt['actual']['diagnostic_rows'], ('Incomplete meals', path))
    rows = read(path / 'eligibility.json')
    return dict(receipt=receipt, world=world, streams=streams, calls=rows,
                candidates=checked_entries(rows, coverage, streams['events']))


def checked_arm(root, original, arm, commands, ledger):
    selected = [row for row in ledger if row['arm'] == arm and row['phase'] == 'completed']
    require(len(selected) == 1, ('No single completed actual arm', arm))
    chosen = selected[0]
    attempt = chosen['attempt']
    producer = chosen['producer']
    invocation = chosen['invocation']
    receipts = [row for row in ledger if row['invocation'] == invocation]
    require(len({row['producer'] for row in receipts}) == 1 and
            len({row['attempt'] for row in receipts}) <= 2, ('Mixed producers or attempts', invocation))
    for phase in ('entered','committed','sealed'):
        require([row['command'] for row in receipts if row['phase'] == phase] == commands, ('Incomplete arm ledger', phase, arm))
    require(not any(row['phase'] in ('failed','rolled_back') for row in receipts), ('Failed arm', arm))
    folder = root / 'raw' / arm / f'attempt-{attempt}'
    opening = read(folder / 'opening.json')
    require((opening['case'],opening['arm'],opening['turn'],opening['revision']) == ('N3',arm,65,1)
            and set(opening['files']) == {'original.save.json.gz','loaded.save.json.gz'}, 'Wrong opening receipt')
    validate_files(folder, opening['files'])
    require((folder/'original.save.json.gz').read_bytes() == original.member('opening.save.json.gz'),
            'Original opening bytes differ')
    entered = json.loads(gzip.decompress((folder/'loaded.save.json.gz').read_bytes()))
    before = verified_save_content(entered)['state']
    exact = comparable(before) == opening['comparable_state'] == original.opening['world']
    require(exact and digest(before) == opening['world'] and entered['checksum'] == opening['loaded_checksum']
            and (arm == 'T' and before['extension'].get(FIELD) == 3073 or
                 arm == 'D0' and entered == original.envelope), 'Opening field or full state mismatch')
    output = {}
    seals = {row['command']:row for row in receipts if row['phase'] == 'sealed'}
    previous = None
    for command in commands:
        path = folder / str(command)
        require(seals[command]['seal'] == file_identity(path / 'seal.json'), ('Ledger does not identify seal', arm, command))
        row = read_command(path, arm, command, producer)
        if previous is not None:
            require(row['streams']['events'][0]['sequence'] == previous+1, ('Broken event continuity', arm, command))
        previous = row['streams']['events'][-1]['sequence']
        if arm == 'D0':
            require(not row['candidates'], ('Off arm entered the new branch', command))
            equal = compare_command(path, original, command, row['receipt']['actual'])
            require(equal['status'] == 'passed', ('Off-arm divergence', command))
            row['equivalence'] = equal
        output[command] = row
    return dict(attempt=attempt, producer=producer, opening=opening, commands=output)


def differences(left, right):
    for index in range(max(len(left),len(right))):
        control = left[index] if index < len(left) else None
        trial = right[index] if index < len(right) else None
        if control != trial:
            return dict(index=index, control=control, trial=trial)
    return None


def coordinate(row):
    return {key: row[key] for key in ('command','turn','phase','owner','city','ordinal','decision','parent')}


def evaluate(off, trial, anchor):
    require(off['producer'] == trial['producer'], 'Historical arms used different producer commits')
    require(off['opening']['comparable_state'] == trial['opening']['comparable_state']
            and off['opening']['revision'] == trial['opening']['revision'], 'The trial has a different opening')
    all_candidates, first_difference, created = [], None, []
    commands = []
    for command, row in trial['commands'].items():
        other = off['commands'][command]
        candidates = row['candidates']
        all_candidates.extend(candidates)
        new = [entry for entry in candidates if entry['decision'] == 'created']
        created.extend(new)
        state_equal = row['receipt']['comparable_state'] == other['receipt']['comparable_state']
        rng_equal = row['receipt']['actual']['rng'] == other['receipt']['actual']['rng']
        streams = {key: differences(other['streams'][key], row['streams'][key]) for key in STREAMS}
        if first_difference is None and (not state_equal or not rng_equal or any(streams.values())):
            require(new and streams['events'] and streams['events']['trial'], ('Unexplained first difference', command, streams))
            first = new[0]
            require(first['candidate']['anchor'] < streams['events']['trial']['sequence'] <= first['mission']['sequence'],
                    ('First event change outside the first candidate transaction', command, streams['events']))
            first_difference = dict(command=command, state_equal=state_equal, rng_equal=rng_equal,
                                    streams=streams, from_creation=coordinate(first))
        commands.append(dict(command=command, state_equal=state_equal, rng_equal=rng_equal,
                             streams_equal={key: val is None for key,val in streams.items()},
                             entries=len(candidates), creations=len(new)))
    if first_difference is None:
        require(not created, 'Created task produced no actual business difference')
    terminal = trial['commands'][68]['world']
    observed = []
    for command, row in trial['commands'].items():
        events = row['streams']['events']
        for entry in events:
            if (entry['kind'], entry.get('action'), entry.get('owner'), entry.get('source'), entry.get('target')) != (
                    'road_march_transition','departed',anchor['owner'],anchor['from'],anchor['to']):
                continue
            kind = [event for event in events if event['kind'] == 'v307_created_kind'
                    and event['unit_id'] == entry['unit_id'] and event['sequence'] > entry['sequence']]
            require(len(kind)==1, ('Unresolved formal mission', entry))
            if kind[0]['mission_kind'] != anchor['kind']:
                continue
            exact = (command, entry['tick'], [person['id'] for person in entry['people']]) == (
                anchor['command'], anchor['tick'], [anchor['member']])
            unit = next((value for value in terminal['extension']['travel']['marches'] if value['id'] == entry['unit_id']), None)
            lifecycle = [value for report in trial['commands'].values() for value in report['streams']['events']
                         if value['kind'] == 'road_march_transition' and value['unit_id'] == entry['unit_id']
                         and (value['commit'],value['sequence']) >= (command,entry['sequence'])]
            observed.append(dict(exact_identity=exact, departure=entry, mission=kind[0], lifecycle=lifecycle,
                                 terminal=unit, reception_observed=any(value['action']=='city_received' for value in lifecycle)))
    target = ('created' if any(row['exact_identity'] for row in observed) else
              'changed_identity' if observed else 'not_created')
    bajun = [{key: row[key] for key in ('ordinal','owner','city','parent','preview','transfers','result')} |
             ({'candidate':row['candidate']} if 'candidate' in row else {})
             for row in trial['commands'][68]['calls'] if row['city'] == anchor['from'] and row['owner'] == anchor['owner']]
    return dict(controls=commands, decisions=dict(Counter(row['decision'] for row in all_candidates)),
                first_entry=coordinate(all_candidates[0]) if all_candidates else None,
                first_creation=coordinate(created[0]) if created else None, first_difference=first_difference,
                original_task=dict(state=target, observed=observed, bajun_command_68=bajun),
                candidate_entries=all_candidates)
