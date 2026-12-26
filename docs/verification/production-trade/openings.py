"""Paired openings. Do not count these as completed economic simulations."""
from hashlib import sha256
from pathlib import Path
from time import perf_counter
from remake.session import CampaignSession
from remake import agriculture as ag, domestic, cattle_routes as routes
import json
from sample import rules

print('scenario seed owner old_ms new_ms cities common_hash quotes result input_sha256',flush=True)
for source in sorted(Path('game/data').glob('*/[0-9]*.json')):
    data=json.loads(source.read_text())
    owner=next(k for k in ['shu','wu','wei',*data['initial_owners'].values()]
               if k!='neutral' and k in data['initial_owners'].values())
    for seed in (3,2026):
        elapsed=[]
        try:
            for test in (False,True):
                start=perf_counter()
                session=CampaignSession([source],record_journal=False)
                options=dict(cattle_freight=True) if test else {}
                view=session.command('new',dict(rules,seed=seed,faction=owner,agriculture=5,full_world=True,**options),0)
                elapsed.append(round(1000*(perf_counter()-start)))
                s=session.game.state
                canonical=session.game.to_dict()
                canonical['extension'][ag.FIELD].pop('freight',None)
                signature=sha256(json.dumps(canonical,sort_keys=True,separators=(',',':')).encode()).hexdigest()
                if not test:
                    old=signature
                    continue
                assert signature==old
                quotes=sum(len(row.get('farming',{}).get('oxen',{}).get('offers',[]))
                           for row in view['catalog']['city_agriculture'].values())
                before=session.export_save(compact=True)
                session.load_save(before,session.revision)
                assert before==session.export_save(compact=True)
            print(source.stem,seed,owner,*elapsed,len(s.cities),signature,quotes,'pass',sha256(source.read_bytes()).hexdigest(),flush=True)
        except Exception as e:
            print(source.stem,seed,owner,*elapsed,'stopped',repr(e),flush=True)
            raise
