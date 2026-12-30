"""Independently check the ordered V3056 quote and transaction evidence."""
from argparse import ArgumentParser
from collections import Counter
from datetime import datetime, timezone
import gzip
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path, PurePosixPath
import resource
import sys
from time import monotonic, process_time
from zipfile import ZipFile


def require(condition, message):
    if not condition:
        raise ValueError(message)


def one(items, identity):
    items = list(items)
    require(len(items)==1, f'{identity}: expected one record, found {len(items)}')
    return items[0]


def hash_file(path):
    with path.open('rb') as handle:
        return file_digest(handle, 'sha256').hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def inflate(path):
    with gzip.open(path, 'rt', encoding='utf-8') as stream:
        return [json.loads(line) for line in stream]


def ceil_div(numerator, denominator):
    require(denominator>0, 'positive divisor required')
    return -(-numerator//denominator)


class Calls:
    """Reconstruct ancestry solely from the actual ordered entries and exits."""
    def __init__(self, rows, arm):
        self.entered = {}
        self.returned = {}
        self.lines = {}
        self.children = {}
        active = []
        for ordinal, row in enumerate(rows, 1):
            require(row['order']==ordinal and row['arm']==arm and row['command']==52
                    and row['run']==f'{arm}-208-10-2026-211', ('ordered input identity', ordinal))
            ident = row['call']
            if row['event']=='enter':
                parent = active[-1] if active else None
                require(ident==ordinal and row['parent']==parent, ('bad parent', ident))
                self.entered[ident] = row
                self.children.setdefault(parent, []).append(ident)
                active.append(ident)
            else:
                require(bool(active) and active[-1]==ident and row['probe']==self.entered[ident]['probe'],
                        ('bad frame', ordinal, ident))
                if row['event']=='line':
                    self.lines.setdefault(ident, []).append(row)
                else:
                    require(row['event']=='return', ('unexpected incomplete call', ident))
                    self.returned[ident] = row
                    active.pop()
        require(not active and bool(self.returned), 'unclosed calls')

    def within(self, parent, name):
        return [ident for ident in self.children.get(parent, ()) if self.entered[ident]['probe']==name]

    def line(self, ident, site):
        return one((row for row in self.lines[ident] if row['site']==site), (ident, site))

    def scope(self, parent, names, start, stop):
        return [ident for ident in self.children.get(parent, ())
                if start<ident<stop and self.entered[ident]['probe'] in names]

    def result(self, ident):
        return self.returned[ident]['result']


def route_options(calls, ident):
    enter, ending = calls.entered[ident], calls.returned[ident]
    selection = calls.line(ident, 'enumerate')
    batch_id = selection['batch']
    internal = calls.within(ident, 'batch')
    require(enter['passed_quotes']==(enter['passed_batch'] is not None), 'invalid supplied batch')
    if enter['passed_quotes']:
        require(not internal and batch_id==enter['passed_batch'], 'passed batch not preserved')
        origin = 'passed_batch'
    elif enter['phase']=='ai' and enter['owner_matches']:
        require(batch_id==one(internal, 'function-built batch'), 'incorrect internal batch')
        origin = 'internal_batch'
    else:
        require(not internal and batch_id is None, 'per-mode path incorrectly batched')
        origin = 'per_mode'
    require(selection['quote_source']==('per_mode' if batch_id is None else 'batch'), 'lookup provenance')
    capabilities = calls.scope(ident, {'capacity_feature'}, ident, selection['order'])
    if batch_id is None:
        require(not capabilities, 'mode capability was short-circuited')
        water = False
        batch_keys = []
    else:
        feature = one(capabilities, 'actual mode policy check')
        require(calls.entered[feature]['feature']=='mode_aware_ai_policy', 'wrong mode capability')
        water = calls.result(feature)
        batch = calls.entered[batch_id]
        require([enter['source'], enter['target']] in batch['pairs'] and batch['owner']==enter['owner']
                and all(batch['policy'][k]==enter['policy'][k] for k in ('allow_sea', 'allow_special')),
                'quote not produced by batch for these directions and permissions')
        batch_keys = calls.returned[batch_id]['keys']
        require(batch_keys==calls.returned[one(calls.within(batch_id, 'rust_batch'), 'Rust route query')]['keys']
                or water, 'batch provenance lost')
    modes = ['land', 'fastest'] + (['river', 'sea'] if water else [])
    require(selection['modes']==modes, 'enumerated mode mismatch')
    lookups = [row for row in calls.lines[ident] if row['site']=='lookup']
    require([row['mode'] for row in lookups]==modes, 'missing or repeated actual mode lookup')
    retained, by_mode, seen = [], {}, []
    for lookup, next_row in zip(lookups, [*lookups[1:], ending]):
        mode, quote = lookup['mode'], lookup['quote']
        start, stop = lookup['order'], next_row['order']
        key = f"{enter['source']}:{enter['target']}:{mode}"
        require(lookup['key']==key, 'lookup key mismatch')
        if batch_id is not None:
            require((key in batch_keys)==(quote is not None), 'batch hit and lookup disagree')
        else:
            # _safe_path actually returns before the source line that reads the quote.
            source_order = lookups[modes.index(mode)-1]['order'] if mode!=modes[0] else selection['order']
            query = one(calls.scope(ident, {'direct_path'}, source_order, start), 'actual per-mode query')
            require(calls.entered[query]['mode']==mode and calls.result(query)==quote, 'incorrect per-mode quote')
        gate = lambda name: calls.scope(ident, {name}, start, stop)
        marks = [row for row in calls.lines[ident] if start<row['order']<stop]
        policy = enter['policy']
        if quote is not None:
            require(quote['path'][0]==enter['source'] and quote['path'][-1]==enter['target']
                    and [leg['from'] for leg in quote['routes']]==quote['path'][:-1]
                    and [leg['to'] for leg in quote['routes']]==quote['path'][1:], 'quote direction is wrong')
        shortcut = (quote is not None and mode=='fastest' and not policy['allow_sea']
                    and not any(leg['mode']=='river' for leg in quote['routes']))
        found_danger = found_capacity = None
        dedup = 'not_evaluated'
        rank = None
        accepted = False
        capacity_scope = 'not_evaluated'
        require(any(row['site']=='main_gates' for row in marks)==(not shortcut), 'fastest shortcut boundary')
        if not shortcut and quote is not None:
            danger = one(gate('danger'), 'danger call')
            require(calls.entered[danger]['quote']==quote and calls.entered[danger]['policy']==policy,
                    'danger evaluated a different quote')
            found_danger = any((leg['mode']=='sea' and not policy['allow_sea'])
                               or (leg.get('hazard') and leg['hazard']['kind']!='monsoon_storm'
                                   and not policy['allow_special']) for leg in quote['routes'])
            require(calls.result(danger) is found_danger, 'danger result')
            if not found_danger:
                capacity = one(gate('capacity'), 'capacity call')
                enabled = one(calls.within(capacity, 'capacity_feature'), 'capacity version check')
                require(calls.entered[capacity]['quote']==quote and calls.entered[enabled]['feature'] is None,
                        'capacity evaluated a different quote')
                cap_fields = calls.returned[capacity]
                if calls.result(enabled):
                    states = cap_fields['reach_states']
                    require(set(states)=={part['reach_id'] for leg in quote['routes']
                                          for part in leg.get('river_segments', ())}, 'ice reach inputs missing')
                    found_capacity = 3 not in states.values()
                    capacity_scope = 'checks_ice'
                else:
                    require('reach_states' not in cap_fields, 'disabled gate inspected ice')
                    found_capacity = True
                    capacity_scope = 'enabled_false_shortcut'
                require(calls.result(capacity) is found_capacity, 'capacity decision')
                if found_capacity:
                    identity = [leg['id'] for leg in quote['routes']]
                    if water:
                        dedup_row = one((r for r in marks if r['site']=='dedup'), 'dedup state')
                        require(dedup_row['key']==identity and sorted(dedup_row['known'])==sorted(seen), 'dedup identity')
                        already = identity in seen
                        dedup = 'duplicate' if already else 'first'
                        if not already:
                            seen.append(identity)
                    else:
                        already = False
                    accepted = not already
        if found_danger is None:
            require(not gate('danger'), 'danger after short circuit')
        if found_capacity is None:
            require(not gate('capacity'), 'capacity after short circuit')
        if accepted:
            days = one(gate('days'), 'price days')
            require(calls.entered[days]['quote']==quote, 'days belong to another quote')
            travel_days = calls.result(days)
            risk = False
            if enter['phase']=='ai':
                risk_call = one(gate('risk'), 'season risk call')
                require(calls.entered[risk_call]['quote']==quote
                        and calls.entered[risk_call]['days']==2*travel_days, 'risk window')
                risk = bool(calls.result(risk_call))
            rank = [risk, travel_days, quote['distance_km'], mode]
            actual_rank = one((r for r in marks if r['site']=='rank'), 'sort key')
            require(rank==[actual_rank[k] for k in ('at_risk', 'days', 'distance_km', 'mode')], 'wrong rank')
            retained.append((rank, mode, quote))
        else:
            require(not gate('days') and not gate('risk') and not any(r['site']=='rank' for r in marks), 'rank after short circuit')
        by_mode[mode] = dict(lookup='missing' if quote is None else 'hit', fastest_shortcut=shortcut,
                             danger='not_evaluated' if found_danger is None else found_danger,
                             capacity='not_evaluated' if found_capacity is None else found_capacity,
                             capacity_scope=capacity_scope, dedup=dedup, sort_key=rank)
    for mode in ('river', 'sea'):
        if mode not in by_mode:
            by_mode[mode] = {'lookup': 'not_enumerated'}
    expected = [[mode, quote] for _,mode,quote in sorted(retained)]
    require(ending['result']==expected, 'ordered options changed')
    parent = enter['parent']
    if calls.entered[parent]['probe']=='choice':
        require(calls.result(parent)==(expected[0] if expected else None), 'choice did not use first option')
    return dict(call=ident, batch=batch_id, origin=origin, source=enter['source'], target=enter['target'],
                modes=by_mode, selected=expected[0][0] if expected else None)


def forecast(calls, ident, expected_quote, start_in, support):
    enter, result = calls.entered[ident], calls.result(ident)
    require(enter['quote']==expected_quote and enter['start_in']==start_in, 'forecast direction or start_in')
    require(enter['position']==0 and enter['stop'] is None and not enter['conservative'], 'forecast flags')
    require(enter['forecast_version']==231 and enter['weather_version']==23 and
            all(enter[k]==support[k] for k in ('date','turn','phase')), 'forecast time/version')
    dependency = calls.line(ident, 'cache_inputs')
    observed = calls.line(ident, 'cache_result')
    require((observed['cache']['hits'], observed['cache']['misses']) in ((1,0),(0,1)), 'forecast cache evidence')
    options = dependency['options']
    require(all(options[name] for name in ('monthly_snow_probability','regional_snow_depth','regional_snow_severity',
                'revised_cold_profile','spring_cold_exposure')) and not options['exceptional_cold_wave'], 'forecast flags')
    _, month, day = enter['date']
    require(dependency['ordinal']==((month-1)*30+day-1)%360, 'forecast ordinal')
    legs = dependency['legs']
    require(len(legs)==len(expected_quote['routes']) and
            [sum(section[1] for section in local[0]) for local in legs]
            == [leg['days']*644000 for leg in expected_quote['routes']], 'forecast physical contributions')
    regions = {section[0][2] for sections,_ in legs for section in sections}
    require({mark[0] for mark in dependency['marks']}==regions
            and all(len(mark)==4 for mark in dependency['marks']), 'forecast weather coverage')
    require({mark[0] for mark in dependency['ice_marks']} <=
            {section[0][3] for sections,_ in legs for section in sections}, 'forecast ice dependencies')
    raw = observed['projection']
    require(result['base_days']==sum(leg['days'] for leg in expected_quote['routes'])
            and result['base_ration_weight']==125000*result['base_days'], 'base weight from plain route')
    delay = result['expected_arrival_days'] - result['base_days']
    require(result['extra_days']==sum(result[key] for key in ('visible_weather_extra_days','seasonal_extra_days',
                'predicted_ice_wait_days'))==delay and result['expected_arrival_days']==raw['days'], 'forecast day components')
    require(result['total_ration_weight']==raw['food']==sum(result[key] for key in (
            'base_ration_weight','visible_weather_extra_weight','seasonal_extra_weight','waiting_ration_weight')),
            'forecast ration weight components')
    require(result['bounded']==raw['bounded'] and result['reaches']==raw['reaches']
            and result['cargo_loss_weight']==raw['cargo'] and result['seasonal_freeze_risk']==raw['freeze'],
            'forecast projection association')
    return dict(call=ident, route=enter['quote']['path'], start_in=start_in, days=raw['days'],
                weight=raw['food'], visible=result['visible_weather_extra_weight'],
                seasonal=result['seasonal_extra_weight'], waiting=result['waiting_ration_weight'],
                bounded=raw['bounded'], ordinal=dependency['ordinal'],
                cache='hit' if observed['cache']['hits'] else 'miss')


def rolling_cargo(grain, carry, rates, scale):
    for rate in rates:
        loss, carry = divmod(grain*rate+carry, scale)
        grain -= min(grain, loss)
    return [grain,carry]


def quotient_proof(rows, arm):
    calls = Calls(rows, arm)
    dispatch = one((ident for ident,row in calls.returned.items()
                    if row['probe']=='dispatch' and row['convoy']==42), 'historical dispatch')
    root = calls.entered[dispatch]['parent']
    support = calls.entered[root]
    require(support['probe']=='support' and support['caller']=='StrategicAI.support_frontline'
            and support['target']=='xindu' and support['owner']=='wei', 'historical support source')
    require(calls.result(root) is True, 'support did not dispatch')
    route_proofs = [route_options(calls, ident) for ident in calls.entered
                    if calls.entered[ident]['probe']=='options']
    directions = [[row['source'],row['target']] for row in route_proofs]
    require(['jiujiang','xindu'] in directions and ['xindu','jiujiang'] in directions, 'missing real route direction')
    order_rows = [r for r in calls.lines[root] if r['site']=='order']
    order = order_rows[-1]
    require(all({k:v for k,v in r.items() if k!='order'}=={k:v for k,v in order.items() if k!='order'}
                for r in order_rows), 'repeated multiline call site saw different state')
    source = one((row for row in calls.lines[root] if row['site']=='donor' and row['source']==order['source_id']),
                 'real donor floor')
    candidate = sorted(calls.line(root, 'candidates')['entries'])[0]
    require(candidate[4:]==[order[k] for k in ('source_id','mode','escort','gold','grain')], 'chosen candidate ordering')
    choice_calls = calls.within(root, 'choice')
    out_quote = order['outbound_quote']
    mode, back_quote = order['selected']
    require(calls.result(choice_calls[0])==[order['mode'],out_quote] and calls.result(choice_calls[-1])==[mode,back_quote],
            'route choices do not match committed quotation')
    require(out_quote['path']==['jiujiang','danyang','xindu'] and out_quote['path']==back_quote['path'][::-1],
            'historical opposite routes')

    escort = one(calls.within(root, 'escort'), 'actual escort quote')
    out_dir, back_dir = calls.within(escort, 'season')
    out = forecast(calls, out_dir, out_quote, 0, support)
    back = forecast(calls, back_dir, back_quote, out['days'], support)
    meals = one(calls.within(escort, 'seasonal_meals'), 'seasonal meals')
    season_args, season_result = calls.entered[meals], calls.returned[meals]
    escort_args = calls.entered[escort]
    require(escort_args['outward']==out_quote and escort_args['backward']==back_quote
            and season_args['outward']==calls.result(out_dir) and season_args['returning']==calls.result(back_dir)
            and season_args['ids']==escort_args['ids']==[order['escort']], 'seasonal meal parent and actual arguments')
    units = sum(person['troops']+escort_args['officer_units'] for person in escort_args['people'])
    reserves = escort_args['reserves']
    divisor, safety = season_result['divisor'], season_result['safety_percent']
    require((units, reserves,divisor,safety)==(100,0,5000000,110) and season_result['escort']==units
            and season_args['reserves']==reserves, 'unexpected frozen ration profile')
    outward = ceil_div((units+reserves)*out['weight'], divisor)
    returning = ceil_div(units*back['weight'], divisor)
    bag = ceil_div((outward+returning)*safety,100)
    require([outward,returning,bag]==season_result['result'] and
            (outward,returning)==(season_result['out'],season_result['back']) and
            bag==calls.result(escort)==order['prepaid']==152, 'seasonal integer reconciliation')

    plain = {}
    for ration in calls.within(root, 'plain_rations'):
        args = calls.entered[ration]
        quote = args['quote']
        days = one(calls.within(ration, 'initial_segment'), 'actual plain segment')
        supply = one(calls.within(ration, 'plain_supply'), 'actual plain meal')
        weight = one(calls.within(supply, 'plain_weight'), 'actual plain weight')
        rate = 125000
        segment = quote['routes'][0]
        leg_days = segment['days']
        supply_args = calls.entered[supply]
        require(segment['terrain']=='plain' and calls.entered[days]['quote']==quote
                and leg_days==calls.result(days)==supply_args['days']
                and supply_args['quote']==quote and supply_args['total_troops']==0
                and supply_args['officer_count']==1 and supply_args['reserves']==0
                and calls.returned[supply]['divisor']==divisor and calls.returned[supply]['officer_units']==units
                and leg_days*rate==calls.result(weight), 'plain next supply segment')
        food = ceil_div(units*leg_days*rate,divisor)
        require(food==calls.result(supply)==calls.result(ration), 'plain ration amount')
        plain[quote['path'][0]] = dict(call=ration, days=leg_days, food=food, next=segment['to'])
    require(plain['jiujiang']['food']==23 and plain['xindu']['food']==43 and order['return_rations']==43, 'plain ration anchor')

    request = calls.line(root,'request')
    require(support['grain_goal']-support['grain']==request['grain_need']==14606
            and support['gold_goal']-support['gold']==request['gold_need']==188, 'residual stock obligation')
    limit = source['stock'] - source['floor'] - bag
    needed = request['grain_need']+plain['xindu']['food']
    gross = one(calls.within(root,'gross'), 'actual gross quote')
    gross_args = calls.entered[gross]
    require(gross_args['quote']==out_quote and needed==gross_args['needed']==order['wanted']==14649
            and gross_args['capacity']==candidate[-1]==source['stock']-source['floor']-plain['jiujiang']['food'],
            'gross quote capacity and wanted')
    checks = {}
    load = calls.result(gross)
    for net in calls.within(gross,'net'):
        cargo = one(calls.within(net, 'cargo_forecast'), 'cargo forecast')
        rates = one(calls.within(cargo, 'cargo_rates'), 'rolling rates')
        rate_args = calls.entered[rates]
        grain = calls.entered[net]['grain']
        require(calls.entered[net]['quote']==out_quote==calls.entered[cargo]['quote']
                and rate_args['grain']==grain==calls.entered[cargo]['grain']
                and rate_args['loss_scale']==10000000 and len(rate_args['rates'])==out_quote['days'],
                'cargo search associated with wrong route/amount')
        computed = rolling_cargo(grain, rate_args['remainder'],rate_args['rates'],rate_args['loss_scale'])
        require(computed==calls.result(rates) and computed[0]==calls.result(cargo)==calls.result(net),
                'real gross-search projection failed')
        checks[grain] = computed[0]
    require(checks[load-1]<needed==checks[load] and load==16688, 'minimal expected gross load')

    received = calls.returned[dispatch]
    dispatch_args = calls.entered[dispatch]
    recheck = one(calls.within(dispatch,'direct_path'), 'dispatch path recheck')
    require(calls.result(recheck)==received['quote']
            and out_quote['path']==received['quote']['path']
            and [leg['id'] for leg in out_quote['routes']]==[leg['id'] for leg in received['quote']['routes']]
            and dispatch_args['payload']['route_mode']==order['mode']
            and dispatch_args['emergency_grain']==received['bag']==bag
            and order['cargo']==received['cargo']==dispatch_args['payload']['cargo']
            and dispatch_args['payload']['officers']==[order['escort']], 'actual dispatch does not use chosen quote')
    require(limit==order['ceiling']==32175 and min(load,limit)==received['cargo']['grain']
            and dispatch_args['stock_before']==source['stock']
            and received['stock_after']==source['stock']-load-bag==27073, 'dispatch source ledger')
    return dict(arm=arm, route_options=route_proofs, rank=candidate, out=out, back=back, unit_count=units,
                reserves=reserves, divisor=divisor, safety=safety, out_meal=outward, back_meal=returning, bag=bag,
                simple_rations=plain, needed=needed, gross_search_capacity=gross_args['capacity'], loaded=load,
                neighbor_net={load-1:checks[load-1],load:checks[load]}, post_bag_capacity=limit,
                source_grain=source['stock'], source_floor=source['floor'], source_after=received['stock_after'],
                command=52, original_departure_sequence=calls.returned[root]['ledger_sequence'])


def original_stream(archive, plan, arm):
    box = plan['input_packs'][arm]
    pack = archive/box['path']
    manifest_path = archive/box['manifest']
    manifest = load(manifest_path)
    require(hash_file(manifest_path)==box['manifest_sha256']
            and hash_file(pack)==box['sha256']==manifest['sha256']
            and pack.stat().st_size==manifest['bytes'], 'original archive identity')
    members = {}
    with ZipFile(pack) as bundle:
        names = bundle.namelist()
        require(len(names)==len(set(names)) and set(names)==set(manifest['members']), 'original membership')
        require(all(not PurePosixPath(name).is_absolute() and '..' not in PurePosixPath(name).parts
                    and '\\' not in name for name in names), 'unsafe zip member')
        for name, expected in plan['input_members'][arm].items():
            key = f"matrix/{box['replay_case']}/{name}"
            data = bundle.read(key)
            require(expected==manifest['members'][key]==dict(bytes=len(data),sha256=sha256(data).hexdigest()),
                    ('original member identity', key))
            members[name] = data
    path = archive/f'v3055/summary/replays/{arm}-committed-51.save.json.gz'
    require(hash_file(path)==plan['boundary_51_sha256'][arm], 'original boundary 51 save')
    committed = json.loads(members['command-hashes.json'])
    raw, typed = sha256(), sha256()
    receipts, positions, selected = {}, {}, []
    count, running_commit, last_sequence = 0, 0, 0
    for line in gzip.decompress(members['events.jsonl.gz']).splitlines(keepends=True):
        row = json.loads(line)
        commit = row['commit']
        if commit>57:
            break
        if commit!=running_commit:
            require(commit==running_commit+1, 'missing historical commit')
            kinds, hash_command = Counter(), sha256()
            running_commit = commit
        require(row['sequence']==last_sequence+1, 'original sequence gap')
        last_sequence = row['sequence']
        normalized = (json.dumps(row,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\\n').encode()
        raw.update(line)
        typed.update(normalized)
        hash_command.update(normalized)
        kinds[row['kind']] += 1
        count += 1
        receipts[commit] = dict(sha256=hash_command.hexdigest(), events=sum(kinds.values()), kinds=dict(kinds))
        positions[commit] = dict(events=count, raw_sha256=raw.hexdigest(), logical_sha256=typed.hexdigest())
        if (commit==52 and (row.get('convoy_id')==42 or row.get('id')==42 and row['kind']=='convoy_departure' or
            row['kind']=='book_spend' and row['city']=='jiujiang' and row['action']=='dispatch_transport'
            or row.get('unit_id')==42 and row['kind']=='convoy_event' and row['unit_kind']=='convoy')
            or commit in (54,57) and row.get('unit_id')==42 and row['kind']=='convoy_event'
            and row['unit_kind']=='convoy'):
            selected.append(row)
    require(running_commit==57, 'missing original delivery and return')
    return committed, receipts, positions, selected


def pass_receipt(folder, *, captured):
    path = folder/'sealed.json'
    require(path.is_file() and not (folder/'failed.json').exists() and
            not (folder/'unexpected-failure.json').exists(), f'incomplete or mixed attempt {folder.name}')
    receipt = load(path)
    require(receipt['completed'] and receipt['failure'] is None
            and receipt['attempted_commands']==receipt['verified_commands']==receipt['world_advances'],
            'unclosed successful receipt')
    if captured:
        quote = folder/'quotes.jsonl.gz'
        require(hash_file(quote)==receipt['quotes_sha256'] and receipt['quote_rows']>0, 'quote stream seal')
    else:
        require(not (folder/'quotes.jsonl.gz').exists() and receipt['quote_rows']==0, 'count-only wrote diagnostic rows')
    return receipt


def legacy_proof(proof, rows):
    departure = one((row for row in rows if row['kind']=='convoy_departure'), 'original departure')
    grain = [row for row in rows if row['kind']=='warehouse_posting' and row['resource']=='grain']
    cargo, bag = grain
    order = one((row for row in rows if row['kind']=='book_spend'), 'command book')
    delivered = one((row for row in rows if row.get('event')=='transport_arrived'), 'actual delivery')
    returned = one((row for row in rows if row.get('reason')=='returned'), 'actual return')
    started = one((row for row in rows if row.get('event')=='transport_departed'), 'actual beginning')
    same = (departure['sequence']==proof['original_departure_sequence'] and
            departure['path']==proof['out']['route'] and departure['officers']==[27] and
            departure['escort_troops']==0 and departure['cargo']['grain']==proof['loaded'] and
            departure['rations']==proof['bag'] and started['clock']==510 and
            cargo['balance_before']==proof['source_grain'] and -cargo['delta']==proof['loaded'] and
            -bag['delta']==proof['bag'] and bag['balance_before']==cargo['balance_after'] and
            bag['balance_after']==proof['source_after'] and
            order['before']==37 and order['after']==36 and order['amount']==departure['command_books']==1 and
            cargo['sequence']<order['sequence']<bag['sequence']<departure['sequence'])
    require(same, 'original command, dispatch, books or warehouse entries disagree')
    require(delivered['commit']==54 and delivered['amounts']['grain']==proof['needed']
            and delivered['amounts']['gold']==departure['cargo']['gold']==188
            and returned['commit']==57 and returned['city']=='jiujiang'
            and returned['officers']==[27] and returned['bag']==22, 'original delivery and return do not reconcile')
    return dict(sequences=[row['sequence'] for row in rows], books=[37,36],
                delivery=dict(commit=54, grain=delivered['amounts']['grain'], gold=delivered['amounts']['gold']),
                return_home=dict(commit=57, bag=returned['bag'], officer=27), historical_rows=rows)


def validate_fault(folder, case, good):
    require(not (folder/'sealed.json').exists() and not (folder/'unexpected-failure.json').exists(),
            'faulted output appears successful')
    stored = load(folder/'failed.json')
    issue = stored['failure']
    require(stored['completed'] is False and stored['boundaries']['51']==good['boundaries']['51']
            and stored['commands']==good['commands'][:51] and stored['verified_commands']==51
            and stored['attempted_commands']==52 and issue['command']==52 and issue['last_verified_command']==51
            and issue['reused_instance_blocked'] and issue['buffers_cleared'], 'invalid failure isolation')
    require(stored['quote_calls']==good['quote_calls'], 'fault happened before the actual quote')
    if case=='validation':
        check = issue['checks']
        original = good['boundaries']['51']
        require(not issue['game_advanced'] and stored['world_advances']==51 and issue['world']==original['world']
                and issue['before']==issue['after']==original['position']
                and issue['stream']['active']=={'command':52,'events':0}
                and all(issue['stream'][k]==original['stream'][k] for k in ('events','raw_sha256','logical_sha256'))
                and check['candidate_turn']==good['boundaries']['52']['position']['turn']
                and check['candidate_rng']==good['boundaries']['52']['world']['rng']
                and {'episodes','serial'} <= set(check['changed_observers']['armies'])
                and check['legacy_pending_events']>1 and check['audit_pending_writes']>0,
                'late game rejection did not isolate observer mutations')
    else:
        layer = 'game_and_legacy_output' if case=='legacy_output' else 'evidence_commit'
        require(issue['stage']==layer and issue['game_advanced'] and stored['world_advances']==52
                and issue['world']==good['boundaries']['52']['world'] and issue['after']==good['boundaries']['52']['position']
                and issue['before']==good['boundaries']['51']['position']
                and issue['stream']['active']['command']==52, 'output failure not after game commit')
        expected_events = (1 if case=='legacy_output'
                           else good['boundaries']['52']['stream']['events']-good['boundaries']['51']['stream']['events'])
        require(issue['stream']['active']['events']==expected_events, 'wrong original reader boundary')
        require(issue['checks']['writes_attempted']==2 and 'quarantined' in stored, 'partial output not preserved')
        expected_name = 'legacy-partial.jsonl.gz' if case=='legacy_output' else 'quotes.jsonl.gz'
        require(stored['quarantined']['path']==expected_name, 'invalid quarantine path')
        partial = folder/expected_name
        require(hash_file(partial)==stored['quarantined']['sha256'], 'quarantine byte identity')
        complete, piece = gzip.decompress(partial.read_bytes()).splitlines(keepends=True)
        event = json.loads(complete)
        require(event.get('commit',event.get('command'))==52 and not piece.endswith(b'\n')
                and len(piece)==issue['checks']['partial_bytes']>0, 'no partial byte witness')
    return dict(case=case, attempted=52, game_commits=stored['world_advances'], sealed_commands=51,
                original_active=issue['stream']['active'], reused_instance_blocked=True)


def validate(archive, plan, attempts):
    results, completed = {}, {}
    for arm in ('B1','B2'):
        committed, receipts, positions, selected = original_stream(archive,plan,arm)
        end = plan['attempts'][f'{arm}-on']['end']
        roles = [f'{arm}-on', f'{arm}-off']
        if arm=='B1':
            roles += ['B1-reference','B1-rebuilt']
        for role in roles:
            capture = plan['attempts'][role]['recording']
            receipt = pass_receipt(attempts/role, captured=capture)
            require(receipt['case']==role and receipt['arm']==arm and receipt['verified_commands']==end
                    and len(receipt['commands'])==end and receipt['inputs']==plan['input_members'][arm],
                    'completed attempt identity')
            for number, row in enumerate(receipt['commands'],1):
                require(row['command']==number and row['actual']==committed[number-1]
                        and row['legacy']==receipts[number] and row['position']['revision']==number+1,
                        ('completed world, RNG or ordered event diff', role, number))
            for number,boundary in receipt['boundaries'].items():
                require(all(boundary['stream'][k]==v for k,v in positions[int(number)].items()),
                        ('historical stream cursor',role,number))
            completed[role] = receipt
        front, *controls = (completed[role] for role in roles)
        for control in controls:
            require(all(control[key]==front[key] for key in ('commands','boundaries','quote_calls')),
                    'capture or recovery changed a command, full observer projection, stream or actual calls')
        rows = inflate(attempts/roles[0]/'quotes.jsonl.gz')
        require(len(rows)==front['quote_rows'], 'lost rows in quote output')
        engine = quotient_proof(rows,arm)
        engine['legacy'] = legacy_proof(engine,selected)
        results[arm] = engine
    good = completed['B1-on']
    retry = completed['B1-rebuilt']
    require(inflate(attempts/'B1-on/quotes.jsonl.gz')==inflate(attempts/'B1-rebuilt/quotes.jsonl.gz')
            and good['boundaries']['53']==retry['boundaries']['53'], 'rebuilt observer left delayed residue')
    failures = [validate_fault(attempts/role, item['fault'], good)
                for role,item in plan['attempts'].items() if item.get('fault')]
    return dict(schema='tk2-v3056-independent-proof-v1', arms=results, failure_isolation=failures,
                recovery_equivalence=dict(status='passed', commands=[51,52,53],
                    reference='B1-reference', clean='B1-on', recovered='B1-rebuilt'),
                attempts=len(completed)+len(failures),
                attempted_commands=sum(x['attempted_commands'] for x in completed.values())+sum(x['attempted'] for x in failures),
                game_commits=sum(x['world_advances'] for x in completed.values())+sum(x['game_commits'] for x in failures),
                verified_commands=sum(x['verified_commands'] for x in completed.values())+sum(x['sealed_commands'] for x in failures))


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('historical_validation', type=Path)
    parser.add_argument('plan', type=Path)
    parser.add_argument('attempts', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    wall, cpu = monotonic(), process_time()
    started = datetime.now(timezone.utc).isoformat()
    proof = validate(args.historical_validation,load(args.plan),args.attempts)
    args.output.write_text(json.dumps(proof, ensure_ascii=False, indent=2)+'\n',encoding='utf-8')
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    performance = dict(pid=os.getpid(), argv=sys.argv, started_utc=started,
        ended_utc=datetime.now(timezone.utc).isoformat(), cpu_seconds=process_time()-cpu, wall_seconds=monotonic()-wall,
        peak_rss_bytes=rss if sys.platform=='darwin' else rss*1024,
        scope='Independent file digests, parse, full reconciliation and proof serialization through output close. '
              'Interpreter imports and this measurement write are excluded.', plan_sha256=hash_file(args.plan),
        oracle_sha256=hash_file(Path(__file__)))
    args.output.with_suffix('.performance.json').write_text(json.dumps(performance,ensure_ascii=False,indent=2)+'\n')
