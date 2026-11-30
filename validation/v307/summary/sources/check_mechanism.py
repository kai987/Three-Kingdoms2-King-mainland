"""Recompute funded decisions from the sealed controlled-case receipts."""
from argparse import ArgumentParser
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def positive(raw, kind):
    return [record for record in raw if record['kind'] == kind]


def ceil_div(amount, divisor):
    return -(-amount//divisor)


def verify_courier(rows):
    receipt, = positive(rows, 'actual_courier')
    decision = receipt['decision']
    relay = decision['relay']
    quote, = decision['rescues']
    meal, handoff, followup = (receipt[k] for k in ('meal', 'handoff', 'next_meal'))
    assert decision['tick'] == 20 and [tick for tick, _ in relay['tail']] == list(range(11, 21))
    assert all(day[2] == 0 for _, day in relay['tail'])
    units, divisor = relay['units'], relay['divisor']
    assert (units, divisor) == (280, 5_000_000)
    funds = relay['bag']*divisor + relay['credit']
    basic = units*2_500_000
    assert relay['basic'] == ceil_div(basic-funds, divisor) == 124
    assert relay['allowance'] == 0
    eta = decision['tick']+1
    wait_spend = units*100_000
    available = funds-wait_spend
    eligible = 0 <= available and available+handoff['grain']*divisor >= basic
    assert eligible and (quote['eta'],quote['deadline'],quote['reason']) == (eta,30,'eligible')
    assert quote['wait_cost'] == wait_spend and quote['funds_at_meeting'] == available
    assert meal['paid_grain'] == ceil_div(wait_spend-relay['credit'],divisor) == 6
    assert meal['missing_grain'] == 0 and meal['remaining_rations'] == available//divisor == 10
    assert quote['convoy'] == handoff['convoy'] == decision['chosen_convoy'] == 1
    assert meal['tick'] == handoff['tick'] == receipt['cargo']['day'] == eta
    assert receipt['cargo']['before']['grain'] - receipt['cargo']['after']['grain'] == handoff['grain'] == 130
    assert handoff['protected'] == 104 and handoff['bag'] == 107
    assert followup['remaining_rations'] == 10+130-followup['paid_grain'] == 133
    assert followup['tick'] == eta+1 and receipt['next_motion'] == 644_000
    return dict(decision=decision['tick'],now_funds=funds,wait_spent=wait_spend,funds_at_meeting=available,
                next_departure_cost=basic,scaled_grain_after_handoff=available+130*divisor,
                actual_handoff=130,actual_handoff_day=eta,actual_next_motion_day=eta+1)


def verify_returns(rows):
    returns = []
    for raw, duration in zip(positive(rows, 'actual_nonzero_return'), (9, 10, 11), strict=True):
        decision = raw['decision']
        relay = decision['relay']
        offer = decision['exit']
        assert offer['quote']['path'] == ['nanjun','nanyang'] and offer['days'] == duration
        costs = 280*125_000*duration
        assert costs == relay['units']*offer['weight']
        paid = ceil_div(costs-relay['credit'],relay['divisor'])
        arrival = decision['tick']+duration
        reception = ceil_div(arrival,10)*10
        assert (raw['physical'],raw['accepted'],raw['blanks']) == (arrival,reception,reception-arrival)
        assert raw['paid'] == paid and raw['remaining'] == raw['bag']-paid == offer['grain_at_receipt']
        assert 146 in raw['roster']
        returns.append(dict(days=duration,scaled_cost=costs,paid_grain=paid,actual_arrival=arrival,
                            actual_acceptance=reception,actual_refund_grain=raw['remaining']))
    for receipt in positive(rows, 'actual_zero_receipt'):
        assert receipt['decision']['exit']['quote']['path'] == ['nanjun']
        assert receipt['decision']['exit']['grain_at_receipt'] == 10 and receipt['members'] == [146]
    assert {b['observer'] for b in positive(rows,'actual_zero_receipt')} == {False,True}
    rollback, = positive(rows, 'same_batch_rollback')
    counters = rollback['batch']
    assert (counters['eligible'],counters['convoy_index'],counters['road_index'],counters['return_paths']) == (2,1,1,3)
    return dict(returns=returns,zero_receipt_per_entry=1,batch_counts=counters)


def main():
    args = ArgumentParser(description=__doc__)
    args.add_argument('--output', type=Path, default=ROOT/'summary/checks/mechanism-accounts.json')
    target = args.parse_args().output
    result = {}
    for backend, file in [('python','python-06.jsonl'), ('rust','rust-02.jsonl')]:
        rows = [json.loads(line) for line in (ROOT/'raw/mechanism'/file).read_text().splitlines()]
        result[backend] = dict(wait=verify_courier(rows),returning=verify_returns(rows))
    assert result['python'] == result['rust']
    target.write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')


if __name__ == '__main__':
    main()
