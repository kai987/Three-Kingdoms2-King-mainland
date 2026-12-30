"""Design-only 208 food ledger. Run at repository root. No campaign writes."""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = json.loads((HERE/'plan.json').read_text())
MODES = PLAN['processing']


def snapshot():
    from remake.session import CampaignSession
    from remake import linked_weather, farmland
    for key in ('drought', 'flood', 'locust', 'typhoon', 'snow'):
        assert [r[0] for r in PLAN['hazards'][key]] == list(linked_weather.RATES[key])
    file = Path('game/data/campaigns') / (PLAN['opening'] + '.json')
    ss = CampaignSession([file], record_journal=False)
    options = dict(json.loads(Path(PLAN['rules']).read_text()), **PLAN['options'])
    view = ss.command('new', options, 0)['catalog']
    balances = view['city_grain_balance']
    missing = set(PLAN['cities']) - set(balances)
    print('unmatched', sorted(missing))
    assert len(missing) == PLAN['checks']['unmatched']
    for key, (name, *shares) in PLAN['cities'].items():
        entry = view['city_agriculture'][key]
        f = entry['fields']
        assert not entry['civil_bonus'] and ss.game.state.cities[key].owner != 'neutral'
        assert sum(shares) <= 100 and min(shares) >= 0
        crop, stock = farmland._rate(farmland.district(ss.game, key), entry['land'], ss.game.state.month)
        b = balances[key]
        yield dict(city=key, name=name, population=entry['population'], residents=b['civilian'],
                   garrison=b['upkeep'], output=b['production'], worked=f['crop_worked'],
                   grazed=f['grazed'], cropRate=crop, rangeRate=stock)


def apportion(row):
    """Allocate the same existing food budget. Farming keeps integer remainders."""
    total = row['output']
    field = row['worked'] * row['cropRate']
    pastoral = row['grazed'] * row['rangeRate']
    assert field + pastoral > 0 and total > 0
    stock = total * pastoral // (field + pastoral)
    other = [((total-stock)*p)//100 for p in PLAN['cities'][row['city']][1:]]
    amounts = [total-stock-sum(other), stock, *other]
    assert sum(amounts) == total and min(amounts) >= 0
    return amounts


def damaged(key, source, hazard, loss):
    # Coastal footprint only for this isolated typhoon experiment.
    exposed = hazard != 'typhoon' or PLAN['cities'][key][-1] > 0
    return [q - q * (p if exposed else 0) // 100 for q, p in zip(source, loss, strict=True)]


def installment(value, part):
    return value*part//3 - value*(part-1)//3


def portion(fish, meat, limit):
    """Allocate by available quantities. Round ties toward fish."""
    total = fish + meat
    if total <= limit:
        return fish, meat
    share = (fish*limit + total//2)//total
    return share, limit-share


def first_fish(fish, meat, limit):
    return min(fish, limit), min(meat, max(0,limit-fish))


def ledger(amounts, demand, fresh_percent, mode, *, stage=4):
    """One monthly credit followed by its three meals. Start with empty stores."""
    grain, pastoral, household, inland, sea = amounts
    meat, fish = pastoral + household, inland + sea
    policy = MODES[mode]
    allocate = first_fish if stage == 0 else portion
    kept = [0, 0]
    lost = [0, 0]
    eaten = [0, 0, 0]
    shortfall = salt = served = 0
    remaining = demand
    pending = meat + fish
    parts = PLAN['installments']

    def expected(part):
        normal = installment(demand, part) * fresh_percent // 100
        return min(normal, installment(fish, part) + installment(meat, part))

    for pos, part in enumerate(parts):
        due = installment(demand, part)
        served += due
        fresh = [installment(q, part) for q in (fish, meat)]
        # A forecast can relax the menu limit, never credit a future catch.
        tight = stage >= 2 and grain + sum(kept) + pending <= remaining
        allowance = due if tight else due * fresh_percent // 100
        if stage >= 4:
            # Unprocessed surplus cannot help next turn. Avoid wasting fresh
            # food now just to exhaust the grain stock before the last meal.
            future = sum(expected(p) for p in parts[pos+1:])
            save_grain = remaining - grain - sum(kept) - future
            allowance = min(due, max(allowance, save_grain))
        pending -= sum(fresh)
        remaining -= due
        for i, used in enumerate(allocate(*fresh, allowance)):
            fresh[i] -= used
            due -= used
            eaten[2-i] += used
        used = min(due, grain)
        grain -= used
        due -= used
        eaten[0] += used
        # Emergency: lift the ordinary share before processing or declaring hunger.
        for pool in (fresh, kept):
            for i in (0, 1):
                used = min(due, pool[i])
                pool[i] -= used
                due -= used
                eaten[2-i] += used
        shortfall += due
        for i, intake in enumerate(allocate(*fresh, policy['intake'])):
            product = intake * policy['yieldPercent'] // 100
            kept[i] += product
            lost[i] += fresh[i] - product
            if product or stage < 3:
                salt += policy['saltPer100'] * ((intake + 99)//100)
    assert remaining == pending == 0
    assert len(PLAN['installments']) == PLAN['checks']['turnsPerCase']
    assert served == demand == sum(eaten) + shortfall
    for produced, ate, saved, loss in zip((amounts[0], meat, fish), eaten,
                                          (grain, *kept[::-1]), (0, *lost[::-1]), strict=True):
        assert abs(produced - ate - saved - loss) == PLAN['checks']['massError']
        assert min(produced, ate, saved, loss) >= 0
    return dict(grain=amounts[0], meat=meat, fish=fish, eatenGrain=eaten[0], eatenMeat=eaten[1],
                eatenFish=eaten[2], storedGrain=grain, storedMeat=kept[1], storedFish=kept[0],
                lostMeat=lost[1], lostFish=lost[0], salt=salt, gap=shortfall)


def cases(rows, stage=4):
    for row in rows:
        key = row['city']
        source = apportion(row)
        p = PLAN['ordinaryFreshPercent']
        cap = p + (100-p)*source[1]//row['output']
        demand = row['residents'] + row['garrison']
        for hazard, levels in PLAN['hazards'].items():
            previous = source
            for index, rates in enumerate(levels):
                net = damaged(key, source, hazard, rates)
                assert all(0 <= a <= b for a, b in zip(net, previous, strict=True))
                previous = net
                if hazard == 'none':
                    assert net == source
                if hazard == 'locust':
                    assert net[2:] == source[2:]
                if hazard == 'herd':
                    assert net[0] == source[0] and net[3:] == source[3:]
                if hazard == 'typhoon':
                    if not PLAN['cities'][key][-1]:
                        assert net == source
                    elif index == 2:
                        assert net[4] == 0
                for mode in MODES:
                    flow = ledger(net, demand, cap, mode, stage=stage)
                    assert mode == 'brine' or flow['salt'] == 0
                    assert mode != 'none' or flow['storedFish'] + flow['storedMeat'] == 0
                    yield dict(city=key, hazard=hazard, level=index+int(hazard != 'none'),
                               mode=mode, freshLimit=cap, shockLoss=sum(source)-sum(net),
                               **dict(zip(PLAN['hazardColumns'], net, strict=True)), **flow)


def save(name, rows):
    with (HERE/name).open('w', encoding='utf-8', newline='') as f:
        out = csv.DictWriter(f, fieldnames=rows[0], delimiter='\t', lineterminator='\n')
        out.writeheader()
        out.writerows(rows)


if __name__ == '__main__':
    rows = list(snapshot())
    assert len(rows) == PLAN['checks']['pairs']
    records = list(cases(rows))
    assert len(records) == PLAN['checks']['cases']
    assert len({(r['city'],r['hazard'],r['level'],r['mode']) for r in records}) == len(records)
    assert ledger([0,0,0,0,0], 16, 15, 'dry')['gap'] == 16
    assert ledger([0,0,0,6,3], 9, 15, 'brine')['gap'] == 0
    assert ledger([0,0,0,6,3], 9, 15, 'brine')['salt'] == 0
    assert ledger([0,30,0,0,0], 30, 100, 'none')['gap'] == 0
    assert portion(5, 5, 3) == (2, 1)
    assert ledger([0,0,0,3,0], 0, 15, 'brine')['salt'] == 0
    save('opening.tsv', rows)
    save('ledger.tsv', records)
    revisions = []
    for stage in range(4):
        previous = list(cases(rows, stage))
        for old, new in zip(previous, records, strict=True):
            if old != new:
                revisions.append(dict(stage=stage, **old))
    save('revisions.tsv', revisions)
    for stage in range(4):
        print('changed from stage',stage,sum(r['stage']==stage for r in revisions))
    assert all(not r['gap'] or not (r['lostFish']+r['lostMeat']+r['salt']) for r in records)
    print('cities',len(rows),'cases',len(records),'meals',len(records)*3)
    print('regular output',sum(r['output'] for r in rows))
    for mode in MODES:
        group = [r for r in records if r['hazard']=='none' and r['mode']==mode]
        print(mode, {k:sum(r[k] for r in group) for k in ('grain','meat','fish','lostMeat','lostFish','salt','gap')})
