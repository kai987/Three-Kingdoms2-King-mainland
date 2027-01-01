"""Alternate independent processes. Time only the command and its nested AI."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns as ns

ROOT = Path.cwd()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def case(arm, index):
    sys.path.insert(0, 'tools/engine80')
    from inputs import session
    from remake import campaign, march_core
    root = ROOT / 'build/engine81/base' if arm == 'control' else ROOT
    assert Path(campaign.__file__).resolve().is_relative_to(root / 'source')
    s = session(index)
    assert march_core.enabled()
    def instrument(cls, key, metric):
        run = getattr(cls, key)

        def measured(*args, **kwargs):
            start = ns()
            try:
                return run(*args, **kwargs)
            finally:
                row[metric] += ns() - start
        setattr(cls, key, measured)

    instrument(campaign.Campaign, '_ai', 'ai_ns')
    instrument(campaign.Campaign, 'view', 'view_ns')
    instrument(type(s), '_campaign_view', 'view_ns')
    for i in range(7):
        row = dict(arm=arm, turn=s.game.state.turn, warmup=i==0, ai_ns=0, view_ns=0)
        start = ns()
        view = s.command('observe_turn', {}, s.revision)
        row['ns'] = ns() - start
        assert row['turn'] + 1 == s.game.state.turn
        row.update(view=digest(view), save=digest(s.export_save(compact=True)))
        print(json.dumps(row), flush=True)


def pairs(output, count):
    with Path(output).open('x') as record:
        for trial in range(count):
            for index in (0, 1):
                order = ['control', 'candidate']
                if (trial+index)%2:
                    order.reverse()
                reference = []
                for arm in order:
                    env = os.environ.copy()
                    if arm == 'control':
                        env['PYTHONPATH'] = str(ROOT / 'build/engine81/base/source') + os.pathsep + env['PYTHONPATH']
                    with subprocess.Popen([sys.executable, __file__, arm, str(index)], env=env,
                                          stdout=subprocess.PIPE, text=True) as process:
                        times = []
                        for i, line in enumerate(process.stdout):
                            row = json.loads(line)
                            print(json.dumps(dict(row, case=index, trial=trial)), file=record, flush=True)
                            hashes = row['turn'], row['view'], row['save']
                            if arm == order[0]:
                                reference.append(hashes)
                            else:
                                assert reference[i] == hashes
                            if i:
                                times.append(row['ns'])
                        assert process.wait()==0 and len(times)==6
                        print(trial, index, arm, round(sum(times)/6e6,1), flush=True)


if __name__ == '__main__':
    (case if sys.argv[1] in ('control', 'candidate') else pairs)(sys.argv[1], int(sys.argv[2]))
