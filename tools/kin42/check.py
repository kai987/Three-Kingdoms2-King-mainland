"""Audit the exact client rules against both maps, save/load and three observer turns."""
from concurrent.futures import ProcessPoolExecutor
import csv
import hashlib
import json
from pathlib import Path
import subprocess
from unittest.mock import patch

from remake import households, marriage_register as reg, officer_bonds
from remake.session import CampaignSession

OUT = Path('build/kin42')
PLAN = json.loads(Path('docs/verification/kin42/plan.json').read_text())


def sample(task):
    path, full, rules = task
    s = CampaignSession([path], record_journal=False)
    args = dict(rules, faction='observer', seed=PLAN['seed'], difficulty='normal', lifespan='historical')
    with patch.object(households, 'seed_opening', wraps=households.seed_opening) as seed:
        v = s.command('new', args, 0)
        assert seed.call_count == 1 and bool(v['catalog'].get('full_world')) == full
        state = s.game.state
        start = state.year * 100 + state.month
        assert start == int(path.stem[:7].replace('-', ''))
        ids = {p.person_id:k for k,p in state.officers.items() if p.alive}
        rows = state.extension['households']['couples']
        assert len(ids) == len(state.officers)
        expected, missing = {}, []
        for u in reg.DATED:
            if not u.start <= start < u.end:
                continue
            absent = [p for p in (u.husband, u.wife) if p not in ids]
            if absent:
                missing.append([u.husband,u.wife,*absent])
            else:
                expected[u.husband, u.wife] = u.primary is None or start < u.primary
        matches = {}
        wives, women = set(), set()
        for r in rows:
            a,b = r['parents']
            assert r['opening'] and r['kind']=='internal' and 'due' not in r and 'ended' not in r
            assert b not in women and (r['secondary'] or a not in wives)
            assert officer_bonds.pair(a,b) in state.extension['households']['social']['edges']
            women.add(b)
            if not r['secondary']:
                wives.add(a)
            matches[state.officers[a].person_id, state.officers[b].person_id] = r['secondary']
        assert expected == matches and len(expected) == len(rows), (path, expected, matches)
        saved = s.export_save(compact=True)
        s.load_save(saved, s.revision)
        assert s.export_save(compact=True) == saved
        for _ in range(3):
            v = s.command('observe_turn', {}, s.revision)
        assert v['game']['turn'] == 4 and v['game']['month'] != state.month
        assert seed.call_count == 1
        live = s.game.state.extension['households']['couples']
        assert [r['parents'] for r in live if r.get('opening')] == [r['parents'] for r in rows]
        return dict(scenario=path.stem, full=full, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                    people=len(ids), wives=len(wives), secondary=len(rows)-len(wives), couples=len(rows),
                    imported=len(women)+len({r['parents'][0] for r in rows}), missing=missing,
                    pairs=[[*pair,sec] for pair,sec in matches.items()], reload=True, turns=3, calls=seed.call_count)


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    rules = subprocess.check_output(['node','tools/kin38/rules.cjs'])
    (OUT/'rules.json').write_bytes(rules)
    paths = sorted(Path('game/data/campaigns').glob('*-*.json'))+[Path('game/data/supplements/279-11.json')]
    assert len(paths) == PLAN['scenarios']
    tasks = [(p,bool(i),r) for p in paths for i,r in enumerate(json.loads(rules))]
    assert len(tasks) == PLAN['thresholds']['paired_openings']
    with ProcessPoolExecutor(4) as workers, (OUT/'audit.jsonl').open('w') as f, (OUT/'counts.csv').open('w') as out:
        w = csv.writer(out, lineterminator='\n')
        w.writerow(['scenario','full','wives','secondary','couples','married_people','off_roster'])
        for row in workers.map(sample,tasks):
            print(json.dumps(row,ensure_ascii=False,separators=(',',':')),file=f,flush=True)
            values = [row[k] for k in ('scenario','full','wives','secondary','couples','imported')]
            w.writerow([*values,len(row['missing'])])
            print(*values,flush=True)


if __name__=='__main__':
    main()
