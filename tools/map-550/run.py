"""Run the frozen observer in a separate interpreter for each code version."""
import sys
from pathlib import Path

sys.path.insert(0, 'tools/map-547')
import observe

observe.out = Path('build/m550')


def run(label, path, full, seed):
    mode = 'world' if full else 'regional'
    name = f'{path.stem}-{mode}-{seed}'
    try:
        observe.run(label, path, full, seed, 6)
    except Exception:
        import traceback
        stopped = observe.out / f'{label}-{name}.stop'
        stopped.write_text(traceback.format_exc())
        if label != 'pilot' or name != '211-07-tongguan-world-2026':
            raise
        print('STOP', name, file=sys.stderr, flush=True)


label, *extra = sys.argv[1:]
assert label in ('pilot', 'before', 'after')
paths = {p.stem: p for p in observe.cases}
if extra:
    for key in extra:
        stem, mode = key.rsplit('-', 1)
        assert mode in ('regional', 'world')
        for seed in (2027, 2028):
            run(label, paths[stem], mode == 'world', seed)
else:
    for path in observe.cases:
        for full in (False, True):
            run(label, path, full, 2026)
