import json, sys, time, hashlib
from pathlib import Path
from remake.session import CampaignSession
from remake.campaign import digest
from remake.march_core import backend_status
for chapter, name in [('184-02','yellow1'),('208-10','chibi44')]:
    game=CampaignSession([Path('game/data/campaigns') / (chapter+'.json')], record_journal=False)
    game.load_save(json.loads((Path('build/runtime-study') / (name+'.json')).read_text()), 0)
    rows=[]
    for i in range(7):
        start=time.process_time()
        view=game.command('observe_turn',{},game.revision)
        ms=1000*(time.process_time()-start)
        rows.append([ms,game.export_save()['checksum'],digest(view)])
    print(json.dumps(dict(case=chapter,results=rows,backend=backend_status()['engine'])),flush=True)
