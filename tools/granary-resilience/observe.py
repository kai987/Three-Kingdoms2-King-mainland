"""Paired opt-in smoke runs. Run from the repo root with PYTHONPATH=source."""
from hashlib import sha256
import json
import os
from pathlib import Path
from remake.session import CampaignSession
from remake import logistics_strategy

ARCHIVE = Path('docs/verification/granary-resilience')
OUT = Path(os.getenv('GRANARY_OUTPUT', ARCHIVE))
OPTIONS = json.loads((ARCHIVE/'options.json').read_text())


def run(case, seed, version, result, turns=12):
    ss = CampaignSession([Path('game/data/campaigns')/(case+'.json')], record_journal=False)
    ss.command('new', OPTIONS | dict(seed=seed, public_granary_version=version), 0)
    missing = []

    def meter(kind, data):
        if kind == 'city_meal_settled':
            missing.append(data['missing_grain'])

    with logistics_strategy.observing(meter):
        for _ in range(turns):
            turn = ss.game.state.turn
            missing.clear()
            ss.command('observe_turn', {}, ss.revision)
            s = ss.game.state
            assert s.turn == turn+1 and missing
            pool = s.extension['public_granary']
            rows = pool.get('safety', {}).values()
            if version == 2:
                assert pool['ai_turn'] == turn
            result['turns'].append(dict(turn=s.turn, stock=sum(c.grain for c in s.cities.values()),
                     damaged=sum(r['durability']<100 for r in rows), shortage=sum(n>0 for n in missing),
                     missing=sum(missing), meals=len(missing), works=sum(r['work']==turn for r in rows),
                     loss=sum(r['last']['loss']['grain'] for r in rows if r['last'].get('turn')==s.turn)))
    save = ss.export_save(compact=True)
    ss.load_save(save, ss.revision)
    assert save == ss.export_save(compact=True)
    result['save'] = sha256(json.dumps(save, sort_keys=True).encode()).hexdigest()
    result['stop'] = 'complete'


if __name__ == '__main__':
    results = []
    for case in ('184-02', '234-02'):
        for seed in (18402, 20810):
            for v in (1, 2):
                result = dict(case=case, seed=seed, version=v, turns=[], stop='incomplete')
                results.append(result)
                try:
                    run(case, seed, v, result)
                except Exception as error:
                    result['stop'] = repr(error)
                    import traceback
                    traceback.print_exc()
                (OUT/'observed.json').write_text(json.dumps(results, indent=2)+'\n')
                print(case, seed, v, result['stop'], len(result['turns']), flush=True)
    assert len(results) == 8 and all(r['stop']=='complete' for r in results)
