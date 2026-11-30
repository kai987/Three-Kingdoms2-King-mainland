"""Independently verify the sealed actuals and resolve the bounded V3072 branches."""
from argparse import ArgumentParser
import csv
import json
from pathlib import Path

from v3071_inputs import git, read, require, rows
from v3072_evidence import (OriginalArm, advancement_counts, child_spans, compare_command, config, edge_status,
    byte_identity, file_identity, frozen_member, gzip_rows, shared_directory, spans, write_json)

OWNER, CITY, FRONT, DEPOT = 'liu_zhang', 'bajun', 'wuling', 'jiameng'
BOOK = 'remake.command_books.can_spend'
TRANSFER = 'remake.logistics._auto_transfer_city'
QUEUE = 'remake.travel.TravelCampaign._queue_march'
BLOCKER = 'remake.transport_capacity.dispatch_blocker'
OPTIONS = 'remake.regional_procurement.Planner.options'


def single(values, label):
    values = list(values)
    require(len(values) == 1, (label, len(values)))
    return values[0]


def only(index, function):
    return single((r for r in index.values() if r['call']['function'] == 'remake.' + function), function)


def selected(index, parent, function, line=None):
    return single((r for r in child_spans(index, parent, function)
                  if line is None or r['call']['caller']['line'] == line), (function, line))


def mark(span, line):
    return single((row for row in span['lines'] if row['line'] == line), line)


def returned(span):
    require(span['returned']['outcome'] == 'normal', span['returned'])
    return span['returned']['value']


def event(events, category, **fields):
    return single((row for row in events if row['kind'] == category and
                   all(row.get(key) == value for key, value in fields.items())), (category, fields))


def position(row):
    return {key: row[key] for key in ('case', 'arm', 'command', 'sequence', 'legacy_anchor', 'function',
                                      'call_id', 'parent', 'line', 'caller')}


def receipt_marker(row):
    return row['raw']['cities'][CITY]['logistic']['last_dispatch_turn']


def point(span):
    return dict(enter=position(span['call']), exit=position(span['returned']), result=returned(span))


def loaded(root, protocol, inputs):
    ledger = rows(root/'advancement.jsonl')
    counts = advancement_counts(ledger)
    for kind, limit in (('entered', 12), ('retried', 1)):
        require(counts.get(kind, 0) <= limit, ('Out-of-protocol advancement', counts))
    require(not any(r['phase'] == 'failed' and r.get('category') == 'equivalence' for r in ledger),
            'The command gate was closed by an equivalence failure')
    results, actual, indexes, coverage, inventories = {}, {}, {}, {}, {}
    for arm in protocol['history']['arms']:
        done = single((r for r in ledger if r['arm'] == arm and r['phase'] == 'completed'), arm)
        producer = done['producer']
        frozen = root/'producers'/producer/'freeze.json'
        engine = read(frozen)['engine']
        require(engine['commit'] == producer and all(engine[key] == value for key, value in protocol['engine'].items()
                if key != 'commit'), 'Recorded producer environment changed')
        original = OriginalArm(inputs, protocol, arm)
        directory = root/'raw'/arm/f"attempt-{done['attempt']}"
        attempt = read(directory/'attempt.json')
        require(attempt['freeze'] == file_identity(frozen) and attempt['producer'] == producer and
                attempt['invocation'] == done['invocation'] and attempt['status'] == 'passed', 'Attempt identity drift')
        require(attempt['opening'] == original.opening and done['observer_uninstalled'], 'Opening or hooks incomplete')
        proofs, events, graphs, records = [], {}, {}, {}
        for command in protocol['history']['commands']:
            folder = directory/str(command)
            ancestry = [r for r in ledger if (r['invocation'], r['command']) == (done['invocation'], command)
                        and r['phase'] in ('entered', 'committed', 'sealed', 'failed', 'rolled_back')]
            require([r['phase'] for r in ancestry] == ['entered', 'committed', 'sealed'], 'Unsealed actual')
            sealed = ancestry[-1]
            receipt = read(folder/'actual-receipt.json')
            require((receipt['case'], receipt['arm'], receipt['command']) == ('N3', arm, command), 'Wrong actual mate')
            proof = compare_command(folder, original, command, receipt['actual'])
            require(proof['status'] == 'passed' and proof == read(folder/'equivalence.json') and
                    sealed['equivalence'] == file_identity(folder/'equivalence.json'), 'Actual equivalence failed')
            trace_file = folder/'sidecar.jsonl.gz'
            require(sealed['sidecar'] == file_identity(trace_file), 'Actual sidecar changed')
            sidecar = gzip_rows(trace_file.read_bytes())
            records[command] = read(folder/'coverage.json')
            graphs[command] = spans(sidecar, records[command])
            events[command] = gzip_rows((folder/'events.jsonl.gz').read_bytes())
            require(sidecar[-1]['legacy_anchor'] <= events[command][-1]['sequence'], 'Anchor beyond actual stream')
            for path, identity in read(folder/'execution-files.json').items():
                key = (producer, path)
                if key not in inventories:
                    inventories[key] = byte_identity(git('show', f'{producer}:{path}'))
                require(inventories[key] == identity, ('Executed file is outside frozen producer', key))
            proofs.append(proof)
        results[arm], actual[arm], indexes[arm], coverage[arm] = proofs, events, graphs, records
    counts['executed_files_verified_against_producer'] = len(inventories)
    return counts, results, actual, indexes, coverage


def direct(arm, index, coverage, events):
    finish = only(index, 'domestic.finish_faction_turn')
    automatic = selected(index, finish, 'remake.domestic.run_automatic', 912)
    dispatch = selected(index, automatic, 'remake.logistics.auto_dispatch_city', 886)
    preview = selected(index, dispatch, 'remake.logistics.preview', 1202)
    blocker = selected(index, preview, BLOCKER, 717)
    book = selected(index, preview, BOOK, 715)
    tally = selected(index, blocker, 'remake.transport_capacity.dispatch_count', 109)
    limit = selected(index, blocker, 'remake.transport_capacity.dispatch_limit', 109)
    trade = selected(index, finish, 'remake.regional_market.automatic_trade', 928)
    reached = mark(automatic, 886)
    guard = mark(automatic, 885)
    transport_book = single((s for s in child_spans(index, automatic, BOOK)
        if s['call']['caller']['line'] == 885 and guard['sequence'] < s['call']['sequence'] < reached['sequence']),
        'actual Ba transport order check')
    require(returned(book) is True and returned(transport_book) is True and
            book['call']['raw'] == transport_book['call']['raw'] == {'total': 29, 'used': 22},
            'Transport book gate missing or different')
    require(finish['call']['params']['automatic'] is True and
            mark(finish, 911)['locals']['coordinated'] is False and
            dispatch['call']['params']['non_grain'] is False and not automatic['call']['params']['defer_transport'],
            'Direct domestic mode was not observed')
    prior = mark(automatic, 817)['locals']['row']['last_auto_turn']
    eligible = next(row['locals'] for row in automatic['lines'] if row['line'] == 826)
    require(prior == 67 and CITY in eligible['discretionary_cities'] and CITY in eligible['eligible'] and
            'transport' in eligible['policy']['task_order'] and returned(trade) is None and trade['returned']['line'] == 322, 'Wrong domestic task chain')
    common = dict(arm=arm, status='closed', finish=point(finish), automatic=point(automatic),
        appointments=next(row['locals']['post'] for row in automatic['lines'] if row['line']==809),
        eligible=eligible, last_auto_turn_before=prior, outer_book=point(transport_book), preview_book=point(book),
        book_snapshot=book['call']['raw'], transport_entry=point(dispatch), transport_quote=point(preview),
        blocker=point(blocker), dispatch_count=point(tally), dispatch_limit=point(limit),
        market_trade=point(trade), capacity_version=preview['call']['raw']['capacity_version'],
        coordination_version=preview['call']['raw']['coordination_version'],
        previous_dispatch_marker=receipt_marker(preview['call']))
    require(common['capacity_version'] is None and common['coordination_version'] is None and returned(limit)==1,
            'Not the frozen legacy dispatch rules')
    handling = mark(dispatch, 1203)
    require([handling['locals']['proposed'], handling['locals']['reason']] == returned(preview),
            'The caller must see the original preview return')
    common['preview_handling'] = position(handling)
    if arm == 'D':
        require(returned(preview) == [None, 'already_dispatched'] and returned(tally) == 1
                and returned(blocker) == 'already_dispatched' and returned(dispatch) is False, 'Unexpected D return')
        transfer = edge_status(index, coverage, dispatch, TRANSFER, skipped_markers=(1206,))
        active = edge_status(index, coverage, blocker, 'remake.transport_capacity.active_count', skipped_markers=(110,))
        require(transfer == active == 'not_called', 'D skip not established by the parent branch')
        require(not any(span['call']['function'] == QUEUE and span['call']['source'] == CITY
                        for span in index.values()), 'Unexpected D queue call')
        common.update(transfer=transfer, queue='not_called', active_count=active, active_limit='not_evaluated',
            later_preview_checks='not_evaluated', no_cargo_fallback='not_evaluated',
            branch=position(mark(dispatch, 1206)), fallback_source='scope and parent spans complete',
            clerk_260=preview['call']['raw']['people']['clerk-000260'])
    else:
        require(returned(preview) == [None, 'no_surplus'] and returned(tally) == 0
                and returned(blocker) is None and returned(dispatch) is True, 'Unexpected P return')
        active = selected(index, blocker, 'remake.transport_capacity.active_count', 111)
        cooldown = mark(preview, 742)
        before = cooldown['locals']['cargo']
        after = mark(preview, 744)['locals']['cargo']
        expiry = cooldown['raw']['cities'][CITY]['receipt_until']
        require(any(before.values()) and not any(after.values()) and expiry > cooldown['turn'], 'Actual cargo cooldown missing')
        mark(preview, 743)
        transfer = selected(index, dispatch, TRANSFER, 1205)
        queue = selected(index, transfer, QUEUE, 1497)
        candidates = [dict(coordinate=position(row), **row['locals']) for row in transfer['lines'] if row['line'] == 1493]
        gate = mark(transfer, 1485)['locals']
        params = queue['call']['params']
        cost = mark(queue, 397)['locals']['grain']
        official = returned(queue)
        order = event(events, 'book_spend', owner=OWNER, city=CITY, action='transfer')
        debit = event(events, 'warehouse_posting', owner=OWNER, city=CITY, site='travel._queue_march', delta=-cost)
        departure = event(events, 'road_march_transition', owner=OWNER, source=CITY, target=FRONT, action='departed')
        identity = event(events, 'v307_created_kind', owner=OWNER, unit_id=departure['unit_id'])
        queued = mark(queue, 411)['locals']['row']
        rations = selected(index, transfer, 'remake.logistics._rations', 1494)
        require(official is None and returned(transfer) is True and params['ids'] == ['clerk-000260'] and
                params['kind'] == identity['mission_kind'] == 'transfer' and params['target']['id'] == FRONT and
                queued['id'] == departure['unit_id'] == 170 and queued['quote']['path'] == departure['path']
                and departure['people'][0]['troops'] == 10000 and departure['people'][0]['id'] == params['ids'][0] and
                departure['tick'] == 670 and departure['bag'] == returned(rations) == cost == 1909 and
                (order['ordinal'], order['before'], order['after']) == (23, 7, 6) and
                order['sequence'] < debit['sequence'] < departure['sequence'] < identity['sequence'] <=
                queue['returned']['legacy_anchor'], 'P formal transfer cross-match')
        common.update(transfer=point(transfer), queue=point(queue), branch=position(mark(dispatch, 1205)),
            active_count=point(active), cooldown=dict(enter=position(cooldown), expiry=expiry, before=before, after=after),
            direct_quote='not_evaluated_after_empty_cargo', transfer_slots=gate, transfer_visits=candidates,
            transfer_rations=point(rations), legal_route=point(selected(index, transfer,
                    'remake.travel.TravelCampaign._travel_path', 1489)),
            dangerous=point(selected(index, transfer, 'remake.logistics._dangerous', 1490)),
            old_events=dict(book=order, debit=debit, departure=departure, mission=identity))
    return common


SOURCE_FILTERS = {159: 'target_or_source_filter', 165: 'source_demand', 176: 'market_stock_gold_or_capacity',
    182: 'entity_rejected', 186: 'source_policy', 201: 'no_directed_round_trip', 212: 'unsafe_ice',
    221: 'unsafe_ice', 225: 'too_late_or_already_covered', 230: 'source_rations', 239: 'route_or_destination_capacity',
    250: 'destination_market_full', 260: 'too_small_to_sell', 266: 'no_net_delivery'}
DECISIONS = {296: 'conflict_or_no_remaining', 298: 'local_market_preferred',
             302: 'late_ration_economy', 303: 'selected'}


def procurement(arm, index):
    priority = only(index, 'domestic.prioritize_grain')
    procure = selected(index, priority, 'remake.regional_market.procure', 769)
    options = child_spans(index, procure, OPTIONS)
    conflicts = child_spans(index, procure, 'remake.regional_market.conflicts')
    keys = mark(procure, 268)['locals']
    visits = []
    target_starts = [row for row in procure['lines'] if row['line'] == 289]
    require(len(target_starts) == len(options), 'Incomplete actual target iteration')
    for start, planner in zip(target_starts, options, strict=True):
        demand = start['locals']
        target = demand['key']
        quotes, rejects = returned(planner)
        require(planner['call']['params']['target']['id'] == target and
                planner['call']['params']['requested'] == demand['requested'], 'Options target or order mismatch')
        target_result = single((row for row in procure['lines'] if row['line'] == 308 and row['locals']['key'] == target),
                               ('Actual target completed', target))
        source_steps = [dict(at=position(r), **r['locals']) for r in planner['lines'] if
            (r['locals'].get('city') or {}).get('id')==CITY]
        require(any(r['line'] == 187 and r['locals']['city']['id'] == CITY for r in planner['lines']),
                'Ba source never proven eligible for this target')
        quote_visits = [r for r in procure['lines'] if r['line'] == 295 and r['locals']['q']['target'] == target]
        outcomes = [r for r in procure['lines']
                    if r['line'] in DECISIONS and (r['locals'].get('q') or {}).get('target') == target]
        require(len(quote_visits) == len(outcomes) <= len(quotes), 'Incomplete individual quote filters')
        adjudicated = []
        for i, (entered, result) in enumerate(zip(quote_visits, outcomes, strict=True)):
            quote = quotes[i]
            check = single((call for call in conflicts if entered['sequence'] < call['call']['sequence'] <
                            result['sequence']), ('conflict gate', target, i))
            require(entered['locals']['q'] == result['locals']['q'] == check['call']['params']['quote'] == quote,
                    ('Quote visitation was not a sorted prefix', target, i))
            adjudicated.append(dict(rank=i+1, quote=quote, actual_conflicts=returned(check),
                remaining=entered['locals']['remaining'], eta=entered['locals']['eta'], local=entered['locals']['local'],
                outcome=DECISIONS[result['line']], enter=position(entered), branch=position(result)))
        require(not quotes[len(quote_visits):] or adjudicated[-1]['outcome'] == 'selected', 'Missing unvisited quote reason')
        visits.append(dict(target=target, demand=demand, options=position(planner['call']), options_return=position(planner['returned']),
            sorted_quotes=quotes, rejection_totals=rejects, ba_source_steps=source_steps,
            rejected_sources=[dict(at=position(row), city=row['locals']['city']['id'],
                reason=row['locals'].get('reason', SOURCE_FILTERS[row['line']])) for row in planner['lines']
                if row['line'] in SOURCE_FILTERS and 'city' in row['locals']],
            entity_spans=[point(item) for item in child_spans(index, planner, 'remake.regional_procurement._entity')
                          if item['call']['source']==CITY],
            visited_quotes=adjudicated, unvisited_quote_ranks=list(range(len(quote_visits)+1, len(quotes)+1)),
            best=target_result['locals']['best']))
    start = child_spans(index, procure, 'remake.regional_market.start')
    return dict(arm=arm, status='closed', priority=point(priority), procurement=point(procure),
        owner_review=mark(procure, 271)['locals']['reviews'].get(OWNER), keys=keys,
        targets=visits, start=point(start[0]) if start else None,
        unvisited_targets=[key for key in keys['keys'] if key not in {item['target'] for item in visits}])


def purchase_chain(index, events, explanation, branch):
    start = only(index, 'regional_market.start')
    order = start['call']['params']['order']
    purchase = selected(index, start, 'remake.facilities._settle_grain_trade', 83)
    dispatch = selected(index, start, 'remake.logistics.dispatch', 98)
    marker = selected(index, dispatch, 'remake.transport_capacity.record_dispatch', 1134)
    order_receipt, convoy = returned(start), returned(dispatch)
    p_book = event(events, 'book_spend', owner=OWNER, city=CITY, action='trade_grain', ordinal=2)
    d_book = event(events, 'book_spend', owner=OWNER, city=CITY, action='dispatch_transport', ordinal=3)
    original = event(events, 'convoy_departure', owner=OWNER, source=CITY, target=DEPOT, id=92)
    departure = event(events, 'convoy_event', owner=OWNER, source=CITY, target=DEPOT, unit_id=92, event='transport_departed')
    postings = [row for row in events if row['kind']=='warehouse_posting' and row['owner']==OWNER and row['city']==CITY
                and p_book['sequence'] < row['sequence'] < departure['sequence']]
    amounts = [(row['resource'], row['delta']) for row in postings]
    ba = branch['previous_dispatch_marker']
    require(order['source'] == CITY and order['target'] == DEPOT and order['actor'] == 'clerk-000095' and
            explanation['targets'][0]['best'] == order and explanation['targets'][0]['visited_quotes'][0]['quote'] == order and
            order_receipt['status'] == 'dispatched' and order_receipt['convoy'] == convoy['id'] == departure['unit_id'] == 92 and
            (order_receipt['id'], original['officers'], original['escort_troops'], departure['clock']) ==
            (17, ['clerk-000095'], 10000, 670) and
            original['path'] == order['route'] and
            amounts == [('gold', -101), ('grain', 10069), ('grain', -10069), ('grain', -12146)] and
            purchase['call']['params']['grain'] == original['cargo']['grain'] == convoy['initial_cargo']['grain'] == 10069 and
            dispatch['call']['params']['emergency_grain'] == original['rations'] == convoy['journeys'][0]['supply']['loaded'] == 12146 and
            (p_book['before'], p_book['after'], d_book['before'], d_book['after']) == (28, 27, 27, 26) and
            receipt_marker(marker['call']) == 59 and receipt_marker(marker['returned']) == ba == 68 and
            marker['returned']['sequence'] < branch['dispatch_count']['enter']['sequence'] and
            branch['dispatch_count']['result'] == 1 and
            dispatch['returned']['raw']['people']['clerk-000095']['convoy'] == [92] and
            branch['clerk_260']['convoy'] == [], 'D legal posting or direct connection incomplete')
    return dict(status='closed', order=order_receipt, purchase=point(purchase), dispatch=point(dispatch),
        marker=point(marker), earlier_marker=59, written_marker=ba, later_preview_count=branch['dispatch_count'],
        books=[p_book, d_book], actual_postings=postings, actual_departure=departure, observed_departure=original,
        escort=dispatch['returned']['raw']['people']['clerk-000095'],
        later_read=branch['blocker'], grain_net=sum(delta for resource, delta in amounts if resource=='grain'))


def inherited(path, protocol, inputs):
    block = inputs['previous_archive']
    results = {}
    for name in ('n2-cargo-summary.json','n2-cargo-groups.csv','six-arm-comparison.json',
                 'terminal-credit-bridges.json','original-endpoint-accounts.json','n3-original-task.json'):
        data = frozen_member(block, 'summary/data/'+name)
        new = (path/name).read_bytes()
        if name == 'n3-original-task.json':
            prior, current = json.loads(data), json.loads(new)
            for arm in ('P','D'):
                prior['evidence'][arm].pop('diagnostic', None)
                prior['evidence'][arm].pop('decision', None)
            equal = prior == current
        elif name.endswith('.json'):
            equal = json.loads(data) == json.loads(new)
        else:
            equal = data == new
        require(equal, ('Offline inherited artifact changed', name))
        results[name] = dict(status='passed', current=file_identity(path/name), previous=block['members']['summary/data/'+name])
    heads = {path: git('rev-parse', 'HEAD:'+path).decode().strip() for path in ('source','game')}
    require(all(heads[key] == protocol['engine'][key] for key in heads), 'Production tree differs')
    return dict(status='passed', trees=heads, outputs=results,
                evaluator=inputs['original_archive']['members']['summary/sources/evaluate.py'],
                formatter=inputs['original_archive']['members']['summary/sources/v307_observation_format.py'])


def csv_rows(path, data, fields):
    with path.open('w', encoding='utf8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(data)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--raw-root', type=Path, default=shared_directory())
    parser.add_argument('--inherited', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    protocol, inputs = config()
    counts, checks, events, index, coverage = loaded(args.raw_root, protocol, inputs)
    arms = ('P','D')
    decisions = {a: direct(a,index[a][68],coverage[a][68],events[a][68]) for a in arms}
    offers = {a: procurement(a,index[a][68]) for a in arms}
    require(offers['P']['keys']['keys'] == ['xinggu','yiling'] and offers['P']['start'] is None and
            offers['D']['keys']['keys'] == [DEPOT,'xinggu','yiling'] and offers['D']['unvisited_targets'] == ['xinggu','yiling'],
            'Unexpected procurement itinerary')
    d_chain = purchase_chain(index['D'][68], events['D'][68], offers['D'], decisions['D'])
    old = inherited(args.inherited, protocol, inputs)
    args.output.mkdir(parents=True, exist_ok=False)
    for name, value in (('ordered-equivalence',checks),('execution-counts',counts),('domestic-branches',decisions),
                        ('procurement-candidates', offers), ('purchase-and-dispatch',d_chain),('inherited-offline',old)):
        write_json(args.output/(name+'.json'), value)
    csv_rows(args.output/'domestic-branches.csv', [dict(arm=arm, command=68, entry=data['transport_entry']['enter']['sequence'],
        preview_reason=data['transport_quote']['result'][1], last_dispatch_turn=data['previous_dispatch_marker'],
        actual_dispatch_count=data['dispatch_count']['result'], limit=data['dispatch_limit']['result'],
        branch_line=data['branch']['line'], transfer='observed' if isinstance(data['transfer'],dict) else data['transfer'],
        official_queue='observed' if isinstance(data['queue'],dict) else data['queue'])
        for arm,data in decisions.items()], ('arm','command','entry','preview_reason','last_dispatch_turn',
            'actual_dispatch_count','limit','branch_line','transfer','official_queue'))
    print('Eight actual commands compared. Direct branches and regional selection closed; earlier causation partial.')


if __name__ == '__main__':
    main()
