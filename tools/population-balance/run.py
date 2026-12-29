"""Paired campaign and fixed-geography panel. Run from repository root."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import gzip
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import time
import traceback
from unittest.mock import patch

ROOT = Path('docs/verification/population-balance')
PLAN = json.loads((ROOT/'plan.json').read_text())
EXTENDED = json.loads((ROOT/'extended.json').read_text())
CASES = Path(PLAN['scenarios']).read_text().splitlines()
FIELDS = 'cities gold grain population hungry officers'.split()


def sample(game, billed):
    from remake import civil_staff as staff, households as h
    state = game.state
    x = state.extension
    now = staff.month_index(state)
    pool = x['households']
    owners, roster = {}, set()
    high = (0, '')
    for key, city in state.cities.items():
        if city.owner == 'neutral':
            continue
        ids = city.roster.officer_ids
        assert not roster.intersection(ids) and len(set(ids)) == len(ids)
        roster.update(ids)
        assert len(ids) <= game.catalog.rules.city_officer_capacity
        high = max(high, (len(ids), key))
        r = owners.setdefault(city.owner, [0]*len(FIELDS))
        meal = x['food']['cities'][key]['meal']
        amounts = (1, city.gold, city.grain, x['city_development']['cities'][key]['population'],
                   int(bool(meal.get('missing'))), len(ids))
        assert min(amounts) >= 0
        for i, value in enumerate(amounts):
            r[i] += value
    children = pool['children']
    matches = pool.get('matches', {})
    pending = minors = 0
    for group in (children, matches):
        for key, row in group.items():
            if now - row['birth'] < h.AGE*12:
                assert key not in state.officers
                minors += 1
            elif key not in state.officers and not row.get('retired'):
                pending += 1
    unions = Counter(p['kind'] for p in pool['couples'])
    return dict(date=[state.year,state.month,state.day], realms=owners, peak=high, bill=dict(billed),
                internal=unions['internal'], seek=unions['seek'], history=unions['history'],
                secondary=sum(p.get('secondary', False) for p in pool['couples']),
                births=len(children), minors=minors, waiting=pending,
                serving=len(roster.intersection(children)), spouses=len(roster.intersection(matches)),
                clerks=sum(isinstance(k,str) and k not in children and k not in matches for k in roster))


def track(billed):
    from remake import payroll
    original = payroll.pay_city
    def observed(state, city, previous, shortfalls):
        receipts = original(state, city, previous, shortfalls)
        for key, row in receipts.items():
            billed['persons'] += 1
            billed['unpaid'] += int(row['gold'] > row['gold_paid'] or row['grain'] > row['grain_paid'])
            if key in state.extension['households']['children']:
                billed['offspring'] += 1
            for field in ('gold','grain','gold_paid','grain_paid'):
                billed[field] += row[field]
        return receipts
    return patch.object(payroll, 'pay_city', observed)


def observe(session, doc, billed, checkpoint):
    game = session.game
    game.view = lambda: {}  # skip only the discarded presentation response
    for n in range(1, PLAN['turns'] + 1):
        if game.state.phase == 'finished':
            doc['status'] = 'finished'
            break
        before = game.state.turn
        billed.clear()
        game.command('observe_turn', {}, game.revision)
        if game.state.phase == 'finished' and game.state.turn == before:
            doc['status'] = 'finished'
            break
        assert game.state.turn == before + 1
        doc['rows'].append(sample(game, billed))
        if n % 36 == 0:
            checkpoint()
    else:
        doc['status'] = 'complete'
    del game.view
    saved = session.export_save(compact=True)
    session.load_save(saved, session.revision)
    assert saved == session.export_save(compact=True)
    doc['save'] = sha256(json.dumps(saved,sort_keys=True).encode()).hexdigest()


def run(folder, case, seed, arm, months=PLAN['months']):
    from remake.session import CampaignSession
    dst = Path(folder)/str(seed)/str(arm)
    dst.mkdir(parents=True, exist_ok=True)
    target = dst/(case+'.json.gz')
    start = time.monotonic()
    doc = dict(case=case, seed=seed, arm=arm, status='running', fields=FIELDS, rows=[])

    def checkpoint():
        blob = json.dumps(doc, sort_keys=True, separators=(',',':')).encode()
        tmp = target.with_suffix('.part')
        tmp.write_bytes(gzip.compress(blob,compresslevel=4,mtime=0))
        tmp.replace(target)
        print(case,seed,arm,len(doc['rows'])-1,doc['status'],round(time.monotonic()-start,1), flush=True)

    try:
        path = Path('game/data')/('supplements' if case == '279-11' else 'campaigns')/(case+'.json')
        opts = (json.loads(Path(PLAN['rules']).read_text())
                | json.loads(Path(PLAN['options']).read_text())['options']
                | PLAN['override'] | dict(seed=seed))
        stage = arm if type(arm) is int else 24
        if stage > 21:
            opts['operational_rules'] = stage
        session = CampaignSession([path], record_journal=False)
        session.command('new', opts, 0)
        billed = Counter()
        doc['capacity'] = session.game.catalog.rules.city_officer_capacity
        doc['rows'].append(sample(session.game, billed))
        with track(billed):
            if type(arm) is int:
                observe(session, doc, billed, checkpoint)
            else:
                from panel import project
                project(session.game, doc, billed, sample, months)
    except Exception as error:
        doc.update(status='error', reason=repr(error))
        traceback.print_exc()
    checkpoint()
    return int(doc['status']=='error')


if __name__ == '__main__':
    folder, mode, *args = sys.argv[1:]
    months = EXTENDED['months'] if mode in ('extended','one-extended') else PLAN['months']
    if mode in ('one','one-extended'):
        case, seed, arm = args
        sys.exit(run(folder,case,int(seed),int(arm) if arm.isdigit() else arm,months))
    arms = PLAN[{'observe':'stages','panel':'longArms','extended':'longArms'}[mode]]
    jobs = [(case,seed,arm) for case in CASES for seed in PLAN['seeds'] for arm in arms]

    def launch(job):
        case,seed,arm = job
        path = Path(folder)/str(seed)/str(arm)/(case+'.json.gz')
        if path.exists():
            cached = json.loads(gzip.decompress(path.read_bytes()))
            length = PLAN['turns'] if mode == 'observe' else months
            if cached['status']=='complete' and len(cached['rows']) == length+1:
                return 0
        task = 'one-extended' if mode == 'extended' else 'one'
        return subprocess.call([sys.executable,__file__,folder,task,case,str(seed),str(arm)])

    with ThreadPoolExecutor(max_workers=int(args[0])) as pool:
        sys.exit(int(any(list(pool.map(launch,jobs)))))
