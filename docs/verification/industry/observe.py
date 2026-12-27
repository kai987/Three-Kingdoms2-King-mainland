"""Paired, sequential, full-world turn observations. Emit one JSON row per turn."""
from collections import defaultdict
from pathlib import Path
from time import perf_counter
import gc
import json
import sys

from sample import RULES as rules, CampaignSession, ind

def observe(path,seed,enabled,count):
    session = CampaignSession([path], record_journal=False)
    opts = dict(industry=7) if enabled else {}
    session.command('new',dict(rules,faction='observer',seed=seed,full_world=True,agriculture=5,cattle_freight=True,**opts),0)
    game = session.game
    for turn in range(1,count+1):
        start = perf_counter()
        game.command('observe_turn',{},game.revision)
        ms = round((perf_counter()-start)*1000)
        s = game.state
        assert s.turn==turn+1
        accounts = defaultdict(lambda:[0,0,0,0,0])
        for c in s.cities.values():
            if c.owner!='neutral':
                assert min(c.gold,c.grain,c.reserves)>=0
                account = accounts[c.owner]
                for i,x in enumerate((c.gold,c.grain,c.reserves,1,int(c.grain==0))):
                    account[i]+=x
        for o in s.officers.values():
            if o.alive and o.faction_id in accounts:
                accounts[o.faction_id][2]+=o.troops
        farm = s.extension['agriculture']
        freight = farm.get('freight',{})
        p=ind.pool(s) or {}
        print(json.dumps(dict(active=p.get('orders',[]),
              settlements=[r for r in p.get('archive',[]) if r['turn']==turn],
              stores={k:[r['spent'],r['stock'],r['arms'],r['produced'],r['consumed'],r['works']]
                      for k,r in p.get('towns',{}).items() if r['spent'] or r['used'] or r['arms'] or r['consumed']},
              freight=p.get('carrier',0),scenario=path.stem,seed=seed,trial=enabled,turn=turn,ms=ms,
              city=sorted([c.id,c.owner,c.gold,c.grain,c.reserves] for c in s.cities.values() if c.owner!='neutral'),
              factions=accounts,oxen=farm.get('market',{}),progress=freight.get('contracts',[]),
              history=[h for h in freight.get('history',[]) if h['turn']==turn],
              carrier=freight.get('carrier',0)),separators=(',',':')),flush=True)
    saved = session.export_save(compact=True)
    session.load_save(saved,session.revision)
    assert session.export_save(compact=True)==saved

if __name__=='__main__':
    count = int(sys.argv[1])
    for path in sorted(Path('game/data').glob('*/[0-9]*.json')):
        for seed in (3,2026):
            for enabled in (False,True) if seed==3 else (True,False):
                print(path.stem,seed,enabled,file=sys.stderr,flush=True)
                observe(path,seed,enabled,count)
                gc.collect()
