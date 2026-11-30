"""Offline task anchor and interpretation of sealed N3 observations."""
from collections import Counter

from v3071_inputs import require, rows, read


OWNER = 'liu_zhang'
FOCUS = frozenset(('bajun', 'wuling'))
MEMBER = 'clerk-000260'
FRONT = frozenset(('bajun', 'fuling', 'badong', 'yidu', 'wuling'))


def window_rows(original, case, arm, name='events'):
    return rows(original / f'raw/local/{case}/{arm}/{name}.jsonl.gz')


def unique(values, label):
    found = list(values)
    require(len(found) == 1, (label, len(found)))
    return found[0]


def task_matches(event, anchor):
    return (event.get('owner') == OWNER and event.get('source') == anchor['from']
            and event.get('original_target') == anchor['to']
            and event.get('departure_turn') == anchor['command']
            and [p['id'] for p in event.get('people', ())] == [anchor['member']])


def anchor_trace(original, config):
    anchor = config['n3']['anchor']
    evidence = {}
    for arm in ('P', 'D'):
        events = window_rows(original, 'N3', arm)
        created = [r for r in events if r['kind'] == 'road_march_transition'
                   and r['action'] == 'departed' and task_matches(r, anchor)]
        kind = 'transfer' if arm == 'P' else 'study_officer'
        orders = [r for r in events if r['kind'] == 'book_spend' and r['owner'] == OWNER
                  and r['commit'] == anchor['command']]
        order = unique((r for r in orders if r['ordinal'] == anchor['book_ordinal']), ('N3', arm, 'order'))
        require((order['city'], order['action'], order['before'], order['after'])
                == (anchor['from'], kind, 7, 6), ('N3 book anchor', order))
        point = created[0]['sequence'] if created else order['sequence']
        bounds = original / f'raw/local/N3/{arm}'
        initial = read(bounds / 'opening-assets.json')
        timeline = []
        for r in events:
            if r['sequence'] > point:
                break
            event = r['kind']
            if event == 'warehouse_posting' and r['city'] in FRONT:
                timeline.append(r)
            elif event == 'book_spend' and r['owner'] == OWNER:
                timeline.append(r)
            elif event == 'road_march_transition' and (r.get('city') in FRONT
                    or r.get('source') in FOCUS or r.get('target') in FOCUS
                    or any(p['id'] == MEMBER for p in r.get('people', ()))):
                timeline.append(r)
            elif event.startswith(('convoy_', 'road_convoy_', 'staging_')) and (
                    any(r.get(key) in FRONT for key in ('city', 'source', 'target', 'node')
                        if isinstance(r.get(key), str)) or MEMBER in r.get('officers', ())):
                timeline.append(r)
        evidence[arm] = dict(order=order, opening_city_balances={key: initial['walls'][key] for key in sorted(FRONT)},
                             opening_member=initial['people'][MEMBER], before_action_timeline=timeline,
                             earlier_bajun_orders=[r for r in orders if r['city'] == 'bajun' and r['sequence'] < order['sequence']],
                             matching_departures=created, notes_on_absent_data=[
                                 'The command boundary asset list is not a complete AI input.',
                                 'The legacy stream did not record intermediate plans, candidate filters or all reservations.',
                             ])
        if arm == 'D':
            require(not created, 'N3 original task exists in D')
            continue
        row = unique(created, 'N3 original P task')
        require((row['tick'], row['unit_id'], row['bag'], row['path'], row['people'][0]['troops']) ==
                (anchor['tick'], anchor['p_army'], anchor['grain'], anchor['path'], anchor['troops']), row)
        mission = unique((r for r in events if r['kind'] == 'v307_created_kind'
                          and r['owner'] == OWNER and r['unit_id'] == row['unit_id']), 'P original kind')
        require(mission['mission_kind'] == anchor['kind'], mission)
        physical = unique((r for r in events if r['kind'] == 'unit_meal_settled'
                           and r['unit_id'] == row['unit_id'] and r['owner'] == OWNER
                           and r.get('reached_route_endpoint') and r['tick'] == anchor['physical_tick']),
                          'P original physical arrival')
        delivery = unique((r for r in events if r['kind'] == 'road_march_transition'
                           and r['unit_id'] == row['unit_id'] and r['owner'] == OWNER
                           and r['action'] == 'city_received' and r['city'] == anchor['to']),
                          'P original legal receipt')
        require(delivery['tick'] == anchor['received_tick'] and row['sequence'] < physical['sequence'] <
                delivery['sequence'], 'Original task ordering')
        evidence[arm].update(mission=mission, physical=physical, delivery=delivery)
    return dict(status='passed', anchor=anchor, evidence=evidence,
                offline_limit='Original AI entrance, filters and caches were not recorded. Diagnosis is required.')


def sealed_summary(records):
    """Expose actual executed gates and calls without inventing unevaluated results."""
    phases = Counter((r['function'], r['event']) for r in records)
    return dict(counts=[dict(function=fn, event=event, count=n)
                        for (fn, event), n in sorted(phases.items())],
                decisions=[r for r in records
                           if r['function'] in (
                               'strategic_ai.reinforce', 'strategic_ai.army', 'strategic_ai.depart',
                               'strategic_ai.provisioned', 'strategic_ai.safe', 'travel._queue_march'
                           ) and (r['event'] == 'return' or r.get('line') in (775, 778, 843, 846, 853))])


def bounded_branches(arm, traces, upstream):
    """Report actual calls, and keep the caller's unrecorded gate distinct."""
    def focus(row):
        city = row['values'].get('city', row['values'].get('source'))
        return isinstance(city, dict) and city.get('city') == 'bajun'

    reinforce = unique((r for r in traces if r['function'] == 'strategic_ai.reinforce' and r['event'] == 'call'
                        and focus(r)), (arm, 'actual strategic reinforcement'))
    call = [r for r in traces if r['call'] == reinforce['call']]
    strategic = unique((r for r in call if r['event'] == 'return'), (arm, 'strategic reinforcement result'))
    gate = unique((r for r in call if r['event'] == 'line' and r['line'] == 793
                   and r['values'].get('target', {}).get('city') == 'wuling'), (arm, 'target excluded'))
    personnel = unique((r for r in traces if r['function'] == 'strategic_ai.army' and r['event'] == 'return'
                        and r['values'].get('transfer') is True and focus(r)), (arm, 'actual transfer personnel'))
    require(strategic['result'] is False and MEMBER in personnel['result'], ('false fallback premise', arm))
    parent = [r for r in traces if r['function'] == 'domestic.finish_faction_turn']
    begin = unique((r for r in parent if r['event'] == 'call'), ('domestic phase', arm))
    end = unique((r for r in parent if r['event'] == 'return'), ('end domestic phase', arm))
    orders = [r for r in traces if r['function'] == 'command_books.spend' and r['event'] == 'call'
              and begin['trace_sequence'] < r['trace_sequence'] < end['trace_sequence'] and focus(r)]
    ordinal = upstream['order']['ordinal']
    actual = unique((r for r in orders if r['world']['books']['used'] == ordinal - 1), ('exact book ordinal', arm))
    require(actual['values']['kind'] == upstream['order']['action']
            and 7 == actual['world']['books']['total'] - actual['world']['books']['used'], ('actual book input', arm))
    departures = [r for r in traces if r['function'] == 'travel._queue_march' and focus(r)
                  and begin['trace_sequence'] < r['trace_sequence'] < end['trace_sequence']]
    if arm == 'P':
        queuing = unique((r for r in departures if r['event'] == 'call'), 'P actual transfer queue')
        delivered = unique((r for r in departures if r['event'] == 'return'), 'P transfer queue finished')
        require(queuing['values']['ids'] == [MEMBER] and delivered['values']['quote']['path'] == upstream['physical']['route'],
                'P actual departure path changed')
        quote = delivered['values']['quote']
        formal = dict(status='executed', queued=queuing, finished=delivered,
                      route_days=quote['days'], route_ids=[r['id'] for r in quote['routes']])
    else:
        require(not departures, 'D had an actual domestic Bajun march queue')
        formal = dict(status='not_called', route_quote='not_observed', reason='The logistics preview and fallback '
                      'live inside a downstream module outside the frozen sidecar scope.')
    return dict(status='partial', strategic=dict(reinforce_entry=reinforce, actual_members=personnel,
                rejection_line=gate['line'], rejection_sequence=gate['trace_sequence'],
                objective=gate['values']['plan']['target'], chronic=gate['values']['chronic'],
                frontier=[r['city'] for r in gate['values']['frontier']], result=strategic['result'],
                wuling_capacity_supply_and_safety='not_called_after_target_filter'),
                domestic=dict(begin=begin, end=end, book=actual, formal= formal))
