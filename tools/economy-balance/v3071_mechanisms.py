"""Offline proof of formal wait and return chains without changing effect thresholds."""
from collections import Counter

from v3071_inputs import canonical, require
from v3071_n3 import unique


def wait_quote(decision):
    relay = decision['relay']
    now = decision['tick']
    require(decision['decision'] == 'wait' and decision['journey_index'] == 0, 'not an original outbound wait')
    eligible = [row for row in decision['rescues'] if row['reason'] == 'eligible']
    quote = unique((row for row in eligible if row['convoy'] == decision['chosen_convoy']), 'unique selected convoy')
    require(quote is min(eligible, key=lambda r: (r['eta'], r['convoy'])), 'not the selected quote')
    div = relay['divisor']
    funds = relay['bag'] * div + relay['credit']
    startable = max(0, (relay['units'] * relay['weight'] - funds + div - 1) // div)
    require(0 <= relay['allowance'] < startable == relay['basic'], 'no actual relay constraint')
    require([i for i, _ in relay['tail']] == list(range(now - 9, now + 1))
            and not any(day[2] for _, day in relay['tail']), 'no ten-day immobility')
    require(quote['eta'] == max(now + 1, now + quote['conservative_days'])
            and now < quote['eta'] <= min(now + 10, quote['deadline']), 'invalid forecast timing')
    wait = relay['units'] * quote['wait_weight']
    require(quote['wait_cost'] == wait and quote['funds_at_meeting'] == funds - wait >= 0,
            'unfunded preceding army meals')
    net = max(0, min(quote['required'], quote['maximum'] - max(0, quote['escort_protection'] - quote['escort_bag'])))
    require(quote['net'] == net > 0 and funds - wait + net * div >= relay['units'] * quote['next_weight'],
            'unfunded projected departure after the handoff')
    return quote


def unfed(meal):
    return (meal['missing_grain'] or meal['unserved_scaled'] or meal['hunger_day']
            or meal['paid_grain'] != meal['required_grain'])


def is_original_meal(meal, decision, route):
    return (meal['owner'], meal['unit_id'], meal['unit_kind'], meal['unit_status'], meal['route']) == (
        decision['owner'], decision['unit_id'], 'march', 'outbound', route
    ) and not meal['retreat_requested']


def validate_wait(decision, handoff, posting, convoy, before, after, *, route, movement, army_receipt):
    """Shared validation of already joined actual records and their frozen quote."""
    quote = wait_quote(decision)
    ident = decision['unit_id']
    city = decision['city']
    when = handoff['tick']
    require(decision['tick'] < when <= quote['deadline'], 'handoff outside original obligation')
    require(handoff['convoy'] == quote['convoy'] and handoff['army'] == ident and handoff['city'] == city,
            'wrong relief object')
    require((convoy['owner'], convoy['id'], convoy['journey'], convoy['army'], convoy['city'], convoy['tick']) ==
            (decision['owner'], quote['convoy'], quote['journey_index'], ident, city, when),
            'wrong relief lineage')
    require(before['tick'] == when and before['current_city'] == city and when < after['tick']
            and is_original_meal(before, decision, route) and is_original_meal(after, decision, route)
            and not unfed(before), 'army did not fund the preceding same-day meal on its original route')
    require(posting['operation'] == 'army_supply' and posting['tick'] == when
            and posting['reference'] == {'march': ident, 'city': city}, 'missing actual cargo debit')
    amount = posting['before']['grain'] - posting['after']['grain']
    require(amount == handoff['grain'] == army_receipt > 0, 'unequal army credit and cargo debit')
    require(movement > 0, 'no later original-journey progress')
    return dict(expected_tick=quote['eta'], actual_tick=when, original_deadline=quote['deadline'],
                convoy=quote['convoy'], convoy_journey=quote['journey_index'], original_journey=decision['journey_start'],
                received=amount, subsequent_tick=after['tick'], subsequent_work=movement)


def controlled_wait(raw):
    """A compact production test receipt. Ordering is sealed by its producer assertions."""
    require(raw['kind'] == 'actual_courier', 'not the pinned controlled courier fixture')
    decision, before, handoff, after, cargo = (raw[name] for name in ('decision', 'meal', 'handoff', 'next_meal', 'cargo'))
    quote = wait_quote(decision)
    require(after['tick'] == before['tick'] + 1, 'fixture lacks contiguous ration custody')
    receipt = (after['remaining_rations'] + after['paid_grain'] - before['remaining_rations']
               - (after.get('refill') or {}).get('actual_received_grain', 0))
    # The pinned producer retrieves this cargo posting from the exact convoy
    # it created, and asserts the preceding meal, live army refill and future move.
    proof = dict(owner=decision['owner'], id=handoff['convoy'], journey=quote['journey_index'],
                 army=handoff['army'], city=handoff['city'], tick=handoff['tick'])
    return validate_wait(decision, handoff, dict(cargo, operation=cargo['kind'], tick=cargo['day']),
                         proof, before, after, route=before['route'], movement=raw['next_motion'], army_receipt=receipt)


def aligned_at(row, owner, ident, case, arm):
    return (row.get('owner', owner) == owner and row.get('convoy', ident) == ident
            and row.get('case', case) == case and row.get('arm', arm) == arm)


def check_historical_wait(track, task, decision):
    quote = wait_quote(decision)
    case, arm = track['case'], track['arm']
    owner, army = decision['owner'], decision['unit_id']
    convoy = quote['convoy']
    current = [r for r in track['legacy'] if r['sequence'] < decision['sequence']]
    creation = [r for r in current if r['kind'] == 'convoy_departure' and r['id'] == convoy]
    opening = [r for r in track['opening']['units'] if r['kind'] == 'convoy' and r['id'] == convoy]
    require(len(creation) + len(opening) == 1, 'ambiguous or missing convoy provenance')
    origin = (creation + opening)[0]
    require(origin['owner'] == owner and decision.get('case', case) == case and decision.get('arm', arm) == arm,
            'wrong scope or relief owner')
    start = origin.get('sequence', -1)
    plan = [r for r in current if start < r['sequence'] and r.get('convoy') == convoy
            and r['kind'] in ('relief_replanned', 'relief_cancelled')]
    if plan:
        latest = plan[-1]
        require(latest['kind'] == 'relief_replanned' and latest['army'] == army
                and latest['new_city'] == decision['city'] and latest['plan']['wait_until'] == quote['deadline'],
                'invalid or ambiguous prior mission plan')
    else:
        relief = origin.get('relief') or {}
        require(origin.get('army_target') == army and relief.get('wait_until') == quote['deadline'],
                'no recorded relation between the actual convoy and original army')
    ledger = track['legacy']
    handoff = unique((r for r in ledger if r['sequence'] > decision['sequence']
                      and r['kind'] == 'relief_handoff' and r['army'] == army and r['convoy'] == convoy
                      and r['city'] == decision['city'] and decision['tick'] < r['tick'] <= quote['deadline']
                      and aligned_at(r, owner, convoy, case, arm)), 'unique actual handoff')
    require(not any(decision['sequence'] < r['sequence'] < handoff['sequence'] and r.get('convoy') == convoy
                    and (r['kind'] in ('relief_replanned', 'relief_cancelled') or
                         r['kind'] == 'relief_handoff' and r.get('army') == army) for r in ledger),
            'selected convoy was replanned or cancelled')
    when = handoff['tick']
    day = unique((r for r in ledger if r['kind'] == 'convoy_grain_daily' and r['tick'] == when
                  and r['commit'] == handoff['commit'] and r['phase'] != 'returning'
                  and r['owner'] == owner and r['convoy'] == convoy and r['node'] == decision['city']
                  and r['journey'] == quote['journey_index'] and r['sequence'] < handoff['sequence']),
                 'formal same convoy journey actually reached the handoff point')
    posting = unique((r for r in ledger if r['kind'] == 'cargo_posting' and r['operation'] == 'army_supply'
                      and r['tick'] == when and r['commit'] == handoff['commit'] and
                      r['owner'] == owner and r['convoy'] == convoy and r['reference'].get('march') == army),
                     'actual convoy debit')
    record = tuple(task['identity'])
    route = record[-2]
    matched = [(b, e) for b, e in track['meals'] if b['unit_kind'] == 'march'
               and b['owner'] == owner and b['unit'] == army and b['tick'] >= when]
    bill, before = unique(((b, e) for b, e in matched if b['tick'] == when), 'preceding actual meal')
    require(decision['sequence'] < before['sequence'] < handoff['sequence'] < posting['sequence']
            and bill['start'] == decision['journey_start'] and bill['paid'] == before['paid_grain']
            and bill['bag_after'] == before['remaining_rations'] and not bill['missing_scaled'] and not bill['moved'],
            'preceding meal or ordered posting disagrees')
    balance = bill['bag_after']
    expected_tick = when
    receipt = None
    for following, after in matched:
        if following['tick'] <= when:
            continue
        expected_tick += 1
        require(following['tick'] == expected_tick and following['start'] == decision['journey_start']
                and is_original_meal(after, decision, route), 'missing or changed original army journey')
        require(not any(r['kind'] == 'cargo_posting' and r['operation'] == 'army_supply' and r['owner'] == owner
                        and r['reference'].get('march') == army and posting['sequence'] < r['sequence'] < after['sequence']
                        for r in ledger), 'another credit overlaps this army receipt')
        refill = (after.get('refill') or {}).get('actual_received_grain', 0)
        if receipt is None:
            receipt = following['bag_before_meal'] - balance - refill
            balance += receipt
        require(following['bag_before_meal'] == balance + refill and
                following['bag_after'] + following['paid'] == following['bag_before_meal'],
                'army-side custody is broken')
        balance = following['bag_after']
        if following['moved'] > 0:
            require(posting['sequence'] < after['sequence'], 'motion precedes the cargo debit')
            proof = dict(owner=owner, id=convoy, journey=day['journey'], army=army, city=day['node'], tick=when)
            result = validate_wait(decision, handoff, posting, proof, before, after, route=route,
                                   movement=following['moved'], army_receipt=receipt)
            return dict(result, scope=[case, arm], identity=record, posting_sequence=posting['sequence'],
                        evidence_sequences=dict(decision=decision['sequence'], convoy_day=day['sequence'],
                            preceding_meal=before['sequence'], handoff=handoff['sequence'], motion=after['sequence']))
    raise ValueError('no later actual movement before the sealed window ends')


def historical_waits(track, evaluated):
    successes, gaps = [], []
    for task in evaluated['tasks']:
        for decision in task['affected']:
            if decision['decision'] != 'wait':
                continue
            try:
                successes.append(check_historical_wait(track, task, decision))
            except (KeyError, ValueError) as exc:
                gaps.append(dict(decision=decision['sequence'], identity=task['identity'], reason=str(exc)))
    counts = Counter(row['posting_sequence'] for row in successes)
    unique_results = []
    for row in successes:
        if counts[row['posting_sequence']] == 1:
            unique_results.append(row)
        else:
            gaps.append(dict(decision=row['evidence_sequences']['decision'], identity=row['identity'],
                             reason='cargo posting would be attributed more than once'))
    return unique_results, gaps


def classify_completion(row, *, initial_status, original_target):
    action = row['action']
    if action == 'entered_battle':
        return 'physical'
    if action == 'settlement_founded':
        return 'original_receipt'
    if action == 'retreat_received' or action == 'city_received' and (
            row.get('journey_index') or row.get('journey_status') == 'returning'
            or initial_status in ('returning', 'battle_return_departed')):
        return 'return_receipt'
    if action == 'city_received' and row['city'] == original_target:
        return 'original_receipt'
    return None


def verify_return(track, task, decision, verified_zero):
    owner, unit = decision['owner'], decision['unit_id']
    exit = decision['exit']
    relay = decision['relay']
    funds = relay['bag'] * relay['divisor'] + relay['credit']
    require(funds >= relay['units'] * exit['weight'], 'formal exit was unfunded')
    if decision['decision'] == 'received_here':
        require(exit['days'] == 0 and exit['quote']['path'] == [decision['city']], 'not same-city reception')
        receipt = unique((row for row in verified_zero if row['owner'] == owner and row['unit'] == unit
                          and row['tick'] == decision['tick'] and row['city'] == decision['city']),
                         'fully reconciled zero-distance receipt')
        return dict(type='zero', identity=task['identity'], **receipt)

    departure = unique((r for r in task['history'] if r['tick'] == decision['tick']
                        and r['target'] == exit['city'] and r['path'] == exit['quote']['path']), 'formal return')
    require(departure['journey_index'] == decision['journey_index'] + 1 and
            departure['bag'] == relay['bag'] and departure['credit_units'] == relay['credit'],
            'return funds not inherited')
    require((departure.get('predecessor') or {}).get('departure_turn') is not None, 'return predecessor missing')
    require(not task['open'], 'open return responsibility at terminal')
    receipt = unique((r for r in task['returned'] if r['sequence'] > departure['sequence']
                      and r['journey_index'] == departure['journey_index'] and r['city'] == exit['city']),
                     'legally received return')
    bills = [(b, e) for b, e in track['meals'] if b['unit_kind'] == 'march' and
             b['unit'] == unit and b['owner'] == owner and b['status'] == 'returning' and
             b['start'] == departure['clock'] and departure['tick'] < b['tick'] <= receipt['tick']]
    require(bool(bills) and bills[0][0]['before_credit'] == relay['credit'], 'return meal inheritance missing')
    physical = unique((b for b, e in bills if e['reached_route_endpoint'] and b['moved'] > 0), 'physical return')
    require(physical['tick'] <= receipt['tick'] and
            bills[-1][0]['bag_after'] == receipt['stored_grain'] + receipt['discarded_grain'] and
            bills[-1][0]['after_credit'] == receipt['credit_units'] and receipt['people'],
            'returned custody mismatch')
    require(all(e['sequence'] < receipt['sequence'] for _, e in bills), 'return meals after legal reception')
    return dict(type='routed', identity=task['identity'], owner=owner, unit=unit,
                physical_tick=physical['tick'], tick=receipt['tick'], city=receipt['city'],
                inherited_credit=relay['credit'], receipt_sequence=receipt['sequence'])


def patch_effect_gate(old, tracks, control):
    """Retain the production archive's metric comparisons and replace only the P evidence gate."""
    result = dict(old)
    if control == 'P':
        old_marker = ['no recorded 307 effect, execution and legal reception chain']
        missing = [row for row in old['unresolved'] if row != old_marker]
        strict = {item[0] for item in result['strict_improvements']}
        qualified = sorted(case for case in strict if (
            tracks[case]['D']['verified_returns'] or tracks[case]['D']['handoff_validated']))
        if strict and not qualified:
            missing.append(['no qualified wait or return evidence in a strictly improved case'])
        result.update(unresolved=missing, qualified_improvement_cases=qualified)
        result['status'] = 'rejected' if result['regressions'] else 'inconclusive' if missing else 'passed'
    require(canonical(result['regressions']) == canonical(old['regressions']), 'changed original mandatory thresholds')
    return result
