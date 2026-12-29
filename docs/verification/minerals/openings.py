"""Re-run from the repository root with python3 -B docs/verification/minerals/openings.py."""
import json
from collections import Counter
from pathlib import Path
import sys

sys.path.insert(0, "source")
from remake import industry, mining
from remake.session import CampaignSession

rules = json.loads(Path('docs/verification/map-567/rules.json').read_text())
files = sorted(Path('game/data/campaigns').glob('[0-9]*.json'))+[Path('game/data/supplements/279-11.json')]
assert len(files) == 30
for f in files:
    for expanded in (False, True):
        ss = CampaignSession([f], record_journal=False)
        ss.command('new', dict(rules, faction='observer', seed=18402, full_world=expanded,
                              agriculture=5, cattle_freight=True, industry=8), 0)
        s = ss.game.state
        rows = mining.view(s)
        p = industry.pool(s)
        assert len(rows) == len(p['mining'])
        assert {r['id'] for r in rows} == p['mining'].keys()
        assert all(s.cities[r['city']].id == r['city'] and not r['running'] for r in rows)
        if expanded:
            assert len(rows) == len(mining.SITES)
        assert not any(industry.stock(t, g) for t in p['towns'].values() for g in ('iron', 'salt'))
        saved = ss.export_save(compact=True)
        ss.load_save(saved, ss.revision)
        assert ss.export_save(compact=True) == saved
        print(f.stem, 'world' if expanded else 'core', len(rows), len(set(r['city'] for r in rows)),
              json.dumps(Counter(r['kind'] for r in rows),sort_keys=True),flush=True)
