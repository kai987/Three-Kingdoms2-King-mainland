"""Untimed replay. Independently rebuild each priced plan on the same live state."""
from collections import Counter
from functools import wraps
from hashlib import sha256
from pathlib import Path
import json
import sys

from remake import ai_core, faction_economy as economy, march_core
from remake.campaign import Campaign, Catalog

HERE = Path(__file__).resolve().parent


def run(base):
    reference = json.loads((HERE/'raw/plans-A.json').read_bytes())
    original = economy.plan
    counts = Counter()
    plan_digests = []

    @wraps(original)
    def audit(game, state, owner, **kwargs):
        assert kwargs.get('base') is None
        priced = original(game, state, owner, **kwargs)
        phase = getattr(game, '_ai_routes', None)
        inputs = {k:v for k,v in kwargs.items() if not k.endswith('_memo')}
        # Suppress both phase storage and the caller's incremental dictionaries.
        # Keep date, scenario, technology, resource state and planning horizon.
        try:
            if phase is not None:
                game._ai_routes = None
            fresh = original(game, state, owner, **inputs)
        finally:
            if phase is not None:
                game._ai_routes = phase
        assert priced==fresh and repr(priced)==repr(fresh), (state.turn,owner,counts['plans'])
        plan_digests.append(sha256(repr(priced).encode()).hexdigest())
        counts.update(plans=1, cities=len(priced.cities), commitments=len(priced.commitments.held),
                      scheduler=int(kwargs.get('economy_memo') is not None))
        return priced

    economy.plan = audit
    lib = march_core._load()
    ai_core.install_web(lambda raw:march_core._call_bytes(lib,raw.encode()).decode())
    reports = []
    with march_core.using_backend('python'):
        for start in (736,721,181,1):
            raw = (base/('735.json' if start==736 else f'inputs/{start-1:03d}.json')).read_bytes()
            receipt = json.loads((HERE/'raw'/f'{start}-A.json').read_bytes())
            assert sha256(raw).hexdigest()==receipt['input']
            src = json.loads(raw)
            game = Campaign(Catalog(Path('game/data/campaigns')/(src['scenario'][8:]+'.json')),record_journal=False)
            game.load_save(src,0)
            for view in receipt['views']:
                counts.clear()
                plan_digests.clear()
                game.command('observe_turn',{},game.revision)
                save = game.export_save()
                row = reference[len(reports)]
                assert view['turn']==row['turn']
                assert plan_digests==[p[-1] for p in row['plans']]
                assert (save['checksum'],save['state']['rng'])==(view['save'],view['rng'])
                reports.append(dict(turn=view['turn'],counts=dict(counts),save=view['save'],rng=view['rng'],
                                    plans_sha256=sha256(''.join(plan_digests).encode()).hexdigest()))
    return reports


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Use assertions')
    print(json.dumps(run(Path(sys.argv[1])),indent=2))
