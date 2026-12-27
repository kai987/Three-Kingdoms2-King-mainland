"""Reproduce a captured construction reserve at the end of a turn."""
import sys, json
from pathlib import Path
sys.path.insert(0,'tools/grain-security')
import observe
from remake import public_granary as grain, fiscal
observe.ROOT=Path('build/grain-security/carry')
valid=grain.validate
refund=fiscal.refund
def watch(game,state):
    try:
        valid(game,state)
    except ValueError:
        pool=state.extension[grain.POOL]
        seats=grain.headquarters(game,state)
        for k,c in state.cities.items():
            cap=grain.capacity(game,state,c,seats)
            if c.grain>cap or k in pool['carry']:
                print(json.dumps(dict(turn=state.turn,city=k,owner=c.owner,grain=c.grain,capacity=cap,level=pool['levels'].get(k),carry=pool['carry'].get(k))),flush=True)
        raise
def log(c,site):
    if site.get('rations'):
        print('refund',c.id,c.grain,site['rations'],flush=True)
    return refund(c,site)
grain.validate=watch
fiscal.refund=log
sys.exit(observe.one('final','18402/197-07'))
