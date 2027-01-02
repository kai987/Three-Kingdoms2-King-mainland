"""Count real decisions and view work separately, never inside the performance replay."""
from collections import Counter
from hashlib import sha256
import cProfile
import json
from pathlib import Path
import pstats
import sys
sys.path.insert(0, 'tools/engine80')
from inputs import session
from remake import campaign, session as host, transport_candidates as tc
from remake import faction_economy as fe, transport_coordination as co, view_transport

output = Path(sys.argv[1])
counts = Counter()
pages = sha256()
profile, view = cProfile.Profile(), cProfile.Profile()
phase = 'other'
scope = 'other'
def wrap(cls, name, profiler, label):
    method = getattr(cls, name)
    def trace(*args, **kwargs):
        global scope
        previous, scope = scope, label
        try:
            return profiler.runcall(method, *args, **kwargs)
        finally:
            scope = previous
    setattr(cls, name, trace)

run, plan, build = co.run, fe.plan, tc.Pass.build
def schedule(game, state, owner, label, **kw):
    global phase
    previous, phase = phase, label
    try:
        return run(game, state, owner, label, **kw)
    finally:
        phase = previous

def budgets(*args, **kw):
    if scope == 'ai':
        who = phase if phase != 'other' else sys._getframe(1).f_code.co_name
        counts['plan ' + who] += 1
    return plan(*args, **kw)

def offers(self, demands, *args, **kwargs):
    counts['page ' + phase] += 1
    counts['demands ' + phase] += len(demands)
    result = build(self, demands, *args, **kwargs)
    counts['offers ' + phase] += len(result)
    # Include empty pages and order. Do not install a transport observer,
    # which intentionally disables some of the production reuse paths.
    data = (index, self.state.turn, phase, self.owner, [r.episode for r in demands],
            [co._row_view(r) for r in result])
    pages.update(json.dumps(data, sort_keys=True).encode() + b'\n')
    return result

def calls(profiler, targets):
    result = Counter()
    for (file, _, name), row in pstats.Stats(profiler).stats.items():
        key = Path(file).stem + '.' + name
        if '/remake/' in file and key in targets:
            result[key] += row[1]
    return {key: result[key] for key in targets}


def rows(profiler):
    table = [(Path(f).name, n, k, v[1], round(v[2], 5), round(v[3], 5))
             for (f, n, k), v in pstats.Stats(profiler).stats.items()
             if '/remake/' in f or f.endswith('copy.py')]
    return sorted(table, key=lambda r: -r[-1])[:180]

co.run, fe.plan, tc.Pass.build = schedule, budgets, offers
wrap(campaign.Campaign, '_ai', profile, 'ai')
wrap(campaign.Campaign, 'view', view, 'view')
wrap(host.CampaignSession, '_campaign_view', view, 'view')
for index in (0, 1):
    s = session(index)
    for _ in range(3):
        with view_transport.encoding_response():
            s.command('observe_turn', {}, s.revision)
ai_counts = calls(profile, ('faction_economy.plan', 'travel._quote', 'grain_delivery.remaining_turns',
                           'logistics._safe_options', 'winter_transport.seasonal_meals',
                           'transport_emergency.__init__', 'faction_economy.balance'))
view_counts = calls(view, ('faction_economy.pending', 'city_development.adjust_income', 'disaster_costs._district',
                           'facility_equipment.item', 'agriculture.rates'))
output.write_text(json.dumps(dict(counts=counts, pages=pages.hexdigest(), ai_counts=ai_counts,
                                  view_counts=view_counts, ai=rows(profile), view=rows(view)), indent=1)+'\n')
print(counts)
