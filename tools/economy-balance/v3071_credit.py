"""Scaled meal accounting for the four deleted army books in the sealed windows."""
from v3071_inputs import require
from v3071_mechanisms import classify_completion
from v3071_n3 import unique


def charged(credit, units, rate, paid, divisor, unfunded):
    require(divisor > 0 and 0 <= credit < divisor and min(units, rate, paid, unfunded) >= 0, 'invalid ration values')
    due = units * rate
    total = credit + paid * divisor - due
    require(unfunded == max(0, -total) and 0 <= max(0, total) < divisor, 'invalid paid fraction')
    return max(0, total)


def inheritance(previous, successor):
    require(successor['initial_credit'] == previous['credit_units'], 'successor discarded fractional credit')
    return successor['initial_credit']


def credit_ledger(meals, opening_credit):
    totals = dict(opening=opening_credit, paid=0, due=0, unpaid=0, charged_days=0, none_days=0)
    credit = opening_credit
    for bill in meals:
        if bill is None:
            totals['none_days'] += 1
            continue
        require(bill['before_credit'] == credit, ('meal credit discontinuity', bill))
        divisor = totals.setdefault('divisor', bill['D'])
        require(divisor == bill['D'] and bill['charge'] == bill['units'] * bill['rate'], ('actual meal bill', bill))
        credit = charged(credit, bill['units'], bill['rate'], bill['paid'], divisor, bill['missing_scaled'])
        require(credit == bill['after_credit'] and bill['bag_before_meal'] - bill['bag_after'] == bill['paid'],
                ('actual daily debit', bill))
        totals['paid'] += bill['paid']
        totals['due'] += bill['charge']
        totals['unpaid'] += bill['missing_scaled']
        totals['charged_days'] += 1
    totals['terminal_credit'] = credit
    require(credit == opening_credit + totals['paid'] * totals.get('divisor', 0) -
            totals['due'] + totals['unpaid'], ('credit accounting identity', totals))
    return totals


def verified_return_warehouse(legacy, receipt, last_meal, category):
    city, owner, when = receipt['city'], receipt['owner'], receipt['tick']
    require(receipt['people'] and all(p['owner'] == owner and p['alive'] for p in receipt['people']),
            'return people and legal owner')
    require(last_meal['sequence'] < receipt['sequence'] and last_meal['tick'] <= when,
            'receipt precedes the final meal')
    candidates = [r for r in legacy if r['kind'] == 'warehouse_posting' and r.get('category') == category
                  and r['city'] == city and r['owner'] == owner and r['resource'] == 'grain'
                  and last_meal['sequence'] < r['sequence'] < receipt['sequence'] and r['commit'] == receipt['commit']]
    if receipt['stored_grain']:
        matching = [r for r in candidates if r['delta'] == receipt['stored_grain']]
        return unique(matching, 'actual legal return grain warehouse credit')
    return None


def reconcile_return(track, raw_opening, raw_terminal, task, decision, expected):
    case, arm = track['case'], track['arm']
    require(arm == 'D' and decision['decision'] == 'received_here', 'different scope or return mechanism')
    owner, unit = decision['owner'], decision['unit_id']
    city, when = decision['city'], decision['tick']
    opening = unique((r for r in raw_opening['extension']['travel']['marches'] if r['owner'] == owner and r['id'] == unit),
                     'sealed original march')
    require(not task['open'] and not any(r['owner'] == owner and r['id'] == unit
                for r in raw_terminal['extension']['travel']['marches']), 'terminal army responsibility still open')
    receipt = unique((r for r in task['returned'] if (r['tick'], r['city'], r['journey_index']) ==
                     (when, city, decision['journey_index'])), 'zero-distance roster receipt')
    require(classify_completion(receipt, initial_status=task['initial_status'],
                                original_target=task['identity'][4]) == 'return_receipt'
            and receipt['commit'] == decision['commit'] and receipt['sequence'] < decision['sequence']
            and receipt['journey_index'] == len(opening['history'])
            and receipt['credit_units'] == decision['relay']['credit'] == expected
            and receipt['bag'] == decision['relay']['bag'] == receipt['stored_grain'] + receipt['discarded_grain']
            and {p['id'] for p in receipt['people']} == set(opening['officers']),
            'formal decision, final people or credit differ')
    book = opening['supply']
    if opening['history']:
        inheritance(opening['history'][-1]['supply'], book)
    require(book['start_tick'] == decision['journey_start'], 'opening journey disagrees')
    pairs = [(bill, evt) for bill, evt in track['meals'] if bill['unit_kind'] == 'march'
             and (bill['owner'], bill['unit'], bill['start']) == (owner, unit, book['start_tick'])
             and book['clock_tick'] < bill['tick'] <= when]
    actual_meals = [bill for bill, _ in pairs]
    require([b['tick'] for b in actual_meals] == list(range(book['clock_tick'] + 1, when + 1)), 'open ration day')
    ledger = credit_ledger(actual_meals, book['credit_units'])
    require(ledger['terminal_credit'] == expected and actual_meals[-1]['bag_after'] == receipt['bag'],
            'closing grain and meal rights do not close')
    legacy = track['legacy']
    failed = unique((r for r in legacy if r['kind'] == 'v307_window_request' and r['owner'] == owner
                     and r['army'] == unit and r['tick'] == when and r['sequence'] > receipt['sequence']
                     and r['event'] == 'military_request_closed'), 'thread of original request closed')
    require(failed['status'] == 'failed' and failed['unmet'] > 0, 'return counted as original demand fulfilled')
    # In this evidence all four legal receive points retain their original owner.
    require(raw_opening['cities'][city]['owner'] == raw_terminal['cities'][city]['owner'] == owner,
            'ownership at both fixed boundaries differs')
    warehouse = verified_return_warehouse(legacy, receipt, pairs[-1][1], 'travel._execute_supply_retreat')
    return dict(case=case, arm=arm, owner=owner, unit=unit, tick=when, city=city,
                receipt_sequence=receipt['sequence'], order_sequence=decision['sequence'], opening_journey=book['start_tick'],
                original_request=failed, people=receipt['people'], bag=receipt['bag'], received=receipt['stored_grain'],
                discarded=receipt['discarded_grain'], prepaid_meal_right_terminated=expected, physical_credit_loss=0,
                ledger=ledger, meals=actual_meals, warehouse=warehouse)


def measure_160(track, result, frozen):
    meals = result['meals']
    last, previous = meals[-1], meals[-2]
    rows = track['legacy']
    when, total = frozen['last_refill_tick'], frozen['last_refill']
    handoff = unique((r for r in rows if r['kind'] == 'relief_handoff' and r['army'] == 160
                     and r['tick'] == when and r['city'] == result['city']), 'N3-D160 actual handoff')
    posting = unique((r for r in rows if r['kind'] == 'cargo_posting' and r['operation'] == 'army_supply'
                      and r['reference'] == {'march': 160, 'city': result['city']}
                      and r['convoy'] == handoff['convoy'] and r['owner'] == result['owner'] and r['tick'] == when),
                     'N3-D160 cargo debit')
    actual = {key: result['ledger'][key] for key in ('opening', 'paid', 'divisor', 'due', 'unpaid')}
    require(actual == {key: frozen[key] for key in actual}, ('D160 fixed bridge', actual))
    require(previous['tick'] == when and last['tick'] == when + 1 and
            previous['ledger_anchor'] < handoff['sequence'] < posting['sequence'] < last['ledger_anchor'],
            'D160 receipt time disagrees')
    require(handoff['grain'] == posting['before']['grain'] - posting['after']['grain'] == total and
            last['bag_before_meal'] - previous['bag_after'] -
            (last.get('refill') or {}).get('actual_received_grain', 0) == total and
            last['paid'] == frozen['last_meal'] and result['received'] == frozen['received'] and
            result['discarded'] == frozen['discarded'], 'D160 actual handoff, payment and storage')
    result.update(handoff=handoff, handoff_posting=posting)
