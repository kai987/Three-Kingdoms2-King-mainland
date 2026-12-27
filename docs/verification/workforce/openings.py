"""Audit both map scopes at every opening using the actual spectator census."""
import json
import sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, 'source')
from remake import workforce, industry, mining
from remake.session import CampaignSession

cfg = json.loads(Path('docs/verification/map-567/rules.json').read_text())
scenarios = sorted(Path('game/data/campaigns').glob('[0-9]*.json')) + [Path('game/data/supplements/279-11.json')]
assert len(scenarios) == 30
assert not mining.OLD & mining.RUINED and not (mining.RUINED | mining.OLD) - mining.SITES.keys()
for f in scenarios:
    for world in (False, True):
        ss = CampaignSession([f], record_journal=False)
        ss.command('new',dict(cfg, faction='observer', seed=18402, full_world=world,
                              agriculture=5, cattle_freight=True, industry=8),0)
        s=ss.game.state
        data=ss.export_save(compact=True)
        totals=workforce.view(s)
        assert totals.keys()==s.cities.keys()
        for city,r in totals.items():
            assert r['population']==s.extension['city_development']['cities'][city]['population']
            assert r['population']==r['free']+r['other']+sum(r['jobs'].values())
            assert r['free']>=0 and all(v>=0 for v in r['jobs'].values())
        sites=industry.pool(s)['mining']
        kinds=Counter(mining.scheme(k,0) for k in sites)
        assert len(sites)==(58 if world else 47)
        assert all(not r['running'] and not r['extracted'] and 'left' not in r for r in sites.values())
        assert ss.export_save(compact=True)==data
        ss.load_save(data,ss.revision)
        assert ss.export_save(compact=True)==data and workforce.view(ss.game.state)==totals
        print(f.stem,'world' if world else 'core',len(totals),len(sites),dict(kinds),flush=True)
