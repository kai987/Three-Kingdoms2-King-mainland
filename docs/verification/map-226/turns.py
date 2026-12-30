"""Run at candidate root with a clean checkout of 224c2eca as argv[1]."""
import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
from time import perf_counter_ns

CASES = [('208-10', False), ('190-01', True), ('235-01', True)]
ROOT = Path(__file__).resolve().parents[3]


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode()


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def sample(folder, label, replica):
    sys.path.insert(0, str(Path.cwd() / 'source'))
    sys.path.insert(0, str(ROOT / 'docs/verification/map-225'))
    from check import CampaignSession, RULES, SEED
    for scenario, full in CASES:
        session = CampaignSession([Path('game/data/campaigns') / (scenario+'.json')], record_journal=False)
        session.command('new', dict(**RULES, full_world=full, faction='observer', seed=SEED), 0)
        start = folder / (scenario+'.json')
        if replica == '0' and label == 'base':
            start.write_bytes(encode(session.export_save(compact=True)))
        raw = start.read_bytes()
        session.load_save(json.loads(raw), session.revision)
        for i in range(3):
            clock = perf_counter_ns()
            view = session.command('observe_turn', {}, session.revision)
            rendered = encode(view)
            saved = encode(session.export_save(compact=True))
            ns = perf_counter_ns() - clock
            print(json.dumps(dict(version=label, run=int(replica), scenario=scenario, world=full,
                                  turn=session.game.state.turn, ns=ns, initial=sha(raw),
                                  view=sha(rendered), save=sha(saved), rng=vars(session.game.state.rng))), flush=True)


def compare(file):
    rows = [json.loads(line) for line in file.read_text().splitlines()]
    by_key = {(r['run'],r['scenario'],r['turn'],r['version']):r for r in rows}
    assert len(rows) == len(by_key) == 54
    for k, a in by_key.items():
        if k[-1] == 'base':
            b = by_key[(*k[:-1], 'new')]
            for f in ('initial', 'view', 'save', 'rng', 'world'):
                assert a[f] == b[f], (k, f)
    for scene in [s for s, _ in CASES] + ['all']:
        def means(version):
            return [statistics.mean(r['ns'] for r in rows if r['version']==version and r['run']==i
                                    and scene in ('all', r['scenario']))/1e6 for i in range(3)]
        a, b = [statistics.median(means(k)) for k in ('base','new')]
        print(scene, round(a,2), round(b,2), round(100*(1-b/a),2))
    assert b < a


if __name__ == '__main__':
    if len(sys.argv) == 4:
        sample(Path(sys.argv[1]), *sys.argv[2:])
    elif sys.argv[1] == '--report':
        compare(Path(__file__).with_name('turns.jsonl'))
    else:
        folder = ROOT/'build/governance'
        folder.mkdir(exist_ok=True, parents=True)
        env = dict(os.environ, PYTHONHASHSEED='0', MARCH_CORE_BACKEND='python', PYTHONPATH='')
        old = Path(sys.argv[1]).resolve()
        assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=old).decode().startswith('224c2eca')
        out = folder/'turns.jsonl'
        with out.open('wb') as log:
            for i in range(3):
                runs = [('base', old), ('new', ROOT)]
                for key, cwd in (runs[::-1] if i%2 else runs):
                    subprocess.run([sys.executable, '-B', Path(__file__).resolve(), folder, key, str(i)],
                                   cwd=cwd, env=env, check=True, stdout=log)
        compare(out)
