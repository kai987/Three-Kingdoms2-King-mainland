"""Compare every reused value with its scalar implementation in a separate native run."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys

from remake import ai_core, logistics, march_core, regional_procurement
from remake import transport_candidates, transport_capacity, winter_forecast
from remake.campaign import Campaign, Catalog

HERE = Path(__file__).resolve().parent


def routes(counts):
    from remake.supply_batch import RouteBatch as batch
    original_init = batch.__init__
    original_profile = batch.profile
    original_shipment = batch.shipment
    original_trip = batch.trip
    original_meal = regional_procurement._meal

    def init(self, operation):
        original_init(self, operation)
        self.reference = transport_candidates.Pass(self.game, self.state, operation.owner,
            efficient=operation.efficient, features=operation.features)
        counts['batches'] += 1

    def profile(self, route):
        result = original_profile(self, route)
        assert result == transport_capacity.physical(self.game, self.state, route)
        counts['physical'] += 1
        return result

    def shipment(self, route, needed, limit):
        result = original_shipment(self, route, needed, limit)
        n = logistics.gross_shipment(self.game, route, needed, limit, state=self.state)
        assert result == (n, logistics.projected_grain(self.game, route, n, state=self.state))
        counts['shipment'] += 1
        return result

    def trip(self, route, back, ids, *, strict):
        result = original_trip(self, route, back, ids, strict=strict)
        assert result == self.reference.trip(route, back, ids, strict=strict)
        counts['strict_trip' if strict else 'trip'] += 1
        return result

    def meal(game, state, quote, escort, *, offset=0, batch=None):
        result = original_meal(game, state, quote, escort, offset=offset, batch=batch)
        if batch is not None:
            assert result == original_meal(game, state, quote, escort, offset=offset)
            counts['regional_meal'] += 1
        return result

    batch.__init__ = init
    batch.profile = profile
    batch.shipment = shipment
    batch.trip = trip
    regional_procurement._meal = meal


def calendar(counts):
    original_estimate = winter_forecast.ClearCalendar.estimate

    def estimate(self, game, state, quote, **kwargs):
        result = original_estimate(self, game, state, quote, **kwargs)
        assert result == winter_forecast.estimate(game, state, quote, **kwargs)
        limit = self.routes[id(quote)][1]
        hit = limit is not None and 0 <= kwargs.get('start_in', 0) <= limit[0]
        counts['certified' if hit else 'calendar_fallback'] += 1
        return result

    winter_forecast.ClearCalendar.estimate = estimate


def run(root, arm):
    if not __debug__:
        raise RuntimeError('Assertions required')
    counts = Counter()
    assert arm in ('R','F','B')
    assert hasattr(winter_forecast, 'ClearCalendar') == (arm in 'FB')
    assert Path('source/remake/supply_batch.py').is_file() == (arm in 'RB')
    if arm in 'RB':
        routes(counts)
    if arm in 'FB':
        calendar(counts)
    # Same AI JSON interface as the worker, backed by the local Rust library.
    lib = march_core._load()
    ai_core.install_web(lambda raw: march_core._call_bytes(lib, raw.encode()).decode())
    rows = []
    with march_core.using_backend('python'):
        for start in (1,181,721,736):
            receipt = json.loads((HERE/'raw'/f'{start}-A.json').read_bytes())
            data = (root/('735.json' if start==736 else f'inputs/{start-1:03d}.json')).read_bytes()
            assert sha256(data).hexdigest() == receipt['input']
            source = json.loads(data)
            game = Campaign(Catalog(Path('game/data/campaigns')/(source['scenario'][8:]+'.json')),record_journal=False)
            game.load_save(source,0)
            for ref in receipt['views']:
                counts.clear()
                game.command('observe_turn',{},game.revision)
                save = game.export_save()
                assert save['checksum']==ref['save'] and save['state']['rng']==ref['rng']
                rows.append(dict(turn=ref['turn'], counts=dict(counts), save=save['checksum'], rng=save['state']['rng']))
    return rows


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]), sys.argv[2]),indent=2))
