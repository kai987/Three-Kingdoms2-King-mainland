"""Paired CPU, state and view comparison. Run from the repository root."""
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import resource
from statistics import mean, median
import subprocess
import sys
from time import process_time_ns

D = Path('docs/verification/perf60')
P = json.loads((D / 'plan.json').read_text())


def open_case(case):
    from remake import session as runtime
    if hasattr(runtime, 'configure_game_process'):
        runtime.configure_game_process()
    from remake.session import CampaignSession
    from remake.campaign import digest
    scenario, seed, start = P['cases'][case]
    options = json.loads(Path(P['options']).read_text())[1]
    session = CampaignSession([Path('game/data/campaigns') / (scenario+'.json')], record_journal=False)
    session.command('new', dict(options, faction='observer', difficulty='normal',
                                lifespan='historical', seed=seed), 0)
    if start:
        saved = session.game.export_save()
        saved.pop('checksum')
        with gzip.open(D / f'turn{start}.json.gz') as f:
            saved['state'] = json.load(f)
        saved['checksum'] = digest(saved)
        session.game.load_save(saved, session.revision)
    return session


def measure(case):
    session = open_case(case)
    rows = []
    for t in range(P['warmup'] + P['turns']):
        before = process_time_ns()
        view = session.command('observe_turn', {}, session.revision)
        middle = process_time_ns()
        body = json.dumps(view, separators=(',', ':')).encode()
        save = json.dumps(session.export_save(compact=True), sort_keys=True, separators=(',', ':')).encode()
        after = process_time_ns()
        if t >= P['warmup']:
            rows.append(dict(command=middle-before, total=after-before, save=sha256(save).hexdigest(),
                             view=sha256(body).hexdigest(), turn=session.game.state.turn,
                             peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
    return rows


def compare(records):
    costs = []
    for case, (name, seed, _) in enumerate(P['cases']):
        runs = [r for r in records if r['case'] == case]
        signatures = {tuple((t['turn'], t['save'], t['view']) for t in r['rows']) for r in runs}
        assert len(signatures) == 1, (name, 'different results')
        assert all(len(r['rows']) == P['turns'] for r in runs)
        assert sorted((r['rep'], r['arm']) for r in runs) == [
            (i, arm) for i in range(P['repeat']) for arm in ('base', 'new')]
        for metric in ('command', 'total'):
            pair = [median(mean(t[metric] for t in r['rows']) for r in runs if r['arm'] == arm)/1e6
                    for arm in ('base', 'new')]
            print(name, metric, *map(lambda n: round(n, 2), pair), round((1-pair[1]/pair[0])*100, 2), '%')
            if metric == 'total':
                assert pair[1] <= pair[0]*1.05
        costs.append(pair)
        if 'peak' in runs[0]['rows'][0]:
            peaks = [median(r['rows'][-1]['peak'] for r in runs if r['arm'] == arm)
                     for arm in ('base', 'new')]
            print(name, 'RSS', peaks)
            assert peaks[1] <= peaks[0]*1.1
    a, b = map(median, zip(*costs))
    print('overall', a, b, (1-b/a)*100)
    assert b < a


def run(baseline, out):
    results = dict(python=platform.python_version(), platform=platform.platform(), records=[])
    for rep in range(P['repeat']):
        for case in range(len(P['cases'])):
            for arm in (['base', 'new'] if (rep+case)%2 == 0 else ['new', 'base']):
                path = baseline if arm == 'base' else 'source'
                env = dict(os.environ, PYTHONPATH=os.pathsep.join([path, os.environ.get('PYTHONPATH','')]),
                           PYTHONHASHSEED='0', MARCH_CORE_BACKEND='rust')
                rows = json.loads(subprocess.check_output([sys.executable, __file__, 'one', str(case)], env=env))
                results['records'].append(dict(case=case, rep=rep, arm=arm, rows=rows))
                out.write_text(json.dumps(results, indent=1)+'\n')
                print(case, rep, arm, round(mean(t['total'] for t in rows)/1e6, 2), flush=True)
    compare(results['records'])


if __name__ == '__main__':
    if sys.argv[1] == 'one':
        print(json.dumps(measure(int(sys.argv[2]))))
    elif sys.argv[1] == 'save':
        save = open_case(int(sys.argv[2])).export_save(compact=True)
        Path(sys.argv[3]).write_text(json.dumps(save, separators=(',', ':')))
    elif sys.argv[1] == 'verify':
        compare(json.loads(Path(sys.argv[2]).read_text())['records'])
    else:
        run(sys.argv[1], Path(sys.argv[2]))
