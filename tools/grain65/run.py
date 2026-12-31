"""Paired raw observer receipts, one resumable file per campaign."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import sys
from time import process_time
import traceback

D = Path('docs/verification/grain65')
PLAN = json.loads((D/'plan.json').read_text())


def run(job):
    from remake import session, industry, food
    arm, case, seed = job
    target = D/arm/f'{case}_{seed}.json.gz'
    if target.exists():
        raise FileExistsError(target)
    session.configure_game_process()
    args = json.loads(Path(PLAN['options']).read_text())[1]
    if arm!='control':
        args['civilian_market'] = 1 if arm=='aid' else 2
    folder = 'supplements' if case == '279-11' else 'campaigns'
    s = session.CampaignSession([Path('game/data')/folder/(case+'.json')], record_journal=False)
    rows = []
    doc = dict(case=case, seed=seed, arm=arm, rows=rows, status='complete')
    try:
        s.command('new', dict(args, faction='observer', seed=seed, difficulty='normal', lifespan='historical'), 0)
        game = s.game
        game.view = lambda: {}
        seen = set()
        for tick in range(PLAN['turns']+1):
            start = process_time()
            if tick:
                before = game.state.turn
                if game.state.phase != 'finished':
                    game.command('observe_turn', {}, game.revision)
                if game.state.turn == before and game.state.phase == 'finished':
                    doc['status'] = 'finished'
                    break
                assert game.state.turn == before+1
            cpu = process_time()-start
            st = game.state
            live = [c for c in st.cities.values() if c.owner != 'neutral']
            pool = industry.pool(st)
            trades = [r for r in pool['archive'] if r['id'] not in seen]
            seen.update(r['id'] for r in trades)
            assert all(c.gold >= 0 and c.grain >= 0 for c in live)
            assert all(n >= 0 for r in pool['towns'].values() for n in r['stock'].values())
            meals = st.extension[food.FIELD]['cities']
            shortage = {c.id:[c.owner,meals[c.id]['meal']['missing'],c.gold,c.grain,
                         st.extension['grain_market'][c.id]['stock'], st.extension['grain_market'][c.id]['monthly_supply'],
                         meals[c.id]['meal']['need'], st.extension['taxation']['cities'][c.id]['flow']['due']]
                         for c in live if meals[c.id]['meal'].get('missing')}
            rows.append(dict(gaps=shortage,cpu=round(cpu, 5), date=[st.year, st.month, st.day],
                gold=sum(c.gold for c in live), grain=sum(c.grain for c in live),
                owners=sorted(c.owner for c in live),
                missing=sum(bool(st.extension[food.FIELD]['cities'][c.id]['meal'].get('missing')) for c in live),
                unpaid=len(st.extension.get('payroll', {}).get('shortfalls', {})) if st.day == 1 else 0,
                trades=trades, market=pool.get('market', {}).get('stats', {}).copy()))
        del game.view
        saved = s.export_save(compact=True)
        s.load_save(saved, s.revision)
        assert saved == s.export_save(compact=True)
        doc['save'] = sha256(json.dumps(saved, sort_keys=True).encode()).hexdigest()
    except Exception:
        doc.update(status='failed', error=traceback.format_exc())
        print(doc['error'], flush=True)
    target.write_bytes(gzip.compress(json.dumps(doc, separators=(',', ':')).encode(), mtime=0))
    print(case, seed, doc['status'], len(rows)-1, round(sum(r['cpu'] for r in rows), 2), flush=True)


if __name__ == '__main__':
    arm = sys.argv[1]
    (D/arm).mkdir(exist_ok=True)
    cases = Path(PLAN['cases']).read_text().splitlines()
    priority = ['210-11','209-06','201-05','184-02','225-07','227-02','217-07','221-07']
    cases.sort(key=lambda k:priority.index(k) if k in priority else len(priority))
    if len(sys.argv)>3:
        cases = sys.argv[3:]
    if arm=='aid':
        PLAN['seeds'] = [2026]
    with ProcessPoolExecutor(max_workers=int(sys.argv[2])) as pool:
        list(pool.map(run, [(arm, k, n) for k in cases for n in PLAN['seeds']]))
