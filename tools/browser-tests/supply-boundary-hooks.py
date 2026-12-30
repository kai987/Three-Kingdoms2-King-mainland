"""Development-worker attribution at online city and regional procurement boundaries."""
import inspect
import json
import textwrap
from collections import Counter
from contextlib import contextmanager
from time import perf_counter
from hashlib import sha256
import gc
from remake import regional_procurement as procurement, transport_candidates

_totals = Counter()
_counts = Counter()
_sizes = []
_pages = []
_regional = []
_active = []
_receipt = sha256()
_offer_count = 0
_audit = 'audit' in _boundary_mode.split('-')
_details = []
_python_before = len(gc.get_objects())
_clock = perf_counter

@contextmanager
def span(label):
    start = _clock()
    try:
        yield
    finally:
        _totals[label] += _clock() - start
        _counts[label] += 1


def time_page(self, demands, plan, **kwargs):
    iterator = _original_page(self, demands, plan, **kwargs)
    active = 0.
    produced = 0
    while True:
        t = _clock()
        try:
            item = next(iterator)
        except StopIteration:
            active += _clock()-t
            break
        active += _clock()-t
        produced += 1
        yield item
    _pages.append((len(demands), produced, active * 1000))


def compile_options(body):
    env = dict(vars(procurement), _span=span)
    exec(compile(body, '<regional boundary diagnostic>', 'exec'), env)
    return env['options']


_original_page = transport_candidates.Pass._city_routes
_original_options = procurement.Planner.options
source = textwrap.dedent(inspect.getsource(_original_options))
stage = source.index('            if protect>ration_stock:')
end = source.index('            # The displayed sale projection', stage)
body = source[stage:end]
timed = (source[:stage] + '            with _span("physical capacity, delivered cargo and landed price"):\n'
         + textwrap.indent(body, '    ') + source[end:])
_priced_options = compile_options(timed)


def measured_options(self, target, requested, **kwargs):
    parent_safety = kwargs.get('coordination_safety')
    if parent_safety:
        def safety(*args):
            with span('coordinator callback'):
                return parent_safety(*args)
        kwargs['coordination_safety'] = safety
    ready = kwargs.get('prepared')
    t = _clock()
    quotes, failures = _priced_options(self, target, requested, **kwargs)
    elapsed = _clock()-t
    if _audit:
        lanes = kwargs.get('lane_reasons')
        ordered_reasons = [(key,list(counts.items())) for key,counts in lanes.items()] if lanes is not None else []
        if _boundary_mode.endswith('-detail'):
            _details.append(('regional',target.id,quotes,list(failures.items()),ordered_reasons))
        _receipt.update(json.dumps([target.id, quotes, list(failures.items()), ordered_reasons],
                                   separators=(',',':')).encode())
    if _boundary_mode.endswith('-size'):
        _sizes.append(len(json.dumps([quotes, failures], ensure_ascii=False,separators=(',',':')).encode()))
    _regional.append((len(ready[0]) if ready is not None else None, len(quotes), elapsed * 1000))
    return quotes, failures


def observe(module, name, label):
    original = getattr(module, name)
    def wrapped(*args, **kwargs):
        if _active:
            with span(label):
                return original(*args, **kwargs)
        return original(*args, **kwargs)
    setattr(module, name, wrapped)


def regional(self, target, requested, **kwargs):
    _active.append(target.id)
    try:
        return measured_options(self, target, requested, **kwargs)
    finally:
        _active.pop()


transport_candidates.Pass._city_routes = time_page
procurement.Planner.options = regional
_route_book_before_probe = procurement.Planner._route_book
_safe_options_before_probe = procurement.logistics._safe_options
observe(procurement.Planner, '_route_book', 'directed route book')
observe(procurement.logistics, '_safe_options', 'legal mode alternatives')
_meal_before_probe = procurement._meal
observe(procurement, '_meal', 'physical outward and dated return meals')

if _audit:
    from dataclasses import asdict
    original_build = transport_candidates.Pass.build
    def audit_build(self, *args, **kwargs):
        global _offer_count
        before = self.work['candidate_count']
        result = original_build(self,*args,**kwargs)
        _offer_count += self.work['candidate_count'] - before
        if _boundary_mode.endswith('-detail'):
            _details.append(('selected', [asdict(row) for row in result]))
        _receipt.update(json.dumps([asdict(row) for row in result],separators=(',',':')).encode())
        return result
    transport_candidates.Pass.build = audit_build

def _read():
    return dict(details=_details,python_tracked_before_after=[_python_before,len(gc.get_objects())],
                decisions=_receipt.hexdigest() if _audit else None, offers=_offer_count if _audit else None, functions={}, owners_ms={}, pages=_pages, regional=_regional, output_bytes=_sizes,
                times_ms={k:v*1000 for k,v in _totals.items()}, calls=dict(_counts))

# The wide attribution and the executable price experiment are separate replays.
# Never retain a stock, person, access decision or buffer across an options call.
_priced_options.__globals__['_meal'] = procurement._meal
if _boundary_mode.startswith('supply-boundary-batch'):
    from array import array
    from js import priceProcurementBatch
    _batches = []
    _decision_sizes = []
    _geometry_sizes = []

    class Decision:
        """One options call in the current worker, before any price can be committed."""
        def __init__(self):
            self.words = array('q')
            self.arena = []
            self.routes = []
            self.route_ids = {}
            self.modes = []
        def routes_for(self, options):
            out = []
            for mode, route in options:
                key = id(route)
                if len(self.routes) >= 1024 and key not in self.route_ids:
                    raise ValueError("Diagnostic route limit")
                if key not in self.route_ids:
                    self.route_ids[key] = len(self.routes)
                    self.routes.append(route)
                if mode not in self.modes:
                    self.modes.append(mode)
                out.extend((self.modes.index(mode), self.route_ids[key]))
            return out
        def add(self, city, policy, escort, stock, amount, prices, counts, market, room, outward, backward):
            t = _clock()
            out, back = self.routes_for(outward), self.routes_for(backward)
            # Mixed string/integer officer ids and all private route references
            # stay in the worker. Only integer handles enter the packet.
            if len(self.arena) >= 256 or len(self.words)+6+len(out)+len(back)>16384:
                raise ValueError("Diagnostic donor packet limit")
            self.arena.append((city,policy,escort,prices,counts,market))
            self.words.extend((len(self.arena)-1,stock,amount,room,len(out),len(back),*out,*back))
            _totals['wide request preparation'] += _clock()-t
        def rows(self):
            size = self.words.itemsize*len(self.words)
            _decision_sizes.append((len(self.arena),len(self.routes),size))
            cursor = 0
            while cursor < len(self.words):
                t = _clock()
                ref,stock,amount,room,no,nb = self.words[cursor:cursor+6]
                cursor += 6
                def decode(start, count):
                    return [(self.modes[self.words[i]], self.routes[self.words[i+1]])
                            for i in range(start, start+count, 2)]
                outward, backward = decode(cursor,no), decode(cursor+no,nb)
                cursor += no+nb
                city,policy,escort,prices,counts,market = self.arena[ref]
                _totals['wide request reconstruction'] += _clock()-t
                yield city,policy,escort,stock,amount,prices,counts,market,room,outward,backward
            if _boundary_mode.endswith('-size'):
                # Separate sizing run: reference-worker object graphs as portable JSON.
                geometry = json.dumps(self.routes, ensure_ascii=False,separators=(',',':')).encode()
                resources = [(c.id,p,e,q,m) for c,p,e,q,_,m in self.arena]
                live = json.dumps(resources, ensure_ascii=False,separators=(',',':')).encode()
                _geometry_sizes.append((len(geometry),len(live)))
            t = _clock()
            self.words = array('q')
            self.arena.clear()
            self.route_ids.clear()
            self.routes.clear()
            self.modes.clear()
            _totals['release decision inputs'] += _clock()-t

    class Packet:
        def __init__(self):
            self.words = array('i')
            self.contexts = []
            self.rejections = []

        def add(self, game, state, target, requested, city, policy, escort, ration_stock, amount, prices,
                mode, route, protect, demand, free_space, destination, outbound, back,
                days, previous_rations, backward, outward, market, counts, automatic):
            start = _clock()
            physical = procurement.transport_capacity.enabled(state, 'physical_capacity')
            limit = -1
            policy_max = policy['max_grain']
            loading = None
            if protect <= ration_stock and physical:
                profile = procurement.transport_capacity.physical(game, state, route)
                loading = procurement.transport_capacity.loading(game, state, city.owner, policy, route,
                    protect, amount+protect, free_space, automatic=automatic, profile=profile)
                policy_max = loading['policy_max_grain']
                if profile['physical_capacity'] is not None:
                    limit = profile['physical_capacity']
            cap = (loading['max_cargo'] if loading is not None else min(amount, policy_max, free_space))
            rates, hazards = (), []
            if protect <= ration_stock and cap > 0:
                travel = procurement.winter_travel
                bucket = travel._planning_forecasts(game, state, route)
                if bucket is None:
                    raise ValueError('Experiment requires scoped physical inputs')
                if ('cargo_weights', 0) not in bucket:
                    travel.estimate_cargo(game, state, route, 1)
                _, rates = bucket['cargo_weights',0]
                for risk in game._march_risks(route, None):
                    if not risk['applied']:
                        pct = risk['survival_numerator']
                        if pct is None:
                            pct = 100-route['routes'][risk['legs'][0]]['hazard']['loss_percent_max']
                        hazards.extend((pct, risk['survival_denominator']))
            _totals['prepare live balances, physical profile and hazards'] += _clock()-start
            t = _clock()
            if len(self.contexts)>=1024 or len(self.words)+12+len(rates or ())+len(hazards)>131072:
                raise ValueError("Diagnostic price packet limit")
            self.words.extend((demand,amount,policy_max,free_space,protect,ration_stock,limit,
                               prices['buy'],destination['buy'],outbound+back[1],
                               -1 if rates is None else len(rates),len(hazards)//2))
            if rates:
                self.words.extend(rates)
            self.words.extend(hazards)
            slot = [counts,None]
            self.rejections.append(slot)
            self.contexts.append((slot,city,escort,prices,mode,route,protect,free_space,outbound,back,days,
                                  previous_rations,backward,outward,market,counts,loading,cap))
            _totals['pack words and retain continuation'] += _clock()-t

        def evaluate(self):
            n = len(self.contexts)
            if not n:
                return
            t = _clock()
            output = array('i', [0]) * (5*n)
            _totals['allocate output'] += _clock()-t
            t = _clock()
            priceProcurementBatch(self.words, output)
            _totals['component call including both views and computation'] += _clock()-t
            _batches.append((n,self.words.itemsize*len(self.words),output.itemsize*len(output)))
            for i, context in enumerate(self.contexts):
                t = _clock()
                values = tuple(output[i*5:(i+1)*5])
                _totals['reconstruct output'] += _clock()-t
                yield context, values
            t = _clock()
            self.words = array('i')
            self.contexts.clear()
            del output
            _totals['release price inputs and output'] += _clock()-t

    end_rows = source.index("    self.work['evaluations']", end)
    tail = textwrap.dedent(source[end:end_rows])
    # General trading, manual orders and unscoped quotes keep their original path.
    prefix = source[:stage].replace('    roles={}', '    roles={}\n    packet = _Packet()')
    submit = """            packet.add(game,state,target,requested,city,policy,escort,ration_stock,amount,prices,
                       mode,route,protect,demand,free_space,destination,outbound,back,days,previous_rations,
                       backward,outward,market,counts,self.automatic)
    for context, values in packet.evaluate():
        (slot,city,escort,prices,mode,route,protect,free_space,outbound,back,days,previous_rations,backward,
         outward,market,counts,loading,cap) = context
        reason,cargo,net,gold,cost = values
        if reason:
            label = ('source_rations' if reason == 1 else 'no_net_delivery' if reason == 3 else
                     'route_capacity' if loading is not None and free_space>0 else 'destination_capacity')
            slot[1] = label
            continue
        ref = destination['buy']
        sold = 0
"""
    split = prefix.index('        for mode,route in outward:')
    prefix = prefix[:split] + '''        decision.add(city,policy,escort,ration_stock,amount,prices,counts,market,free_space,outward,backward)
    for city,policy,escort,ration_stock,amount,prices,counts,market,free_space,outward,backward in decision.rows():
''' + prefix[split:]
    prefix = prefix.replace('    packet = _Packet()', '    packet = _Packet()\n    decision = _Decision()')
    for reason in ('unsafe_ice', 'too_late_or_already_covered'):
        prefix = prefix.replace("counts['"+reason+"'] += 1", "packet.rejections.append((counts,'"+reason+"'))")
        prefix = prefix.replace("counts['"+reason+"']+=1", "packet.rejections.append((counts,'"+reason+"'))")
    flush = """    for counter, reason in packet.rejections:
        if reason is not None:
            counter[reason] += 1
    packet.rejections.clear()
"""
    batch = compile_options(prefix + submit + textwrap.indent(tail, '        ') + flush + source[end_rows:])
    batch.__globals__.update(_Packet=Packet, _Decision=Decision, _meal=procurement._meal)
    def dispatch(self, target, requested, **kwargs):
        if (not self.automatic or kwargs.get('purpose','procurement') != 'procurement'
                or kwargs.get('prepared') is None or kwargs.get('lane_reasons') is None):
            return _original_options(self,target,requested,**kwargs)
        return batch(self,target,requested,**kwargs)
    _priced_options = dispatch
    original_read = _read
    def _read():
        result = original_read()
        result['retained_batch_objects'] = sum(type(obj) in (Decision, Packet) for obj in gc.get_objects())
        result['online_batches'] = _batches
        result['decision_inputs'] = _decision_sizes
        result['portable_route_and_resource_bytes'] = _geometry_sizes
        return result

if _boundary_mode.endswith('-screen'):
    transport_candidates.Pass._city_routes = _original_page
    procurement.Planner._route_book = _route_book_before_probe
    procurement.logistics._safe_options = _safe_options_before_probe
    procurement._meal = _meal_before_probe
    batch.__globals__['_meal'] = _meal_before_probe
    procurement.Planner.options = dispatch
