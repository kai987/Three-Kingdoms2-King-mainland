"""Cross-check the time bounds on legal directed legs from all four checkpoints."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from remake import march_core, route_hazards, winter_forecast as forecast, winter_travel
from remake.campaign import Campaign, Catalog


def check(base):
    root = Path(__file__).resolve().parent
    inputs = json.loads((root.parent/'observer-negative-lane-optimization'/'identity.json').read_bytes())['inputs']
    for t in (736,721,181,1):
        raw = (base/('735.json' if t == 736 else f'inputs/{t-1:03d}.json')).read_bytes()
        assert sha256(raw).hexdigest() == inputs[str(t)]
        save = json.loads(raw)
        catalog = Catalog(Path('game/data/campaigns') / (save['scenario'][8:] + '.json'))
        game = Campaign(catalog, record_journal=False)
        game.load_save(save,0)
        state = game.state
        before = game.export_save()['checksum']
        counts = Counter()
        proofs = sha256()
        legs = {}
        for road in sorted(game._known_routes(state), key=lambda r:r['id']):
            a,b = road['from'],road['to']
            for u,v in ((a,b),(b,a)):
                if not route_hazards.route_allowed(catalog.data,road,u,v):
                    continue
                leg = route_hazards.evaluate_leg(catalog.data,road,u,v,state.month)
                quote = game._quote([u,v],[leg])
                window = forecast.unfrozen_window(game,state,quote,legs)
                counts['directions'] += 1
                if window is None:
                    counts['fallback'] += 1
                    continue
                low,high=window
                counts['bounded_by_proof'] += 1
                assert not winter_travel.route_risk(game,state,quote,10)
                for delay in (0,1,19,20,89,180,359):
                    for strict in (False,True):
                        full=forecast.estimate(game,state,quote,start_in=delay,conservative=strict)
                        days=full['expected_arrival_days']
                        assert not full['bounded'] and not full['currently_blocked']
                        assert low<=days<=high and full['total_ration_weight']>0
                        counts['projections']+=1
                        proofs.update(repr((road['id'],u,v,delay,strict,window,days)).encode())
        assert before == game.export_save()['checksum']
        yield dict(turn=t,input=inputs[str(t)],counts=dict(counts),proof=proofs.hexdigest())


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Run with assertions enabled')
    with march_core.using_backend('python'):
        print(json.dumps(list(check(Path(sys.argv[1]))),indent=2))
