"""Measure exact per-faction route preparation and Pareto search on identical snapshots."""
from pathlib import Path
from hashlib import sha256
import sys, json, gzip
from time import process_time_ns
from remake.session import CampaignSession
from remake.campaign import digest
from remake import agriculture, cattle_routes

src=Path(sys.argv[1])
opts=json.loads((src/'options.json').read_text())[1]
session=CampaignSession([Path('game/data/campaigns/209-06.json')],record_journal=False)
session.command('new',opts|dict(faction='observer',seed=18402,difficulty='normal',lifespan='historical'),0)
for checkpoint in [99,153]:
    doc=session.game.export_save()
    doc.pop('checksum')
    doc['state']=json.load(gzip.open(src/'control'/f'turn{checkpoint}.json.gz'))
    doc['checksum']=digest(doc)
    session.game.load_save(doc,session.revision)
    game,state=session.game,session.game.state
    timings=[]
    targets=[(c.owner,c.id) for c in state.cities.values() if c.owner!='neutral']
    for i in range(8):
        started=process_time_ns()
        with agriculture.reading_duty(game,state):
            all_paths = [cattle_routes.search(game,state,city,cattle_routes.network(game,state,owner))
                         for owner,city in targets]
        elapsed=process_time_ns()-started
        if i:
            timings.append(elapsed)
    signature=[[(k, [[e.key for e in path] for path in v]) for k,v in sorted(row.items())] for row in all_paths]
    print(json.dumps(dict(checkpoint=checkpoint,cities=len(targets),timeNs=timings,
                          hash=sha256(json.dumps(signature).encode()).hexdigest())),flush=True)
