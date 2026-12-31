"""Keep the rules constant and vary only the revised starting owner."""
from pathlib import Path
from unittest.mock import patch
from collections import Counter
import json
import hashlib
from remake import households as h, san14_opening_posts as posts
from remake.session import CampaignSession

base=posts.apply


def rows(options,owner):
    def change(data):
        base(data)
        data['initial_owners']['hefei']=owner
    with patch.object(posts,'apply',change):
        sess=CampaignSession([Path('game/data/campaigns/200-01.json')],record_journal=False)
        sess.command('new',dict(options,faction='observer',seed=2026,difficulty='normal',lifespan='historical'),0)
        g=sess.game
        s=g.state
        choices=list(h._candidates(g,s,ai_owners=set(s.extension['leaders'])))
        payload=json.dumps(sess.export_save(compact=True),sort_keys=True,separators=(',',':'))
        limits=Counter(p['limit'] for p in choices if not p['female'])
        groups=Counter((bool(p.get('pool_only')),p['female']) for p in choices)
        print(owner,s.cities['hefei'].owner,hashlib.sha256(payload.encode()).hexdigest(),limits,groups,flush=True)
        return {(p['key'],p['city'],p['limit']) for p in choices if not p.get('pool_only')}


for rules in json.loads(Path('docs/verification/kin54/options.json').read_text()):
    a,b=rows(rules,'neutral'),rows(rules,'wu')
    assert a==b,(a-b,b-a)
