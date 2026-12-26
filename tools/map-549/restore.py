"""Load signed pre-review, pre-command saves without modifying the originals."""
import base64
import json
import sys
import zlib
from hashlib import sha256
from pathlib import Path

sys.path.insert(0, 'tools/map-547')
from observe import CampaignSession, cases, out
from remake import treasures

inputs = Path('docs/verification/map-547/states.sha256')
signatures = {p:h for h,p in (line.split() for line in inputs.read_text().splitlines())}
assert len(cases)*2 == len(signatures) == 60
for path in cases:
    for mode in ('regional','world'):
        session = CampaignSession([path],record_journal=False)
        name = f'{path.stem}-{mode}.json'
        save = json.loads((out/'saves'/name).read_text())
        prior = json.loads(zlib.decompress(base64.b64decode(save['deflate'])))
        canonical = json.dumps(prior,sort_keys=True,separators=(',',':')).encode()
        assert sha256(canonical).hexdigest() == signatures[name], name
        session.load_save(save, session.revision)
        current = session.game.to_dict()
        posts = current['extension']['treasury']
        assert posts['schema']==treasures.SCHEMA
        for key in ('rng','cities','soldiers'):
            assert current[key]==prior[key],(name,key)
        n = 0
        for city,post in prior['extension']['treasury']['cities'].items():
            if post['governor_mode']!='auto':
                assert post==posts['cities'][city],(name,city)
            n += post['governor']!=posts['cities'][city]['governor']
        compact = session.export_save(compact=True)
        session.load_save(compact,session.revision)
        assert session.export_save(compact=True)==compact
        print(name,n,'ok',flush=True)
