"""Native call attribution inside fresh supply enumeration. Never used for latency."""
import cProfile
from hashlib import sha256
import json
from pathlib import Path
import pstats
import sys

from remake import ai_core, march_core, transport_candidates as candidates
from remake.campaign import Campaign, Catalog


def measure(base, turn):
    reference = Path(__file__).resolve().parent.parent/'observer-supply-isolation'/'raw'/f'{turn}-A.json'
    reference = json.loads(reference.read_bytes())
    data = (base/('735.json' if turn==736 else f'inputs/{turn-1:03d}.json')).read_bytes()
    assert sha256(data).hexdigest()==reference['input']
    src = json.loads(data)
    game = Campaign(Catalog(Path('game/data/campaigns')/(src['scenario'][8:]+'.json')),record_journal=False)
    game.load_save(src,0)
    original = candidates.Pass._city_routes
    p = cProfile.Profile()
    def measured(op, demands, plan, *, sources=None):
        rows = original(op,demands,plan,sources=sources)
        while True:
            p.enable()
            try:
                offer = next(rows)
            except StopIteration:
                return
            finally:
                p.disable()
            yield offer
    candidates.Pass._city_routes = measured
    try:
        game.command('observe_turn',{},game.revision)
    finally:
        candidates.Pass._city_routes = original
    saved = game.export_save()
    expected = reference['views'][0]
    assert expected['save']==saved['checksum'] and expected['rng']==saved['state']['rng']
    stats = []
    samples = pstats.Stats(p).stats if p.getstats() else {}
    for (name,line,func),(cc,n,own,total,_) in samples.items():
        if '/remake/' in name:
            stats.append([Path(name).name,line,func,n,round(own*1e6),round(total*1e6)])
    return dict(turn=turn,save=saved['checksum'],rng=expected['rng'],
                fields=['module','line','function','calls','own_us','inclusive_us'],
                rows=sorted(stats,key=lambda x:(-x[4],x[0],x[1])))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    lib = march_core._load()
    ai_core.install_web(lambda raw:march_core._call_bytes(lib,raw.encode()).decode())
    with march_core.using_backend('python'):
        print(json.dumps([measure(Path(sys.argv[1]),turn) for turn in (736,721,181,1)],separators=(',',':')))
