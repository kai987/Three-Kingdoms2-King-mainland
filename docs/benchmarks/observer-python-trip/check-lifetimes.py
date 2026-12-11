"""Controlled cache lifetime check, isolated from latency samples."""
from pathlib import Path
import runpy
from remake.campaign import Campaign, Catalog
from remake import transport_candidates as tc

kernel=tc._trip_kernel
assert kernel is not None
def build_game(scenario):
    return Campaign(Catalog(Path('/tk2/game/data/campaigns/'+scenario+'.json')),record_journal=False)

game=build_game('227-02')
game.load_save(json.loads(Path('/tmp/pilot.json').read_bytes()),0)
route=runpy.run_path('/tmp/probes/compare-seasonal-projections.py')['examples'](game)['land'][0]
leg=route['routes'][0]
def resolve(owner, days):
    part=dict(leg,days=days)
    quote={'routes':[part]}
    key=((part['id'],part['from'],part['to'],days,part.get('water_days'),part.get('embark_days')),)
    return key,kernel._layout(owner,quote,key)

first,_=resolve(game,1)
for days in range(2,1025):
    resolve(game,days)
assert len(kernel._layouts)==kernel.MAX_LAYOUTS==1024
_,entry=resolve(game,1)
second,_=resolve(game,1025)
assert first in kernel._layouts and len(kernel._layouts)==1024
assert next(iter(kernel._layouts))[0][3]==3
changed=build_game('184-02')
_,replacement=resolve(changed,1)
assert kernel._catalog() is changed.catalog and entry is not replacement and list(kernel._layouts)==[first]
json.dumps(dict(limit=kernel.MAX_LAYOUTS,evicted_oldest_untouched=True,retained_recent=True,
                new_catalog_entries=len(kernel._layouts),new_catalog_identity=True))
