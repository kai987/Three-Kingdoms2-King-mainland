"""Write stock saves first, then reload and compare against clean new campaigns."""
from pathlib import Path
import json
import sys

sys.path.insert(0, 'source')
from remake import mining, industry, workforce
from remake.session import CampaignSession

seed = json.loads(Path('docs/verification/map-567/rules.json').read_text())
files = sorted(Path('game/data/campaigns').glob('[0-9]*.json')) + [Path('game/data/supplements/279-11.json')]
assert len(files) == 30
work = Path('build/han-minerals/saves')
work.mkdir(parents=True, exist_ok=True)
new = json.loads(Path(__file__).with_name('expected.json').read_text())
baseline = '--baseline' in sys.argv
for file in files:
    for full in (False, True):
        ss = CampaignSession([file], record_journal=False)
        ss.command('new', dict(seed, faction='observer', seed=18402, full_world=full,
                               agriculture=5, cattle_freight=True, industry=8), 0)
        game = ss.game.state
        save = ss.export_save(compact=True)
        path = work/f'{file.stem}-{int(full)}.json'
        rows = industry.pool(game)['mining']
        expected = {} if baseline else {k:v for k,v in new.items() if full or v!='qiuci'}
        assert len(rows) == (63 if full else 47) + len(expected)
        assert {k: r['city'] for k, r in rows.items() if k in new} == expected
        assert all(not r['running'] and not r['level'] and not r['extracted'] for r in rows.values())
        assert sorted(rows) == sorted(s['id'] for s in mining.view(game))
        labor = workforce.view(game)
        for r in labor.values():
            assert r['population'] == r['other'] + r['free'] + sum(r['jobs'].values())
        if baseline:
            path.write_text(json.dumps(save, ensure_ascii=False))
        else:
            ss.load_save(json.loads(path.read_text()), ss.revision)
            assert ss.export_save(compact=True) == save, path
            ss.load_save(save, ss.revision)
            assert ss.export_save(compact=True) == save and workforce.view(ss.game.state) == labor
        print(file.stem, 'full' if full else 'core', len(rows), len(labor), 'base' if baseline else 'matched', flush=True)
