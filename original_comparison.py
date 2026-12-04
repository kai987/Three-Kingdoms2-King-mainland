"""Use PYTHONPATH from the revision under test; run from its repository root."""
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch
import sys,json
from remake import faction_economy
from remake.campaign import digest
from remake.session import CampaignSession
from contextlib import ExitStack
for path in map(Path,sys.argv[1:]):
    save=json.loads(path.read_bytes())
    chapter=save['scenario'].removeprefix('mainland')
    s=CampaignSession([Path('game/data/campaigns')/(chapter+'.json')],record_journal=False)
    s.load_save(save,0)
    traces=[]
    scalar=faction_economy._forecast
    def reference(game,state,city,*args):
        result=scalar(game,state,city,*args)
        traces.append(digest([city.id,asdict(result)]))
        return result
    def candidate(game,state,jobs,turns):
        current=batch(game,state,jobs,turns)
        traces.extend(digest([key,asdict(current[key])]) for key in jobs)
        return current
    with ExitStack() as stack:
        if hasattr(faction_economy,'_forecast_batch'):
            batch=faction_economy._forecast_batch
            stack.enter_context(patch.object(faction_economy,'_forecast_batch',candidate))
        else:
            stack.enter_context(patch.object(faction_economy,'_forecast',reference))
        for i in range(7):
            traces.clear()
            view=s.command('observe_turn',{},s.revision)
            actual=s.export_save()
            print(json.dumps(dict(case=chapter,turn=actual['state']['turn'],forecast_count=len(traces),
                forecasts=digest(traces),view=digest(view),save=actual['checksum'],rng=actual['state']['rng'])),flush=True)
