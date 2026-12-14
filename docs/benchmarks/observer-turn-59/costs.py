"""Separate native attribution. Count work using the same Rust request interface as the worker."""
from hashlib import sha256
from pathlib import Path
import cProfile
import json
import pstats
import sys

from remake import ai_core, march_core
from remake.campaign import Campaign, Catalog


def replay(base):
    lib = march_core._load()
    ai_core.install_web(lambda raw:march_core._call_bytes(lib,raw.encode()).decode())
    result=[]
    with march_core.using_backend('python'):
        for start in (736,721,181,1):
            ref=json.loads((Path(__file__).resolve().parent.parent/'observer-enumeration'/'raw'/f'{start}-E.json').read_bytes())
            raw=(base/('735.json' if start==736 else f'inputs/{start-1:03d}.json')).read_bytes()
            assert sha256(raw).hexdigest()==ref['input']
            src=json.loads(raw)
            game=Campaign(Catalog(Path('game/data/campaigns')/(src['scenario'][8:]+'.json')),record_journal=False)
            game.load_save(src,0)
            for view in ref['views'][:5 if start==736 else 1]:
                pr=cProfile.Profile()
                pr.runcall(game.command,'observe_turn',{},game.revision)
                saved=game.export_save()
                assert (saved['checksum'],saved['state']['rng'])==(view['save'],view['rng'])
                entries=[]
                for (file,line,name),(cc,n,own,incl,_) in pstats.Stats(pr).stats.items():
                    if '/remake/' in file:
                        entries.append([Path(file).stem+'.'+name,line,n,round(own*1e6),round(incl*1e6)])
                result.append(dict(turn=view['turn'],save=view['save'],rng=view['rng'],
                                   rows=sorted(entries,key=lambda r:(-r[3],r[0],r[1]))))
    return result


if __name__=='__main__':
    assert __debug__
    print(json.dumps(replay(Path(sys.argv[1])),separators=(',',':')))
