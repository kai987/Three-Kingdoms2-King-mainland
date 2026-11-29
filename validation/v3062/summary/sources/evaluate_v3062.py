"""Recompute the frozen local experiment from raw events and authenticated saves.

Uses the original standalone save decoder. Never imports game or observer code.
"""
from argparse import ArgumentParser
from collections import Counter, defaultdict, deque
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
from copy import deepcopy
from statistics import median
import sys


ROOT = Path(__file__).resolve().parents[2]
LIMIT = 100_000_000
UNIT_COSTS = ('march_missing', 'march_losses', 'convoy_missing', 'convoy_losses', 'cargo_grain_lost')
CITY_COSTS = ('missing', 'people_lost', 'active_lost', 'reserve_lost')
RECEIVED = {'city_received', 'retreat_received', 'settlement_founded', 'faction_surrendered'}
CREATED = {'departed', 'battle_return_departed'}
MATCH = {
    'N2': ('wei', ('214',), 'jingzhao', 'hanzhong', ('jingzhao', 'fufeng', 'hanzhong')),
    'N3': ('liu_zhang', ('clerk-000099',), 'fuxian', 'xincheng',
           ('fuxian', 'zitong', 'jiameng', 'hanzhong', 'xincheng')),
}


def need(test, detail):
    if not test:
        raise ValueError(detail)


def read(path):
    return json.loads(path.read_bytes())


def canonical(row):
    return json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def events(path):
    with gzip.open(path, 'rt', encoding='utf-8') as src:
        for line in src:
            need(line.endswith('\n'), (path, 'unsealed row'))
            yield json.loads(line)


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def write_csv(path, rows):
    need(rows, ('no data', path))
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with path.open('w', newline='', encoding='utf-8') as out:
        writer = csv.DictWriter(out, fieldnames=fields, lineterminator='\n')
        writer.writeheader()
        for row in rows:
            writer.writerow({k: canonical(v).decode() if isinstance(v, (dict, list, tuple)) else v
                             for k, v in row.items()})


def unique(rows, key):
    out = {}
    for row in rows:
        ident = key(row)
        need(ident not in out, ('duplicate raw row', ident))
        out[ident] = row
    return out


def ceil_div(num, den):
    return (max(0, num) + den - 1) // den


def meal_key(row, unit):
    return row['commit'], row['tick'], row['unit_kind'], row[unit], row['source'], row['target']


def warehouse_key(r):
    return r['commit'], r.get('event_tick'), r['owner'], r['city'], r['balance_before'], r['balance_after']


def check_meal(r, event, posts, frontier):
    key = meal_key(r, 'unit')
    need(key == meal_key(event, 'unit_id'), ('wrong unit at meal receipt', key))
    den, credit, bag, units = (r[k] for k in ('D', 'before_credit', 'bag_before_meal', 'units'))
    need(den > 0 and 0 <= credit < den and 0 <= bag <= LIMIT and units >= 0, ('meal inputs', key))
    charge = units * (r['rate'] if r['rate'] is not None else 1)
    due = ceil_div(charge - credit, den)
    paid = min(due, bag)
    remainder = credit + paid * den - charge
    need((r['charge'], r['paid'], r['missing_scaled'], r['after_credit'], r['bag_after'])
         == (charge, paid, max(0, -remainder), max(0, remainder), bag - paid), ('meal arithmetic', key))
    need((event['required_grain'], event['paid_grain'], event['missing_grain'],
          event['unserved_scaled'], event['remaining_rations'], event['retreat_requested'])
         == (due, paid, due - paid, r['missing_scaled'], r['bag_after'], r['retreat_after'])
         and (event['hunger_day'] == bool(r['missing_scaled']))
         and (r['missing_scaled'] or event['losses'] == 0)
         and (event['owner'], event['route'], event['current_city'], event['refill'], event['unit_status'])
         == (r['owner'], r['route'], r['city'], r['refill'], r['status']), ('unlinked meal', key))
    if not r['refill']:
        need('node' not in r, ('missing actual node receipt', key))
        return
    refill = r['refill']
    before, after, n = (refill[k] for k in ('warehouse_before', 'warehouse_after', 'actual_received_grain'))
    need(0 <= n == refill['actual_allowed_refill'] <= refill['requested_refill'] and before - n == after >= 0,
         ('refill arithmetic', key))
    if n:
        p = (r['commit'], r['tick'], r['owner'], r['city'], before, after)
        need(bool(posts[p]) and posts[p].popleft() <= r['ledger_anchor'] < event['sequence'],
             ('refill without one real warehouse debit', key, p))
    if r['unit_kind'] != 'march':
        need('node' not in r, ('convoy given node contract', key))
        return
    funds = (bag - n) * den + credit
    want = ceil_div(units * r['planned_weight'] - funds, den)
    need(bag >= n and refill['requested_refill'] == want, ('refill needed', key))
    if 'node' not in r:
        return
    node = r['node']
    need(r['status'] == 'outbound' and r['city'] not in (r['source'], r['target']) and not r['road_order'],
         ('node contract scope', key))
    meal = node['city_meal']
    date = r['date']
    period = (date[2] - 1) // 10 + 1
    next_month = period == 3
    year, month = (date[0] + (date[1] == 12), date[1] % 12 + 1) if next_month else date[:2]
    need((meal['year'], meal['month'], meal['installment']) == (year, month, period),
         ('protection settlement date', key))
    outpost = frontier.get(r['city'])
    is_outpost = outpost is not None and tuple(outpost['from_date']) <= (year, month) and (
        outpost.get('to_date') is None or (year, month) < tuple(outpost['to_date']))
    active_rate, reserve_rate = (50, 50) if is_outpost else (30, 15)
    monthly = (ceil_div(30 * meal['population'] * {1: 3, 2: 4, 3: 5}[meal['town']], 5_000)
               + ceil_div(30 * (meal['active'] * active_rate + meal['reserves'] * reserve_rate), 5_000))
    protection = monthly * period // 3 - monthly * (period - 1) // 3
    basic = ceil_div(units * r['basic_weight'] - funds, den)
    today = ceil_div(units * node['stop_rate'] - funds, den)
    own, other = node['own'], node['other']
    need((own, other) == (refill['own_reserved_grain'], refill['other_reserved_grain'])
         and min(own, other) >= 0, ('reservation input', key))
    honored = min(own, max(0, before - other))
    free = max(0, before - own - other - protection)
    cap = min(honored + free, LIMIT - (bag - n))
    stop = node['blocker'] is not None or cap < basic
    paid_own = min(n, honored)
    need((protection, honored, free, cap, basic, today, paid_own, n - paid_own, own - paid_own) ==
         (meal['grain'], node['legally_honored'], node['free'], node['available'], node['basic_deficit'],
          node['meal_deficit'], node['actual_reserved'], node['actual_free'], node['outstanding_booking'])
         and refill['city_essential_rations'] == protection and n == min(cap, today if stop else want)
         and r['enough'] == (funds + n * den >= units * r['basic_weight'])
         and (not stop or (not r['moved'] and r['rate'] == node['stop_rate'])),
         ('protected node cash, meal and motion', key))


def city_meal(row, loss, posts):
    due, paid, missing = (row[k + '_grain'] for k in ('required', 'paid', 'missing'))
    before, after = (row['grain_' + k + '_settlement'] for k in ('before', 'after'))
    need(due == row['resident_due'] + row['garrison_due']
         and paid == min(before, due) and missing == due - paid and after == before - paid >= 0,
         ('actual city meal', row))
    if paid:
        key = row['commit'], row['settlement_tick'], row['owner'], row['city'], before, after
        need(bool(posts[key]) and posts[key].popleft() < row['sequence'], ('city meal without debit', key))
    parts = dict(due=due, paid=paid, missing=missing, shortage_meals=int(missing > 0),
                 people_lost=0, active_lost=0, reserve_lost=0)
    if not missing:
        need(loss is None, ('zero shortage with loss', row['city']))
        return parts
    need(loss is not None, ('missing independent officer-level city loss', row['city'], row['settlement_tick']))
    b, a = loss['before'], loss['after']
    need((loss['due'], loss['missing'], b['population'], b['reserves'], sum(b['active'].values())) ==
         (due, missing, row['population'], row['reserve_troops'], row['active_garrison']), ('city inputs', loss))
    divisor = 10 * due
    parts['people_lost'] = 100 * ((b['population'] // 100) * missing // divisor)
    parts['reserve_lost'] = b['reserves'] * missing // divisor
    active = {k: v * missing // divisor for k, v in b['active'].items()}
    parts['active_lost'] = sum(active.values())
    need(a['population'] == b['population'] - parts['people_lost']
         and a['reserves'] == b['reserves'] - parts['reserve_lost']
         and a['active'] == {k: v - active[k] for k, v in b['active'].items()}
         and loss['actual_lost'] == parts['active_lost'] + parts['reserve_lost'], ('city losses', loss))
    return parts


def actual_event(row):
    result = {k: v for k, v in row.items() if k not in ('sequence', 'posting_seq')}
    if row['kind'] == 'issued_command':
        result.pop('revision', None)
    if row['kind'] == 'unit_meal_settled':
        result.pop('next_legal_supply_node', None)
        refill = result.pop('refill')
        result['actual_refill'] = refill['actual_received_grain'] if refill else 0
    return result


def audit_dependency_paths(args, plan):
    from subprocess import check_output

    def git(*argv):
        return check_output(['git','-C',str(args.engine),*argv], text=True).strip()

    source_tip = plan['source_tip']
    final = git('rev-parse', 'HEAD')
    source, game = git('rev-parse', 'HEAD:source'), git('rev-parse', 'HEAD:game')
    need(source == plan['engine']['source'], 'candidate Python domain source differs')
    files = git('diff', '--name-only', source_tip, final).splitlines()
    locales = {'game/build_message_locales.py', 'game/locales/messages-ja.json'}
    ruler_report = 'docs/ruler-affiliation-audit-20261027.json'
    need(set(files) <= locales | {'tools/ci/test-groups.json', ruler_report}, ('runtime identity handoff', files))
    if game != plan['engine']['game']:
        need(locales <= set(files), ('game bytes changed beyond Japanese resources', files))
        generator, catalog = sorted(locales)
        error = '中繼補糧規則版本無效。'
        previous = json.loads(git('show', f'{source_tip}:{catalog}'))
        now = json.loads(git('show', f'{final}:{catalog}'))
        message = now['exact'].pop(error)
        need(message == '中継補給ルールのバージョンが正しくありません。' and previous == now,
             'Japanese catalog changes beyond the invalid-version error')
        original = git('show', f'{source_tip}:{generator}')
        generated = git('show', f'{final}:{generator}')
        need(generated.replace(f'{error}=>{message}\n','',1) == original, 'Japanese generator changes beyond the one error')
    if ruler_report in files:
        previous = json.loads(git('show', f'{source_tip}:{ruler_report}'))
        current = json.loads(git('show', f'{final}:{ruler_report}'))
        need(previous.pop('japanese_sha256') != current.pop('japanese_sha256') and previous == current,
             'ruler audit changes beyond the Japanese catalog hash')
    return dict(final_ci_head=final, observed_source_tip=source_tip, changed_paths=files,
                source=source, observed_game=plan['engine']['game'], final_game=game)


def save_check(path, snapshot, decoder, case):
    st, checksum, catalog = decoder(path, case)
    expected = {k: {field: v[field] for field in ('owner', 'grain', 'gold', 'reserves')}
                for k, v in st['cities'].items()}
    need(expected == snapshot['walls'] and st['turn'] == snapshot['turn'] and
         (st['year'], st['month'], st['day']) == tuple(snapshot['date'])
         and st['soldiers'] == snapshot['soldiers'] and st['rng'] == snapshot['rng'],
         ('committed save/wall assets mismatch', path))
    need(sha256(canonical(st)).hexdigest() == snapshot['world'], ('save identity', path))
    all_assets = {}
    grain = Counter(walls=sum(v['grain'] for v in expected.values()))
    cases = [('march', st['extension']['travel']['marches']), ('convoy', st['extension']['logistics']['convoys'])]
    for kind, rows in cases:
        for row in rows:
            key = kind, row['id'], row['owner']
            journeys = row['journeys'] if kind == 'convoy' else [row]
            for stage in journeys:
                book = stage['supply']
                need(book['remaining'] + book['consumed'] + book['returned_to_cargo'] ==
                     book['loaded'] + book['received'], ('sealed book account', key, path))
                need(sum(day[1] for period in book['periods'] for day in period['days'] if day is not None)
                     == book['consumed'], ('sealed bag debits', key, path))
            all_assets[key] = journeys[-1]['supply']['remaining'], row.get('cargo')
            grain[kind + '_bags'] += all_assets[key][0]
            if kind == 'convoy':
                grain['convoy_cargo'] += row['cargo']['grain']
    need(all_assets == {(u['kind'], u['id'], u['owner']): (u['journeys'][-1]['remaining'], u['cargo'])
                        for u in snapshot['units']}, ('committed save/unit asset mismatch', path))
    return st, dict(checksum=checksum, catalog=catalog, physical_grain=dict(grain))


def old_control(file, old, receipt, boundary):
    hashes = defaultdict(sha256)
    kinds = defaultdict(Counter)
    wanted = read(old/'execution.json')
    source = sha256()
    total = sha256()
    with gzip.open(file, 'rb') as src:
        for line in src:
            row = json.loads(line)
            # Historical recorder uses a literal slash-n separator inside its digest.
            encoded = canonical(row) + bytes((92, 110))
            hashes[row['commit']].update(encoded)
            kinds[row['commit']][row['kind']] += 1
            source.update(line)
            total.update(encoded)
    need(list(hashes) == list(range(1, 73)), ('historical campaign commands missing', file))
    for current, prior in zip(receipt['commands'], wanted['commands'], strict=True):
        i = current['index']
        need(all(current[k] == prior[k] for k in ('index', 'action', 'turn', 'state', 'rng'))
             and current['ordered_history'] ==
             dict(sha256=hashes[i].hexdigest(), events=kinds[i].total(), kinds=dict(kinds[i])),
             ('B original event/world/RNG divergence', file, i))
    need(receipt['prior_bytes_sha256'] == source.hexdigest() and receipt['prior_canonical_sha256'] == total.hexdigest()
         and receipt['prior_records'] == sum(x.total() for x in kinds.values())
         and receipt['commands'][63]['state'] == boundary['world'] and receipt['commands'][63]['rng'] == boundary['rng'],
         ('old stream and boundary seal', file))
    return dict(commands=72, ordered_events=receipt['prior_records'], raw_sha256=source.hexdigest(),
                canonical_sha256=total.hexdigest(), mapping_key_order_differences=receipt['key_order_only_differences'])


def check_track(case, arm, open_path, opening, old, data, decoder, frontier, protocol_hash):
    path = data/case/arm
    save_open, open_audit = save_check(*open_path, decoder, {'scenario': '208-10', 'seed': opening['seed']})
    terminal = read(path/'terminal-assets.json')
    save_end, end_audit = save_check(path/'terminal.save.json.gz', terminal, decoder,
                                    {'scenario': '208-10', 'seed': opening['seed']})
    receipt = read(path/'receipt.json')
    world, rng = receipt['commands'][-1]['state'], receipt['commands'][-1]['rng']
    need(receipt['status'] == 'complete' and receipt['protocol_sha256'] == protocol_hash
         and receipt['observer_uninstalled'] and receipt['attempted'] == receipt['sealed'] == receipt['committed']
         and receipt['rolled_back'] == 0 and world == terminal['world'] and rng == terminal['rng'],
         ('command seal', case, arm))
    begin, stop = opening['commands']
    raw_event = path/'events.jsonl.gz'
    prior = None
    if not raw_event.exists():
        need(case in ('N2', 'N3') and arm == 'B', ('missing raw event path', case, arm))
        raw_event = old/'events.jsonl.gz'
        pointer = read(path/'ordered-events-reference.json')
        need(pointer['sha256'] == sha(raw_event), ('historical pointer', case))
        prior = old_control(raw_event, old, receipt, open_path[1])
    side = [r for r in events(path/'actual-meals.jsonl.gz') if begin <= r['commit'] <= stop]
    legacy = [r for r in events(raw_event) if begin <= r['commit'] <= stop]
    need(all(a['sequence'] < b['sequence'] for a, b in zip(legacy, legacy[1:])), ('event order', case, arm))
    by_command = defaultdict(list)
    for r in side:
        by_command[r['commit']].append(r['ordinal'])
    active_commands = [r for r in receipt['commands'] if begin <= r['index'] <= stop]
    need([r['index'] for r in active_commands] == list(range(begin, stop + 1))
         and all(by_command[r['index']] == list(range(1, r['diagnostic_rows']+1)) for r in active_commands)
         and [r['commit'] for r in legacy if r['kind'] == 'committed_command'] == list(range(begin, stop+1)),
         ('unsealed command window', case, arm))
    daily = unique((r for r in side if r['kind'] == 'actual_unit_meal'), lambda r: meal_key(r, 'unit'))
    city_losses = unique((r for r in side if r['kind'] == 'actual_city_loss'),
                         lambda r: (r['commit'], r['tick'], r['owner'], r['city']))
    opening_assets = open_path[1]
    walls = {key: dict(v) for key, v in opening_assets['walls'].items()}
    ownership = {key: v.pop('owner') for key, v in walls.items()}
    for stock in walls.values():
        stock.pop('reserves')
    # Opaque command balances of inherited observations are not used as new records.
    cargo = {u['id']: u['cargo'] for u in opening_assets['units'] if u['kind'] == 'convoy'}
    stats = Counter()
    cities = defaultdict(Counter)
    city_rows = []
    meals = []
    last_post = None
    debits, city_debits = defaultdict(deque), defaultdict(deque)
    convoy_loads = Counter()
    cargo_day_losses = Counter()
    cargo_post_losses = Counter()
    book = save_open['extension']['command_books']
    book_balance = {(book['turn'], k): (len(v['orders']), v['total'] - v['used']) for k, v in book['factions'].items()}
    for row in legacy:
        role = row['kind']
        if role == 'warehouse_error':
            raise ValueError((case, arm, row))
        if role == 'warehouse_posting':
            city, resource = row['city'], row['resource']
            before, after, delta = (row[k] for k in ('balance_before', 'balance_after', 'delta'))
            if city not in walls:
                need(resource == 'ownership' and row['category'] == 'city_created' and before is None,
                     ('unsupported new account', row))
                ownership[city], walls[city] = None, dict(grain=0, gold=0)
            need(ownership[city] == row['owner'] and
                 (last_post is None or last_post + 1 == row['posting_seq']), ('warehouse order/owner', row))
            last_post = row['posting_seq']
            if resource == 'ownership':
                need(ownership[city] == before and isinstance(after, str) and delta is None, ('owner update', row))
                ownership[city] = after
            else:
                need(walls[city][resource] == before and 0 <= after == before + delta <= LIMIT, ('warehouse stock', row))
                walls[city][resource] = after
                if row['category'] == 'march_supply.advance_unit':
                    debits[warehouse_key(row)].append(row['sequence'])
                if row['category'] == 'city_consumption':
                    city_debits[warehouse_key(row)].append(row['sequence'])
                if row['category'] == 'convoy_load':
                    convoy_loads[row['convoy_id'], city, resource] -= delta
            stats['warehouse_postings'] += 1
        elif role == 'unit_meal_settled':
            key = meal_key(row, 'unit_id')
            r = daily.pop(key)
            check_meal(r, row, debits, frontier)
            meals.append((r, row))
            label = r['unit_kind']
            for k, v in (('due', row['required_grain']), ('paid', r['paid']), ('missing', row['missing_grain']),
                         ('losses', row['losses']), ('hunger_days', row['hunger_day']), ('motion_days', r['moved'] > 0)):
                stats[label + '_' + k] += v
        elif role == 'city_meal_settled':
            key = row['commit'], row['settlement_tick'], row['owner'], row['city']
            receipt_loss = city_losses.pop(key, None)
            result = city_meal(row, receipt_loss, city_debits)
            cities[row['city']].update(result)
            city_rows.append(dict(commit=row['commit'], tick=row['settlement_tick'], city=row['city'], owner=row['owner'],
                                  population=row['population'], active=row['active_garrison'], reserves=row['reserve_troops'],
                                  before=row['grain_before_settlement'], after=row['grain_after_settlement'], **result))
        elif role == 'book_spend':
            k = row['turn'], row['owner']
            ordinal, value = book_balance.get(k, (0, row['before']))
            need(row['ordinal'] == ordinal + 1 and row['before'] == value and
                 row['amount'] > 0 and value - row['amount'] == row['after'] >= 0, ('command book', row))
            book_balance[k] = row['ordinal'], row['after']
            stats['spent_books'] += row['amount']
        elif role == 'convoy_event' and row['event'] == 'transport_departed':
            need(row['unit_id'] not in cargo, ('duplicate cargo load', row))
            cargo[row['unit_id']] = row['cargo']
            for resource, paid in (('grain', row['cargo']['grain'] + row['bag']), ('gold', row['cargo']['gold'])):
                need(convoy_loads.pop((row['unit_id'],row['source'],resource), 0) == paid,
                     ('outgoing cargo and bag lack warehouse backing', row))
        elif role == 'cargo_posting':
            ident = row['convoy']
            need(cargo[ident] == row['before'] and min(row['after'].values()) >= 0, ('cargo custody', row))
            cargo[ident] = row['after']
            if row['operation'] in ('route_loss', 'incident_loss', 'weather_loss'):
                cargo_post_losses[ident] += row['before']['grain'] - row['after']['grain']
        elif role == 'convoy_grain_daily':
            need(row['cargo_before'] - row['route_loss'] - row['incident_loss'] - row['cargo_to_bag']
                 == row['cargo_after'] >= 0, ('convoy daily cargo', row))
            cargo_day_losses[row['convoy']] += row['route_loss'] + row['incident_loss']
        elif role == 'road_battle_route_settled':
            for v in row['settlement']:
                need(v['grain'] == v['stored'] + v['lost'] + v.get('in_transit', 0), ('battle transfer', row))
        elif role == 'road_march_transition':
            if row['action'] in RECEIVED:
                need(row['bag'] == row['stored_grain'] and not row['discarded_grain'], ('city receipt', row))
            elif row['action'] == 'return_successor':
                need(row['predecessor']['bag'] == row['bag'] and row['predecessor']['unit_id'] == row['unit_id'],
                     ('return custody', row))
        elif role == 'convoy_terminal':
            r = row['cargo_receipt']
            need(r['cargo_dispatched'] + r['cargo_received'] ==
                 (r['cargo_rations'] + r['cargo_route_loss'] + r['cargo_weather_loss'] + r['cargo_delivered']
                  + r['cargo_returned'] + r['cargo_abandoned'] + r['cargo_remaining']),
                 ('closed convoy cargo account', row))
            stats['cargo_abandoned'] += row['cargo_receipt']['cargo_abandoned']
        elif role == 'ai_sortie':
            stats['ai_sorties'] += 1
    need(not daily and not city_losses and not any(debits.values()) and not any(city_debits.values()) and not convoy_loads,
         ('unmatched real payment', case, arm, len(daily), len(city_losses)))
    need(cargo_post_losses == cargo_day_losses, ('cargo daily/posting loss reconciliation', case, arm))
    stats['cargo_grain_lost'] = (cargo_day_losses.total() + stats['cargo_abandoned'])
    need({k: dict(v, owner=ownership[k]) for k, v in walls.items()}
         == {k: {f: v[f] for f in ('owner', 'gold', 'grain')} for k, v in terminal['walls'].items()},
         ('warehouses do not close to commit', case, arm))
    need(all(cargo[u['id']] == u['cargo'] for u in terminal['units'] if u['kind'] == 'convoy'),
         ('open cargo does not close', case, arm))
    # command_assets is taken after all final same-commit transfers and bookings.
    close_assets = next(row['units'] for row in reversed(legacy) if row['kind'] == 'command_assets')
    need({(r['unit_kind'], r['unit_id'], r['owner']): (r['bag'], r['cargo'], r['clock']) for r in close_assets}
         == {(u['kind'], u['id'], u['owner']): (u['journeys'][-1]['remaining'], u['cargo'], u['journeys'][-1]['tick'])
             for u in terminal['units']}, ('open asset journal/actual save', case, arm))
    battles = unique((r for r in legacy if r['kind'] == 'battle_settled'), lambda r: r['record']['details']['battle_id'])
    stats['battles'] = len(battles)
    stats['open_marches'] = sum(u['kind'] == 'march' for u in terminal['units'])
    stats['open_convoys'] = sum(u['kind'] == 'convoy' for u in terminal['units'])
    stats['open_march_returns'] = sum(u['kind'] == 'march' and u['returning'] for u in terminal['units'])
    stats['open_convoy_returns'] = sum(u['kind'] == 'convoy' and u['returning'] for u in terminal['units'])
    stats['node_meals_observed'] = sum('node' in q for q, _ in meals)
    stats['new_ordinary_tasks'] = sum(r['kind'] == 'road_march_transition' and r['action'] == 'departed'
                                      and r['unit_kind'] == 'march' for r in legacy)
    stats['city_shortage'] = sum(r['missing'] for r in cities.values())
    return dict(case=case, arm=arm, counts=stats, city_totals=cities, city_rows=city_rows, meals=meals, legacy=legacy,
                receipt=receipt, opening=opening_assets, terminal=terminal, history=prior,
                audit=dict(open=open_audit, end=end_audit, warehouses=len(walls), verified_meals=len(meals),
                           checked_city_meals=len(city_rows), source_effects=receipt['engine']))


def form(owner, people, source, target, path):
    return owner, tuple(sorted(map(str, people))), source, target, tuple(path)


def outbound_identity(unit):
    j = unit['journeys'][0]
    return form(unit['owner'], unit['officers'], j['source'], j['target'], j['path']), j['start'], 'departed'


def departure_identity(row):
    return form(row['owner'], [p['id'] for p in row['people']], row['source'], row['original_target'], row['path']), row['clock'], row['action']


def journeys(result):
    stops = {}
    reached = set()
    ongoing = {}
    index = defaultdict(list)
    stocks = result['counts']
    transitions = defaultdict(list)
    for u in result['opening']['units']:
        if u['kind'] != 'march':
            continue
        j = u['journeys'][-1]
        k = u['owner'], u['id'], j['start'], j['source'], j['target']
        if u['start_phase'] == 'outbound':
            stops[k] = [j['previous_zero_days'], j['tick']]
            if j['reached']:
                reached.add(k)
        if u['start_phase'] == 'outbound':
            ongoing[u['owner'], u['id']] = outbound_identity(u)
            index[outbound_identity(u)].append(u['id'])
    for r in result['legacy']:
        if r['kind'] != 'road_march_transition' or r['unit_kind'] != 'march':
            continue
        key = r['owner'], r['unit_id']
        transitions[key].append(r)
        if r['action'] in CREATED:
            ident = departure_identity(r)
            index[ident].append(r['unit_id'])
            ongoing[key] = ident
    tracks = defaultdict(lambda: dict(rows=[], fed_wait=0, stalled=0, ends=[], receipts=[], returns=[]))
    for meal, r in result['meals']:
        if meal['unit_kind'] != 'march':
            continue
        key = meal['owner'], meal['unit']
        j = (*key, meal['start'], meal['source'], meal['target'])
        track = tracks[key]
        track['rows'].append((meal, r))
        if meal['status'] != 'outbound' or j in reached:
            continue
        previous, tick = stops.get(j, (0, meal['tick']-1))
        need(not previous or tick + 1 == meal['tick'], ('gap in inherited zero-motion days', result['case'], j, tick, meal['tick']))
        streak = 0 if meal['moved'] else previous + 1
        stops[j] = [streak, meal['tick']]
        counted = streak >= 5
        fed = counted and not r['hunger_day']
        stocks['stalled'] += counted
        stocks['fed_stalled'] += fed
        track['stalled'] += counted
        track['fed_wait'] += fed
        if r['reached_route_endpoint']:
            reached.add(j)
            track['ends'].append((r['source'],r['target'],r['tick']))
            stocks['outbound_endpoints'] += 1
    final = {(u['owner'], u['id']): u for u in result['terminal']['units'] if u['kind'] == 'march'}
    for key in tracks.keys() | ongoing.keys() | transitions.keys():
        track = tracks[key]
        track['identity'] = ongoing.get(key)
        for r in transitions[key]:
            if r['action'] in RECEIVED:
                track['receipts'].append((r['action'], r['city'], r['tick']))
            if r['action'] == 'return_successor':
                track['returns'].append((r['city'], r['tick'], r['target'], r['bag']))
        track['open'] = final.get(key)
        track['transitions'] = transitions[key]
        track['retreat_requests'] = [r['tick'] for r, _ in track['rows'] if r['retreat_after'] and not r['retreat_before']]
        track['unexplained'] = (track['open'] is None and not any(r['action'] not in CREATED for r in transitions[key])
                                and bool(track['rows']) and not bool(result['terminal']['open_battle']))
    return tracks, index


def track_summary(ident, track):
    r = track['rows']
    return dict(owner=ident[0], local_unit_id=ident[1], identity=track['identity'], days=len(r),
                missing=sum(e['missing_grain'] for _, e in r), losses=sum(e['losses'] for _, e in r),
                meals_paid=sum(e['paid_grain'] for _, e in r), stalled=track['stalled'], fed_wait=track['fed_wait'],
                motion_days=sum(q['moved'] > 0 for q, _ in r), ends=track['ends'], receipts=track['receipts'],
                returns=track['returns'], retreat_requests=track['retreat_requests'], open=track['open'],
                last_actions=[v['action'] for v in track['transitions']], unexplained=track['unexplained'])


def paired_ids(b, c):
    for ident in sorted(b.keys() | c.keys(), key=canonical):
        left,right = b.get(ident, []), c.get(ident, [])
        kind = ('ambiguous' if max(len(left), len(right)) > 1 else
                'common' if left and right else 'only_B' if left else 'only_C')
        yield ident, kind, left, right


def find_focus(result, tracks, case, settings):
    if case in MATCH:
        forms = MATCH[case]
    else:
        f = settings['formation']
        forms = form(f['owner'], f['officers'], f['source'], f['target'], f['path'])
    matches = [(k, t) for k, t in tracks.items() if t['identity'] and t['identity'][0] == forms]
    if not matches:
        return dict(status='absent', identity=forms, no_same_number_match=True), []
    need(len(matches) == 1, ('ambiguous focus semantic identity', case, result['arm'], [k for k, _ in matches]))
    key, trace = matches[0]
    focus = track_summary(key, trace)
    focus['status'] = 'open' if trace['open'] else 'end_recorded' if not trace['unexplained'] else 'unconfirmed'
    segment = settings.get('segment')
    if segment:
        original = [(r, e) for r, e in trace['rows'] if r['status'] == 'outbound'
                    and r['source'] == forms[2] and r['target'] == forms[3] and r['tick'] >= segment['minimum_tick']]
        focus['original_segment'] = dict(first=original[0][0]['tick'], last=original[-1][0]['tick'],
            path=original[-1][0]['route'], last_node=original[-1][0]['city'], first_node=original[0][0]['city'],
            endpoint=next((r['tick'] for r, e in original if e['reached_route_endpoint']), None),
            required=sum(e['required_grain'] for _, e in original), paid=sum(e['paid_grain'] for _, e in original),
            missing=sum(e['missing_grain'] for _, e in original), losses=sum(e['losses'] for _, e in original))
    return focus, [dict(r, legacy_sequence=e['sequence'], due=e['required_grain'], missing=e['missing_grain'],
                        losses=e['losses'], endpoint=e['reached_route_endpoint']) for r, e in trace['rows']]


def timing(case, path, controls, protocol_hash):
    results = {}
    for arm in ('B','C'):
        receipt = read(path/f'performance-{case}-{arm}.json')
        opening = path/'boundary-64.save.json.gz'
        expect = next(v for v in controls[arm]['receipt']['commands'] if v['index'] == 65)
        rows = receipt['samples']
        need(receipt['status'] == 'complete' and receipt['committed'] == receipt['sealed'] == len(rows) == 7
             and receipt['frozen'] == protocol_hash and receipt['input_sha256'] == sha(opening)
             and sum(r['warmup'] for r in rows) == 1 and rows[0]['warmup']
             and all(r['world'] == expect['state'] and r['rng'] == expect['rng'] for r in rows),
             ('timings from one exact boundary', case, arm))
        scale = 2**20 if receipt['rss_unit'] == 'bytes' else 2**10
        results[arm] = dict(cpu=median(r['cpu'] for r in rows[1:]), wall=median(r['wall'] for r in rows[1:]),
                            peak_rss_mib=max(r['rss_raw'] for r in rows)/scale, world=rows[0]['world'])
    b,c = results.values()
    ratio, delta = c['cpu']/b['cpu'], c['peak_rss_mib']-b['peak_rss_mib']
    return dict(arms=results, cpu_ratio=ratio, rss_delta_mib=delta, passed=ratio <= 1.3 and delta <= 128)


def convoy_metrics(result):
    rows = defaultdict(Counter)
    definitions = {}
    opened = {u['id']:u for u in result['opening']['units'] if u['kind']=='convoy'}
    closed = {u['id']:u for u in result['terminal']['units'] if u['kind']=='convoy'}
    endings = {}
    for meal, r in result['meals']:
        if meal['unit_kind'] == 'convoy':
            ident = meal['unit']
            rows[ident].update(due=r['required_grain'], paid=r['paid_grain'], missing=r['missing_grain'],
                               hunger_losses=r['losses'], positive_days=bool(meal['moved']),
                               physical_endpoints=int(r['reached_route_endpoint']))
    for row in result['legacy']:
        kind = row['kind']
        if kind == 'convoy_departure':
            definitions[row['id']] = row
        elif kind == 'convoy_terminal':
            endings[row['id']] = row
        elif kind == 'convoy_grain_daily':
            rows[row['convoy']].update(route_grain_loss=row['route_loss'], weather_grain_loss=row['incident_loss'],
                                        cargo_rations=row['cargo_to_bag'])
        elif kind == 'convoy_delivery':
            rows[row['id']]['delivered'] += row['cargo']['grain']
    all_totals = ('due','paid','missing','hunger_losses','positive_days','physical_endpoints','route_grain_loss',
                  'weather_grain_loss','cargo_rations','delivered')
    for ident in sorted(rows.keys()|definitions.keys()|opened.keys()|closed.keys()|endings.keys()):
        first, start, close, end = (d.get(ident) for d in (definitions,opened,closed,endings))
        if first:
            lineage = form(first['owner'], first['officers'], first['source'], first['target'], first['path'])
        else:
            need(start is not None, ('transport absent from opening and departure', result['case'], ident))
            lineage = outbound_identity(start)[0]
        yield dict(case=result['case'], arm=result['arm'], local_convoy=ident, identity=lineage,
                   opening_custody=start, departure_commit=first['commit'] if first else None,
                   end_outcome=end['outcome'] if end else None, end_tick=end['end_tick'] if end else None,
                   legal_city=end['city'] if end else None, closing_custody=close, field_state='open' if close else 'closed',
                   **{k:rows[ident][k] for k in all_totals})


def negative_receipts(result, path, decoder, frontier):
    row,event = next((row,event) for row,event in result['meals'] if row.get('node') and row['refill']['actual_received_grain'])
    f = row['refill']
    p = row['commit'], row['tick'], row['owner'], row['city'], f['warehouse_before'], f['warehouse_after']
    posts = defaultdict(deque,{p:deque([row['ledger_anchor']])})
    # Each edit is applied to a copy of a real archived row, never to a save/replay.
    def rejection(name, call):
        try:
            call()
        except ValueError as exc:
            return dict(check=name, reason=str(exc)[:220])
        raise ValueError(('unrecognized audit corruption', name))

    check_meal(row, event, posts, frontier)
    samples = [rejection('duplicate same warehouse debit',lambda: check_meal(row,event,posts,frontier))]
    samples.append(rejection('wrong task',lambda: check_meal(row,dict(event, unit_id=event['unit_id']+1),
                                                             defaultdict(deque),frontier)))
    samples.append(rejection('changed post-meal credit', lambda: check_meal(dict(row,after_credit=row['after_credit']+1),
                                                                           event,defaultdict(deque),frontier)))
    for field, label in (('day','incorrect protected meal date'), ('booking','duplicate reservation balance')):
        changed = deepcopy(row)
        if field == 'day':
            changed['node']['city_meal']['month'] += 1
        else:
            changed['node']['other'] += 1
        samples.append(rejection(label,lambda: check_meal(changed,event,defaultdict(deque,{p:deque([row['ledger_anchor']])}),
                                                          frontier)))
    snapshot = deepcopy(result['opening'])
    snapshot['walls'].pop(next(iter(snapshot['walls'])))
    samples.append(rejection('missing opening warehouse',lambda: save_check(path,snapshot,decoder,
                                                                            dict(scenario='208-10',seed=2026))))
    return samples


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('engine', type=Path)
    parser.add_argument('original_archive', type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(args.engine/'tools/economy-balance'))
    from v305_verify import read_save

    protocol = ROOT/'summary/checks/protocol.json'
    protocol_hash = sha(protocol)
    plan = read(protocol)
    runtime_handoff = audit_dependency_paths(args, plan)
    for p, digest in plan['original_files'].items():
        need(sha(args.original_archive/p) == digest, ('original archive bytes', p))
    scenario = args.engine/'game/data/campaigns/208-10.json'
    need(sha(scenario) == plan['scenario_inputs']['game/data/campaigns/208-10.json'], 'dated frontier input')
    frontier = read(scenario).get('frontier_outposts', {})
    archive = ROOT/'raw'
    tabledir = ROOT/'summary/data'
    tabledir.mkdir(exist_ok=True)
    effects = {}
    city_output, meal_output, task_output, raw_focus, snapshots, audits, task_pairs = [], [], [], [], [], [], []
    before_after_city = []
    transport = []
    negatives = []
    global_issues = []
    target_improvements = 0
    for case, settings in plan['windows'].items():
        path = archive/case
        original = args.original_archive/'raw'/f'{case}-on'
        complete = case in ('N2','N3')
        if complete:
            start_paths = {'B': path/'boundary-64-assets.json', 'C': path/'C-window-opening-assets.json'}
            saved = path/'boundary-64.save.json.gz'
            observer = read(path/'boundary-64-observer.json')
            need(observer['source'] == observer['fork'], ('observer fork identity differs', case))
        else:
            start_paths = {k: path/(v+'-opening-assets.json') for k,v in (('B','B'), ('C','C-window'))}
            saved = original/f'boundary-{settings["start"]}.save.json.gz'
        b,c = (read(start_paths[k]) for k in ('B','C'))
        need({k:v for k,v in b.items() if k not in ('world','rule')} ==
             {k:v for k,v in c.items() if k not in ('world','rule')}
             and b['army_rule'] == c['army_rule'] == 306 and b['rule'] is None and c['rule'] == 3062,
             ('opening mismatch', case))
        # Shared physical checkpoint: B/C have the same assets; the recorded
        # runner proves the common derivations (306 or 3062) before any command.
        declared_world = b['world'] if complete else read(original/'execution.json')['prefix']['boundary']['world']
        common = dict(b, world=declared_world)
        window = dict(seed=settings['seed'], commands=settings['local'] if complete else settings['commands'])
        runs = {k: check_track(case, arm, (saved, common), window, original, archive, read_save, frontier, protocol_hash)
                for k,arm in (('B','B'),('C','C-window'))}
        if not complete:
            old_receipt = read(original/'execution.json')
            compare = runs['B']['receipt']['commands']
            need(all(all(row[k] == old_receipt['commands'][row['index']-1][k]
                     for k in ('action','turn','state','rng')) for row in compare), ('fixed original trajectory',case))
            runs['B']['history'] = dict(commands=len(compare), world_and_rng_exact=True,
                                        start_sha256=sha(saved), old_execution_sha256=sha(original/'execution.json'))
        by_arm, paired, target, perf = {}, {}, {}, None
        for arm, result in runs.items():
            result['opening'] = b if arm == 'B' else c
            tracks, paired[arm] = journeys(result)
            focus, rows = find_focus(result, tracks, case, settings)
            by_arm[arm] = dict(counts=dict(result['counts']), tracked=focus, history=result['history'],
                           open_requests=len(result['terminal']['observed_open_requests'])
                           if result['terminal']['observed_history_available'] else None,
                           open_route_missions=len(result['terminal']['route_responsibilities'].get('missions',{})))
            raw_focus.extend(dict(case=case, arm=arm, **row) for row in rows)
            task_output.extend(dict(case=case, arm=arm, **track_summary(k, row)) for k, row in sorted(tracks.items()))
            city_output.extend(dict(case=case, arm=arm, **row) for row in result['city_rows'])
            audits.append(dict(case=case, arm=arm, **result['audit']))
            transport.extend(convoy_metrics(result))
            opening_units = result['opening']['units']
            snapshots.append(dict(case=case, arm=arm, open_march_count=sum(u['kind']=='march' for u in opening_units),
                                  open_convoy_count=sum(u['kind']=='convoy' for u in opening_units),
                                  rng=result['opening']['rng'], world=result['opening']['world'],
                                  carried_requests_known=result['opening']['observed_history_available']))
            for row,event in result['meals']:
                if 'node' in row or row['refill'] or event['reached_route_endpoint']:
                    meal_output.append(dict(case=case, arm=arm, **row, event=event))
        for ident, label, left, right in paired_ids(paired['B'], paired['C']):
            task_pairs.append(dict(case=case, identity=ident, population=label, B=left, C=right))
        base, new = runs['B'], runs['C']
        changed_cities = {}
        issues = []
        strict = []
        for city in sorted(base['city_totals'].keys() | new['city_totals'].keys()):
            cb,cc = (x['city_totals'].get(city, Counter()) for x in runs.values())
            values = {key: [cb[key],cc[key]] for key in (*CITY_COSTS, 'due','paid')}
            meal_counts = [sum(s['city']==city for s in x['city_rows']) for x in runs.values()]
            before_after_city.append(dict(case=case, city=city, B_settlements=meal_counts[0], C_settlements=meal_counts[1],
                **{f'{arm}_{k}':v for k,pair in values.items() for arm,v in zip(('B','C'),pair)}))
            if any(x != y for x,y in values.values()) or city == settings.get('target'):
                changed_cities[city] = values
            for col in CITY_COSTS:
                if cc[col] > cb[col]:
                    issues.append(dict(kind='city_worsened', city=city, metric=col, B=cb[col], C=cc[col]))
                if city == settings.get('target') and cc[col] < cb[col]:
                    strict.append(col)
        if strict:
            target_improvements += 1
        for k in (*UNIT_COSTS, 'stalled'):
            vb,vc = base['counts'][k], new['counts'][k]
            if vc > vb:
                issues.append(dict(kind='cost_worsened', metric=k, B=vb, C=vc))
        left_tasks = unique((r for r in task_output if r['case'] == case and r['arm'] == 'B' and r['identity']
                             and len(paired['B'][r['identity']]) == 1), lambda r: r['identity'])
        for new_task in (r for r in task_output if r['case'] == case and r['arm'] == 'C'):
            original_task = left_tasks.get(new_task['identity'])
            if new_task['unexplained'] and not (original_task and original_task['unexplained']):
                issues.append(dict(kind='candidate_task_unexplained', owner=new_task['owner'], unit=new_task['local_unit_id']))
            if new_task['fed_wait'] and (original_task is None or not original_task['stalled']):
                issues.append(dict(kind='new_fed_stall', owner=new_task['owner'], unit=new_task['local_unit_id'],
                                   days=new_task['fed_wait'], identity=new_task['identity']))
        if complete:
            perf = timing(case, path, runs, protocol_hash)
            target = changed_cities[settings['target']]
            if case == 'N2':
                negatives = negative_receipts(new, saved, read_save, frontier)
        else:
            a = by_arm['B']['tracked']['original_segment']
            n = by_arm['C']['tracked'].get('original_segment')
            segment = settings['segment']
            need(a['first'] == segment['minimum_tick'] and a['first_node'] == segment['node']
                 and a['endpoint'] == segment['control_last_meal'], ('fixed local control lost original endpoint', case))
            if n is None or n['endpoint'] is None or any(n[k] > a[k] for k in ('missing','losses')):
                issues.append(dict(kind='protected_formation', B=a, C=n))
        b_commands = [row for row in base['receipt']['commands'] if row['index'] >= window['commands'][0]]
        c_commands = new['receipt']['commands']
        first_rng = next((q['index'] for p,q in zip(b_commands,c_commands,strict=True) if p['rng']!=q['rng']), None)
        # Discount the reloaded API revision and the refill estimate fields.
        # A changed estimate with identical actual draw has no treasury effect.
        first_event = next((dict(B=p, C=q) for p,q in zip(base['legacy'],new['legacy'])
                            if actual_event(p) != actual_event(q)),None)
        if first_event is None:
            left, right = base['legacy'], new['legacy']
            if len(left) != len(right):
                first_event = dict(B=left[len(right)] if len(left) > len(right) else None,
                                   C=right[len(left)] if len(right) > len(left) else None)
        effects[case] = dict(arms=by_arm, target_city=target, targets_strict=strict,
                             actual_city_differences=changed_cities, effect_blockers=issues, performance=perf,
                             first_rng_difference_command=first_rng, first_ordered_event_difference=first_event)
        global_issues.extend(dict(case=case, **issue) for issue in issues)
    if not target_improvements:
        global_issues.append(dict(kind='neither_target_strictly_improved'))
    entered = [json.loads(line) for line in (archive/'entered-advances.jsonl').read_text().splitlines()]
    counts = Counter(r['run'] for r in entered)
    expected = {'N2-B': 72,'N3-B': 72,'N2-C-local': 8,'N3-C-local': 8,
                '190-B': 4,'190-C-window': 4,'219-B': 3,'219-C-window': 3}
    expected |= {f'performance-{case}-{arm}':7 for case in ('N2','N3') for arm in ('B','C')}
    need(counts == expected and len(entered) <= plan['traffic_budget']['hard'] and
         all([r['call_in_track'] for r in entered if r['run']==k] == list(range(1,v+1)) for k,v in expected.items()),
         'actual advancement count differs from sealed fixed windows and timings')
    status = 'rejected' if global_issues else 'passed'
    write_csv(tabledir/'city-meals.csv', city_output)
    write_csv(tabledir/'city-window-comparison.csv', before_after_city)
    write_csv(tabledir/'outbound-journeys.csv', task_output)
    write_csv(tabledir/'paired-semantics.csv', task_pairs)
    write_csv(tabledir/'focus-meals.csv', raw_focus)
    write_csv(tabledir/'opening-state-index.csv', snapshots)
    write_csv(tabledir/'transport-custody.csv', transport)
    write_csv(tabledir/'arm-totals.csv', [dict(case=case, arm=k, **v['counts'])
                                         for case,result in effects.items() for k,v in result['arms'].items()])
    write_json(tabledir/'reconciled-asset-index.json', audits)
    write_json(ROOT/'summary/checks/negative-receipts.json', negatives)
    with (tabledir/'node-and-endpoint-events.jsonl.gz').open('wb') as file, gzip.GzipFile(
            filename='', fileobj=file, mode='wb', mtime=0) as out:
        for row in meal_output:
            out.write(canonical(row)+b'\n')
    write_json(ROOT/'summary/checks/effects.json', dict(
        protocol_sha256=protocol_hash, local_effect=status,
        bounded_natural_screen='not_run' if status=='rejected' else 'awaiting_natural_execution',
        full_economic_admission='not_evaluated', v306_original='rejected',
        cases=effects, local_blockers=global_issues, technical_performance=all(effects[k]['performance']['passed']
        for k in ('N2','N3')), advancement=dict(entered=len(entered), committed=len(entered), sealed=len(entered),
        failed=0, retries=0, rollbacks=0, by_run=dict(counts)), verified_open_and_terminal_assets=True,
        runtime_handoff=runtime_handoff))
    print(json.dumps(dict(local=status, blockers=len(global_issues), advanced=len(entered),
        timing={k:effects[k]['performance']['cpu_ratio'] for k in ('N2','N3')}), ensure_ascii=False))


if __name__ == '__main__':
    main()
