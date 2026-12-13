"""Untimed fresh offers and ordered failure receipts on the same real decisions."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import re
import sys

from remake import ai_core, march_core, winter_forecast, winter_weather, transport_candidates
from remake.campaign import Campaign, Catalog

REF=Path(__file__).resolve().parent.parent/'observer-integrated-planning'/'raw'


def observe(path):
    core=march_core._load()
    ai_core.install_web(lambda raw:march_core._call_bytes(core,raw.encode()).decode())
    original=transport_candidates.Pass._city_routes
    batch=transport_candidates.Pass.build
    projection=winter_forecast._project
    counters,causes=Counter(),Counter()
    groups,pages=[],[]
    scope=None
    def routes(op, needs, plan, *, sources=None):
        nonlocal scope
        counts=Counter()
        size='wide' if sources and len(sources)>2 else 'small'
        ordered=sha256()
        labels=[]
        def record(offer):
            ordered.update(repr(offer).encode())
            counts[offer.channel]+=1
        iterator=original(op,needs,plan,sources=sources)
        while True:
            scope=size
            try:
                item=next(iterator)
            except StopIteration:
                break
            finally:
                scope=None
            record(item)
            yield item
        counters[size+'_calls']+=1
        counters[size+'_offers']+=sum(counts.values())
        counters[size+'_sources']+=len(sources) if sources else len(plan.budgets)
        counters[size+'_demands']+=len(needs)
        for (source,target),reasons in (op.lane_reasons or {}).items():
            causes.update(reasons)
            if reasons:
                labels.append((source,target,tuple(reasons.items())))
        counters[size+'_rejected_lanes']+=len(labels)
        groups.append([len(sources) if sources is not None else None,len(needs),dict(counts),
                       ordered.hexdigest(),sha256(repr(sorted(labels)).encode()).hexdigest()])

    def build(op,*args,**kwargs):
        result=batch(op,*args,**kwargs)
        rejected=[(k,tuple(v.items())) for k,v in op.failures.items()]
        # Relief offers include a live Planner. Only its process address varies.
        page=re.sub(r'<remake\.army_relief\.Planner object at 0x[0-9a-f]+>',
                    '<remake.army_relief.Planner>',repr((result,rejected)))
        assert ' object at 0x' not in page
        pages.append(sha256(page.encode()).hexdigest())
        return result

    def project(legs,ordinal,start,flags,visible,ice,conservative,*,meals=None):
        if scope:
            counters[scope+'_projections']+=1
            counters['depart_later' if start else 'depart_now']+=1
            counters['strict' if conservative else 'expected']+=1
            counters['leg_visits']+=len(legs)
            counters['part_visits']+=sum(len(parts) for parts,_ in legs)
        return projection(legs,ordinal,start,flags,visible,ice,conservative,meals=meals)

    transport_candidates.Pass._city_routes=routes
    transport_candidates.Pass.build=build
    winter_forecast._project=project
    log=[]
    with march_core.using_backend('python'):
        for start in (736,721,181,1):
            data=(path/('735.json' if start==736 else f'inputs/{start-1:03d}.json')).read_bytes()
            ref=json.loads((REF/f'{start}-A.json').read_bytes())
            assert sha256(data).hexdigest()==ref['input']
            src=json.loads(data)
            game=Campaign(Catalog(Path('game/data/campaigns')/(src['scenario'][8:]+'.json')),record_journal=False)
            game.load_save(src,0)
            for view in ref['views']:
                counters.clear()
                causes.clear()
                groups.clear()
                pages.clear()
                calm=not winter_weather.movement(game.state)
                game.command('observe_turn',{},game.revision)
                saved=game.export_save()
                assert (saved['checksum'],saved['state']['rng'])==(view['save'],view['rng'])
                log.append(dict(turn=view['turn'],save=view['save'],rng=view['rng'],calm=calm,
                                groups=groups.copy(),pages=pages.copy(),work=dict(counters),reasons=dict(causes)))
    return log


if __name__=='__main__':
    assert __debug__
    print(json.dumps(observe(Path(sys.argv[1])),separators=(',',':')))
