"""Capture and compare the exact client options for each starting month and map."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import hashlib
import json
import sys

from remake.session import CampaignSession
from remake import officer_bonds as bonds, marriage_register

BUILD = Path('build/kin50')
PLAN = json.loads(Path('docs/verification/kin50/plan.json').read_text())
SAMPLE = [(37,34),(37,29),(29,34),(987,736),(987,694),(526,516),(542,571),(582,580),
          (521,'ding'),(521,816),(521,526),(521,501),(526,459),(929,946),(262,263),(35,32)]


def capture(task):
    path, full, rules, check = task
    sess = CampaignSession([path], record_journal=False)
    args = dict(rules, faction='observer', seed=PLAN['seed'], difficulty='normal', lifespan='historical')
    sess.command('new',args,0)
    state = sess.game.state
    slots = {p.person_id:k for k,p in state.officers.items()}
    data = bonds.graph(state)
    pool = state.extension['households']
    pairs = {tuple(state.officers[k].person_id for k in row['parents']):row['secondary']
             for row in pool['couples'] if 'ended' not in row}
    date = state.year*100+state.month
    assert len(pairs)==len(pool['couples'])
    assert pairs == {(u.husband,u.wife):u.secondary(date) for u in marriage_register.DATED
                     if u.active(date) and u.husband in slots and u.wife in slots}
    m = sess.game.catalog.data.get('main_scenario',{})
    result = dict(name=path.stem,full=full,fiction=bool(m.get('fictional') or m.get('group')=='if'),
        draws=state.rng.draws, officers=len(slots), couples=len(pairs), edges=len(data['edges']),
        bonds={f'{x}-{y}':bonds.score(state,slots[marriage_register._pid(x)],slots[marriage_register._pid(y)])
               if marriage_register._pid(x) in slots and marriage_register._pid(y) in slots else None for x,y in SAMPLE})
    saved = sess.export_save(compact=True)
    digest = hashlib.sha256(json.dumps(saved,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    result['save'] = digest
    if check:
        from remake import opening_bonds, historical_women
        from collections import Counter
        assert data['version'] == 2
        expected = {}
        def expect(x,y,kind,value):
            if x in slots and y in slots:
                key = bonds.pair(slots[x],slots[y])
                expected[key] = kind,value
        for x,y,kind in opening_bonds.family_links(historical_women.present(state)):
            expect(x,y,kind,opening_bonds.DEFAULTS[kind])
        for u in marriage_register.DATED:
            if date < u.end and u.husband in slots and u.wife in slots:
                key = bonds.pair(slots[u.husband],slots[u.wife])
                if key not in expected or u.active(date):
                    expect(u.husband,u.wife,'match',80)
        if not result['fiction']:
            for x,y,value,why in opening_bonds.milestones(date):
                expect(x,y,why,value)
        for key,(kind,value) in expected.items():
            edge=data['edges'][key]
            assert edge['value']==value and kind in (edge['kind'], edge['why']), (path,key,kind,value,edge)
        assert all(k in expected or e['kind']=='sworn' for k,e in data['edges'].items())
        result['exceptions'] = {k:data['edges'][k]['value'] for k,(kind,v) in expected.items()
                                if kind in ('former','rift','succession','betray','oath')}
        result['checked'] = dict(sorted(Counter(k for k,v in expected.values()).items()))
        sess.load_save(saved,sess.revision)
        assert sess.export_save(compact=True)==saved
        for _ in range(3):
            sess.command('observe_turn',{},sess.revision)
        assert sess.game.state.turn==4
        result['turn'] = sess.game.state.turn
    return result


if __name__=='__main__':
    options=json.loads(Path('build/realm47/options.json').read_text())
    tasks=[(Path('game/data')/f,full,rules,'--check' in sys.argv)
           for index in ('campaigns','supplements')
           for f in json.loads(Path(f'game/data/{index}/index.json').read_text())['catalogs']
           for full,rules in enumerate(options)]
    with ProcessPoolExecutor(max_workers=4) as workers:
        for result in workers.map(capture,tasks):
            print(json.dumps(result,separators=(',',':')),flush=True)
