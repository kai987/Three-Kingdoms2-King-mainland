"""Attribute N2 cargo from sealed openings, ordered postings and legal dispositions."""
from collections import Counter, defaultdict

from v305_verify import read_save
from v3071_inputs import canonical, read, require
from v3071_n3 import unique, window_rows


FIELDS = ('grain', 'gold', 'reserves', 'treasure')
KEY_FIELDS = ('owner', 'departure_turn', 'original_officers', 'source', 'original_target',
              'purpose', 'semantic_relief_target')
LOSS_SCALE = 10_000_000
DAY_WORK = 644_000
SPECIAL = frozenset(('army', 'road_relief', 'convoy_relief'))


def amounts(row):
    require(set(row) == set(FIELDS) and all(type(n) is int and n >= 0 for n in row.values()), row)
    return {key: row[key] for key in FIELDS}


def ticks(section):
    return (section['turn'] - 1) * 10


def leg_overlap(daily, route):
    if not route or not all('days' in leg for leg in route):
        return None
    total = sum(leg['days'] for leg in route) * DAY_WORK
    left, right = total - daily['start_work'], total - daily['end_work']
    require(0 <= left <= right <= total and right - left == daily['moved'], ('convoy work', daily))
    start = 0
    parts = []
    for leg in route:
        end = start + leg['days'] * DAY_WORK
        work = min(end, right) - max(start, left)
        if work > 0 or left == right and start < left < end:
            parts.append(dict(id=leg['id'], from_city=leg['from'], to_city=leg['to'], actual_work=max(work, 0)))
        start = end
    return parts


def weather_amount(posting, weather, previous):
    a, b = posting['before']['grain'], posting['after']['grain']
    rate = weather['rate']
    require(a == weather['grain'] and 0 <= previous < LOSS_SCALE and previous == weather['previous_credit']
            and type(rate) is int and rate > 0, ('weather inputs', posting, weather))
    whole, fraction = divmod(a * rate + previous, LOSS_SCALE)
    require(a - b == weather['lost'] == min(a, whole), ('weather cargo formula', weather))
    require(0 <= weather['base_loss'] <= weather['lost']
            and weather['weather_extra_loss'] == weather['lost'] - weather['base_loss'],
            ('weather split is explanatory only', weather))
    return fraction


def purpose(row):
    for field, label in (('transshipment', 'transshipment'), ('strategic', 'strategic'),
                         ('regional', 'regional'), ('relief', 'army'),
                         ('convoy_relief', 'convoy_relief'), ('road_relief', 'road_relief')):
        if field in row:
            return label
    return 'army' if row.get('target_march') is not None else 'ordinary'


def identity(row):
    return {field: row.get(field) for field in KEY_FIELDS}


def semantic_armies(opening, records):
    tasks = {(r['owner'], r['id']): r['original_identity'] for r in opening['units'] if r['kind'] == 'march'}
    types = {(r['owner'], r['unit_id']): r['mission_kind']
             for r in records if r['kind'] == 'v307_created_kind'}
    for r in records:
        if r['kind'] != 'road_march_transition' or r['action'] not in ('departed', 'battle_return_departed'):
            continue
        key = r['owner'], r['unit_id']
        kind = types.get(key, 'battle_return' if r['action'] == 'battle_return_departed' else None)
        if kind is not None:
            tasks[key] = [r['owner'], r['clock'], sorted((p['id'] for p in r['people']), key=canonical),
                          r['source'], r['original_target'], kind]
    return {key: value[:5] + [value[-1]] for key, value in tasks.items()}


def add_item(arm, meta, convoy, cargo, record, routes, phase, loss_credit):
    return dict(arm=arm, id=convoy, **meta, creation=record, initial_cargo=amounts(cargo),
                starting_cargo=amounts(cargo), route_at_start=routes,
                opening_phase=phase, opening_loss_credit=loss_credit, closing_loss_credit=loss_credit,
                balances=amounts(cargo), amounts_by_operation={}, events=[], lifecycle=[], days=Counter(),
                weather_loss_component=0)


def arm_ledger(original, case, arm, config):
    directory = original / f'raw/local/{case}/{arm}'
    opening, _, _ = read_save(directory / 'opening.save.json.gz')
    closing, _, _ = read_save(directory / 'terminal.save.json.gz')
    raw = window_rows(original, case, arm)
    frozen = config['local_window']
    sequences = [r['sequence'] for r in raw]
    require(sequences == sorted(set(sequences)) and sorted({r['commit'] for r in raw}) ==
            list(range(frozen[0], frozen[1] + 1)), ('sealed order', case, arm))
    opening_convoys = opening['extension']['logistics']['convoys']
    live = {(r['owner'], r['id']): r for r in closing['extension']['logistics']['convoys']}
    semantic = semantic_armies(read(directory / 'opening-assets.json'), raw)
    items, quotes, waypoints, final, accounts, out = {}, {}, {}, {}, {}, []
    weather, daily = defaultdict(list), defaultdict(list)
    expected_weather = set()
    for row in raw:
        kind = row['kind']
        if kind == 'convoy_weather_cargo':
            weather[row['owner'], row['unit_id'], row['commit'], row['tick']].append(row)
            expected_weather.add(row['sequence'])
        if kind == 'convoy_grain_daily':
            daily[row['owner'], row['convoy'], row['commit'], row['tick'], row['journey']].append(row)
    for r in opening_convoys:
        key = r['owner'], r['id']
        first = r['journeys'][0]
        kind = purpose(r)
        target = r.get('target_march')
        relief = semantic.get((r['owner'], target)) if kind in ('road_relief', 'army') else (
            None if kind == 'convoy_relief' else [])
        meta = dict(owner=r['owner'], departure_turn=first.get('departure_turn'),
                    original_officers=sorted(r['original_officers'], key=canonical),
                    source=r['source'], original_target=r['original_target'], purpose=kind,
                    semantic_relief_target=relief)
        require(first['target'] == r['original_target'] and first['source'] == r['source'],
                ('saved origin', key))
        path = list(first['quote']['path'])
        route = [leg['id'] for leg in first['quote']['routes']]
        it = add_item(arm, meta, r['id'], r['cargo'], None, dict(path=path, routes=route),
                      r['status'], r['cargo_loss_remainder'])
        it['initial_cargo'] = amounts(r['initial_cargo'])
        it['opening_fingerprint'] = canonical(r)
        it['opening_departure_tick'] = first['supply']['start_tick']
        items[key] = it
        for index, journey in enumerate(r['journeys']):
            quotes[key, index] = journey['quote']['routes']
            waypoints[key, index] = [leg['id'] for leg in quotes[key, index]]
    id_to_key = {r[1]: r for r in items}
    returns = {(r['owner'], r['unit_id'], r['commit'], r['clock']): r for r in raw
               if r['kind'] == 'convoy_event' and r['event'] == 'transport_returned'
               and r['reason'] in ('returned', 'no_friendly_city')}
    warehouses = [r for r in raw if r['kind'] == 'warehouse_posting' and r['category'] == 'convoy_receipt']

    for r in raw:
        kind = r['kind']
        if kind == 'convoy_departure':
            key = r['owner'], r['id']
            require(r['id'] not in id_to_key, ('reused local convoy', key))
            creation = unique((e for e in raw if e['kind'] == 'convoy_event' and e['owner'] == key[0]
                               and e['unit_id'] == key[1] and e['event'] == 'transport_departed'
                               and e['commit'] == r['commit']), ('matching actual departure', key))
            require(creation['sequence'] < r['sequence'] and creation['cargo'] == r['cargo']
                    and creation['clock'] == ticks(r), ('departure', key))
            meta = dict(owner=r['owner'], departure_turn=r['turn'],
                        original_officers=sorted(r['officers'], key=canonical),
                        source=r['source'], original_target=r['target'], purpose=r['purpose'],
                        semantic_relief_target=None if r['purpose'] in SPECIAL else [])
            items[key] = add_item(arm, meta, r['id'], r['cargo'], r, dict(path=r['path'], routes=r['route_ids']),
                                  'outbound', 0)
            items[key]['opening_departure_tick'] = creation['clock']
            id_to_key[r['id']] = key
            quotes[key, 0] = r['legs']
            waypoints[key, 0] = r['route_ids']
            continue
        if kind in ('convoy_event', 'convoy_reroute', 'convoy_delivery', 'convoy_terminal'):
            convoy = r.get('unit_id', r.get('id'))
            key = id_to_key.get(convoy)
            if key is None:
                require(kind == 'convoy_event' and r['event'] == 'transport_departed', ('orphan convoy event', r))
                continue
            it = items[key]
            it['lifecycle'].append(r)
            if kind == 'convoy_reroute':
                index = max(k[1] for k in waypoints if k[0] == key) + 1
                waypoints[key, index] = r['route']
            if kind == 'convoy_terminal':
                require(key not in final, ('repeated terminal', key))
                final[key] = r
            continue
        if kind == 'convoy_grain_daily':
            it = items[r['owner'], r['convoy']]
            it['days'][r['phase']] += 1
            if r['reason'] is not None:
                it['days']['reason:' + r['reason']] += 1
            continue
        if kind != 'cargo_posting':
            continue
        key = r['owner'], r['convoy']
        require(key in items and key not in final, ('posting without live convoy', r))
        it = items[key]
        op = r['operation']
        start, end = amounts(r['before']), amounts(r['after'])
        require(it['balances'] == start, ('cargo chain broken', r, it['balances']))
        it['balances'] = end
        delta = {k: end[k] - start[k] for k in FIELDS}
        total = it['amounts_by_operation'].setdefault(op, Counter())
        total.update(delta)
        reference = r.get('reference') or {}
        journey = reference.get('journey')
        if journey is None:
            journey = max((idx for ident, idx in waypoints if ident == key), default=None)
        route = quotes.get((key, journey))
        elapsed = daily[key[0], key[1], r['commit'], r['tick'], journey] if journey is not None else []
        detail = dict(r, arm=arm, original_identity=identity(it), journey=journey,
                      route=waypoints.get((key, journey)), delta=delta,
                      loss=-delta['grain'] if op in config['cargo']['loss_operations'] else 0,
                      daily=None, physical_legs=None, weather=None)
        if op == 'route_loss':
            w = unique(weather[key[0], key[1], r['commit'], r['tick']], ('weather applied', key))
            day = unique(elapsed, ('physical day', key))
            require(w['sequence'] < r['sequence'] < day['sequence'] and day['route_loss'] == detail['loss'],
                    ('weather/post/day order', r, w['sequence'], day['sequence']))
            it['closing_loss_credit'] = weather_amount(r, w, it['closing_loss_credit'])
            it['weather_loss_component'] += w['weather_extra_loss']
            expected_weather.remove(w['sequence'])
            detail.update(daily=day, physical_legs=leg_overlap(day, route), weather=w)
            require(detail['loss'] >= 0 and all(delta[k] == 0 for k in FIELDS[1:]), ('non-grain route loss', r))
        elif len(elapsed) == 1 and op not in ('bag_return', 'rations', 'delivered'):
            detail.update(daily=elapsed[0], physical_legs=leg_overlap(elapsed[0], route))
        it['events'].append(detail)
        out.append(detail)
    require(not expected_weather, ('weather stream postings missing', arm, expected_weather))
    require(set(items) == set(live) | set(final) and not set(live) & set(final),
            ('unaccounted convoy existence', arm, set(items) - set(live) - set(final)))
    for key, it in items.items():
        previous = it.pop('balances')
        end = live.get(key)
        if end is not None:
            require(previous == amounts(end['cargo']) and it['closing_loss_credit'] == end['cargo_loss_remainder'],
                    ('terminal save disagrees', key))
            disposal = dict(status='in_terminal_save', saved=previous, returned=None, disposition=None)
            accounts[key] = disposal
            continue
        receipt = final[key]
        end = returns[key[0], key[1], receipt['commit'], receipt['end_tick']]
        require(end['sequence'] > receipt['sequence'] and previous == amounts(end['cargo'])
                and it['closing_loss_credit'] == receipt['cargo_receipt']['cargo_loss_remainder'],
                ('removed convoy disposition', key))
        fields = receipt['cargo_receipt']
        require(fields['cargo_returned'] + fields['cargo_abandoned'] == previous['grain']
                and fields['cargo_remaining'] == 0, ('terminal remaining grain', key))
        posts = [p for p in warehouses if receipt['sequence'] < p['sequence'] < end['sequence']
                 and p['city'] == receipt['city'] and p['owner'] == key[0]]
        if end['reason'] == 'returned':
            # _receive() credits cargo by field and carried escort rations as a separate grain posting.
            on_arrival = Counter()
            for p in posts:
                on_arrival[p['resource']] += p['delta']
            for resource in ('grain', 'gold', 'reserves'):
                expected = previous[resource] + (end['bag'] if resource == 'grain' else 0)
                require(on_arrival[resource] == expected, ('returned cash/grain/reserves', key, resource))
        accounts[key] = dict(status=receipt['outcome'], saved={k: 0 for k in FIELDS}, returned=end,
                             disposition=receipt, warehouse=posts)
    for key, it in items.items():
        it['terminal'] = accounts[key]
        it['loss'] = sum(r['loss'] for r in it['events'])
        it['loss_postings'] = sum(r['operation'] in config['cargo']['loss_operations'] for r in it['events'])
    total = sum(it['loss'] for it in items.values())
    count = sum(it['loss_postings'] for it in items.values())
    require([total, count] == config['cargo']['expected'][arm], ('reference cargo anchor', arm, total, count))
    return list(items.values()), out


def compatible(a, b):
    return all(x is None or y is None or x == y for x, y in
               ((a.get(key), b.get(key)) for key in KEY_FIELDS))


def group_objects(items):
    """Connected compatible-key groups retain partial keys and multiplicity."""
    remaining = list(items)
    result = []
    while remaining:
        group, rest = [remaining[0]], remaining[1:]
        for member in group:
            attached = [it for it in rest if compatible(it, member)]
            group.extend(attached)
            rest = [it for it in rest if it not in attached]
        remaining = rest
        result.append(group)
    return result


def compare_groups(items, primary='P', candidate='D'):
    result = []
    for index, members in enumerate(group_objects(items), 1):
        arms = Counter(it['arm'] for it in members)
        incomplete = any(value is None for it in members for value in identity(it).values())
        ambiguous = incomplete or any(count > 1 for count in arms.values())
        selected = {it['arm'] for it in members}
        if not selected & {primary, candidate}:
            category = 'comparison_reference_only'
        elif ambiguous:
            category = 'ambiguous'
        elif {primary, candidate} <= selected:
            category = 'matched'
        else:
            category = candidate + '_only' if candidate in selected else primary + '_only'
        losses = {arm: sum(it['loss'] for it in members if it['arm'] == arm)
                  for arm in sorted({primary, candidate} | selected)}
        subtotal = losses[candidate] - losses[primary]
        count = sum(it['loss_postings'] for it in members)
        result.append(dict(group=index, category=category, incomplete=incomplete,
                           ambiguous=ambiguous, loss=losses, delta=subtotal, posting_count=count,
                           arms=dict(arms), members=[dict(arm=it['arm'], id=it['id'], identity=identity(it))
                                                     for it in members]))
    return result


def compact_item(item):
    return {k: v for k, v in item.items() if k not in ('events', 'opening_fingerprint')}


def reconcile(original, config):
    case = config['cargo']['case']
    items, events = [], []
    for arm in config['cargo']['arms']:
        objects, posts = arm_ledger(original, case, arm, config)
        items.extend(objects)
        events.extend(posts)
    common = [it for it in items if it['creation'] is None]
    for group in group_objects(common):
        require(len(group) == 3 and len({it['arm'] for it in group}) == 3
                and len({it['opening_fingerprint'] for it in group}) == 1,
                ('opening lineage differs across arms', [(it['arm'], it['id']) for it in group]))
    pairs = compare_groups(items)
    delta = sum(pair['delta'] for pair in pairs)
    totals = {arm: sum(it['loss'] for it in items if arm == it['arm']) for arm in config['cargo']['arms']}
    require(delta == totals['D'] - totals['P'] == 946 and totals['D'] - totals['B'] == 237
            and totals['P'] - totals['B'] == -709, ('cargo anchor differences', delta, totals))
    operations = defaultdict(Counter)
    for row in events:
        operations[row['arm']].update({row['operation']: row['delta']['grain']})
    return dict(status='passed', original_totals=totals, delta=delta,
                relative_to_B={arm: totals[arm] - totals['B'] for arm in ('P', 'D')},
                operations=dict(operations), scope='N2 commands 65–72',
                upstream_attribution='partial', cause_limit='Actual deployments and losses are recorded. '
                'Historical AI candidate, cache and RNG branch causes are unavailable in N2.'), pairs, items, events
