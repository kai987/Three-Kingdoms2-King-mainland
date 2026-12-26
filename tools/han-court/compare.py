"""Compare all source identities and load exact saves generated at the baseline."""
import json
from pathlib import Path
from baseline import OUT, paths, digest, summary
from remake.campaign import Catalog
from remake.session import CampaignSession
from remake import han_court

baseline = json.loads(Path('docs/verification/han-court/baseline.json').read_bytes())
report = dict(unchanged=[], openings={}, unmatched=[], stopped=[])
for path in paths():
    key = path.stem
    before, previous = baseline['inputs'][key]
    base = Catalog(path, playable=True)
    assert digest(path.read_bytes()) == before
    if key not in ('184-02','188-06'):
        assert base.sha256 == previous
        report['unchanged'].append(key)
        continue
    assert base.sha256 != previous
    session = CampaignSession([path], record_journal=False)
    for full in (False, True):
        name = key + ('-world' if full else '-core')
        original = baseline['saves'][name]
        raw = (OUT / (name+'.json')).read_bytes()
        assert digest(raw) == original['sha256']
        legacy = json.loads(raw)
        session.load_save(legacy, session.revision)
        assert session.export_save() == legacy
        assert summary(session.game)['ruler'] == 131
        old = session.game.state
        session.command('new', dict(faction='han', seed=18402, full_world=full), session.revision)
        game = session.game
        current = summary(game)
        assert current['ownership'] == original['ownership']
        assert current['troops'] == original['troops']
        assert current['ruler'] == game.catalog.ids[han_court.LING]
        assert current['henan'] == sorted(original['henan']+[current['ruler']])
        assert set(game.state.officers) == set(old.officers) | {current['ruler']}
        assert all(o.troops == game.state.officers[k].troops for k, o in old.officers.items())
        for key_id, city in old.cities.items():
            new = game.state.cities[key_id]
            assert (city.gold, city.grain, city.reserves) == (new.gold, new.grain, new.reserves)
        fresh = session.export_save()
        session.load_save(fresh, session.revision)
        assert session.export_save() == fresh
        report['openings'][name] = dict(old_restored=True, new_restored=True, **current,
                                         cities_checked=len(old.cities), officers_checked=len(old.officers),
                                         new_sha256=digest(json.dumps(fresh, sort_keys=True).encode()))
assert len(report['unchanged']) == 28 and set(report['openings']) == set(baseline['saves'])
print(json.dumps(report, indent=2, sort_keys=True))
