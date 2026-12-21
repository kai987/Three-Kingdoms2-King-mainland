"""Benchmark end-to-end observe commands, then fingerprint views, saves and RNG."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter, process_time
from remake import diplomacy, diplomacy_ai, diplomacy_envoys, historical_campaigns
from remake.session import CampaignSession

def checksum(value):
    return sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()

def count(module, name):
    original = getattr(module, name)
    def wrapped(*args, **kwargs):
        calls[name] += 1
        return original(*args, **kwargs)
    setattr(module, name, wrapped)

calls = Counter()
if '--counts' in sys.argv:
    for mod, name in [(diplomacy_ai,'orders'), (diplomacy_ai,'_frontiers'), (diplomacy,'faction_power'),
                      (historical_campaigns,'_priority_event'), (diplomacy,'gift_space')]:
        count(mod,name)

for name,world in [('campaigns/208-10', False),('campaigns/208-10', True),('supplements/279-11', True)]:
    session = CampaignSession([Path('game/data') / (name+'.json')], record_journal=False)
    session.command('new', dict(faction='observer', seed=2026, full_world=world), 0)
    for turn in range(1,5):
        calls.clear()
        wall, cpu = perf_counter(), process_time()
        view = session.command('observe_turn', {}, session.revision)
        elapsed, used = perf_counter()-wall, process_time()-cpu
        state = session.game.state
        missions = diplomacy_envoys._missions(state)
        lanes = Counter((r['owner'],r['target']) for r in missions.values())
        print(json.dumps(dict(scene=name,world=world,turn=turn,wall=elapsed,cpu=used,calls=calls,
                         duplicate=sum(n-1 for n in lanes.values()),missions=len(missions),
                         draws=state.rng.draws,save=checksum(session.export_save(compact=True)),
                         view=checksum(view))),flush=True)
