"""Exercise direct river orders with and without passage rights in the 234 opening."""
import json
from pathlib import Path
from remake.campaign import Campaign, Catalog
from remake.march_core import using_backend
from remake.map_211_legacy import EXTRA

catalog = Catalog(Path('game/data/campaigns/234-02.json'))
report = {}
for backend in ('python', 'rust'):
    with using_backend(backend):
        game = Campaign(catalog)
        game.command('new', dict(faction='wei', seed=2026), 0)
        state = game.state
        before = game.export_save()
        treaties = state.extension['diplomacy']['treaties']
        assert 'wei|wu' not in treaties
        result = {}
        for route in EXTRA:
            a, b, mode = route.split(':')
            for source, target in ((a, b), (b, a)):
                def preview():
                    return game._travel_path(state, source, target, 'wei', mode)
                normal = preview()
                treaties['wei|wu'] = state.turn+1
                opened = preview()
                del treaties['wei|wu']
                assert preview() == normal, route
                assert opened and [r['id'] for r in opened['routes']] == [route], route
                assert normal is None or normal == opened, route
                result[source+'-'+target] = dict(days=opened['days'], treaty_needed=normal is None)
        assert len(result) == 24
        assert game.export_save() == before
        if report:
            assert report == result
        report = result
print(json.dumps(report, indent=2))
