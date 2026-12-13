"""Count exact intersections of actual conservative route and ration-profile misses."""
from collections import Counter
import json
from pathlib import Path
import sys
from hashlib import sha256
from remake import ai_core, march_core, winter_forecast as forecast
from remake.campaign import Campaign, Catalog

ROOT = Path(__file__).resolve().parent


def replay(path):
    data=path.read_bytes()
    reference=json.loads((ROOT/'raw/736-A.json').read_bytes())
    assert sha256(data).hexdigest()==reference['input']
    src=json.loads(data)
    game=Campaign(Catalog(Path('game/data/campaigns')/(src['scenario'][8:]+'.json')),record_journal=False)
    original=forecast._project
    keys={}
    events=Counter()

    def observe(legs,ordinal,start,flags,visible,ice,conservative,*,meals=None):
        # Both LRU functions pass through here only when actually computing a miss.
        if conservative:
            local=sys._getframe(1).f_locals
            sig=(legs,ordinal,start,flags,local['marks'],local['ice_marks'])
            kind='profile' if meals is not None else 'strict'
            if sig in keys and kind!=keys[sig]:
                events[keys[sig]+'_then_'+kind]+=1
            keys[sig]=kind
        else:
            kind='expected'
        events[kind]+=1
        return original(legs,ordinal,start,flags,visible,ice,conservative,meals=meals)

    lib=march_core._load()
    ai_core.install_web(lambda raw:march_core._call_bytes(lib,raw.encode()).decode())
    results=[]
    with march_core.using_backend('python'):
        game.load_save(src,0)
        forecast._project=observe
        try:
            for ref in reference['views']:
                keys.clear()
                events.clear()
                game.command('observe_turn',{},game.revision)
                saved=game.export_save()
                assert saved['state']['rng']==ref['rng'] and saved['checksum']==ref['save']
                results.append(dict(turn=ref['turn'],save=ref['save'],rng=ref['rng'],misses=dict(events)))
        finally:
            forecast._project=original
    return results


if __name__=='__main__':
    assert __debug__
    print(json.dumps(replay(Path(sys.argv[1])),indent=2))
