"""Census every opening at the actual point between grain dating and reconciliation."""
from collections import Counter
from hashlib import sha256
import sys
import gzip
import json
from pathlib import Path
from unittest.mock import patch

from remake import city_economy, fiscal, grain_rotation, opening_reserves, payroll, public_granary, strategic_granary
from remake.session import CampaignSession

ROOT = Path('build/relief43')
OPTIONS = json.loads((ROOT/'options.json').read_text())
PLAN = json.loads(Path('docs/verification/relief43/plan.json').read_text())
allocate = opening_reserves.allocate


def audit(game, state, version):
    ledger = grain_rotation.ledger(state)['cities']
    links, front = opening_reserves._network(game, state)
    seats = public_granary.headquarters(game, state)
    troops = city_economy.garrison_grain(game, state)
    groups = list(opening_reserves._districts(links)) + [[k] for k in state.cities if k not in links]
    assert len(state.cities) == sum(map(len, groups))
    for keys in groups:
        assert len({state.cities[k].owner for k in keys}) == 1
    rows = {}
    def capture():
        return {k: [c.gold, c.grain, [list(b) for b in ledger[k]['lots']]] for k,c in state.cities.items()}
    before = capture()
    for keys in groups:
        for k in keys:
            c = state.cities[k]
            due = payroll.monthly_due(state,c)
            grain = grain_rotation.monthly_need(game,state,k,troops) + due['grain']
            keep = 24 if seats.get(c.owner)==k else 18 if k in front or len(links.get(k,()))==1 else 12
            committed, earmarked = fiscal.commitments(state,c)
            hold = c.grain - strategic_granary.available(state,c) + earmarked
            rows[k] = dict(owner=c.owner, district=keys[0],size=len(keys),
                           months=keep, monthly=[due['gold'],grain],
                           floor=[committed+max(500, keep*due['gold']),hold+500+keep*grain],
                           capacity=public_granary.capacity(game,state,c,seats), before=before[k])
    allocate(game,state,version)
    after = capture()
    for keys in groups:
        def total(inv):
            lots=Counter()
            for k in keys:
                assert inv[k][1] == sum(n for _,_,n in inv[k][2])
                for month,kind,n in inv[k][2]:
                    lots[month,kind] += n
            return sum(inv[k][0] for k in keys), lots
        assert total(before)==total(after)
        for k in keys:
            row=rows[k]
            row['after']=after[k]
            assert len(keys)>1 or before[k]==after[k]
            assert after[k][1] <= max(row['capacity'],before[k][1])
            for i in (0,1):
                assert after[k][i]>=min(before[k][i],row['floor'][i])
    return rows


def census(version,seed=18402):
    suffix = "" if seed==18402 else "-"+str(seed)
    results = {}
    hashes = {}
    def checksum(s):
        blob = json.dumps(s.export_save(compact=True),sort_keys=True,separators=(',',':')).encode()
        return sha256(blob).hexdigest()
    for world, rules in zip(('core','full'), OPTIONS):
        for case in Path(PLAN['scenarios']).read_text().splitlines():
            if world=='core' and case=='279-11':
                continue
            key = world+'/'+case
            def observe(*args):
                assert key not in results
                results[key]=audit(*args)
            opts=dict(rules,seed=seed,faction='observer',difficulty='normal',
                      lifespan='historical',opening_reserves=version)
            folder = 'supplements' if case == '279-11' else 'campaigns'
            session=CampaignSession([Path('game/data')/folder/(case+'.json')],record_journal=False)
            with patch.object(opening_reserves,'allocate',side_effect=observe) as call:
                session.command('new',opts,0)
                call.assert_called_once()
                after = checksum(session)
                session.command('observe_turn',{},session.revision)
                call.assert_called_once()
            rows = results[key]
            if version == 2:
                baseline = CampaignSession([Path('game/data')/folder/(case+'.json')],record_journal=False)
                opts.pop('opening_reserves')
                baseline.command('new',opts,0)
                hashes[key] = checksum(baseline), after
                assert (hashes[key][0] != after) == any(r['before']!=r['after'] for r in rows.values())
            print(key,len(rows),sum(r['before']!=r['after'] for r in rows.values()),flush=True)
    assert len(results)==59
    if hashes:
        (ROOT/f'opening-digests{suffix}.json').write_text(json.dumps(hashes,indent=2)+'\n')
    (ROOT/('openings.json.gz' if version==1 else f'local-openings{suffix}.json.gz')).write_bytes(gzip.compress(json.dumps(results,separators=(',',':')).encode(),mtime=0))


if __name__=='__main__':
    census(*map(int,sys.argv[1:]))
