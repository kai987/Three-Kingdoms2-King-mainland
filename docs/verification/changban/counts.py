"""Read trusted local cProfile outputs from two executions of ai-v320/bench.py."""
from pathlib import Path
from pstats import Stats
import json
import sys


def counters(profile):
    stats = Stats(profile).strip_dirs().stats

    def calls(name, file, caller):
        return sum(v[0] for (_, _, func), (_, _, _, _, callers) in stats.items() if name in func
                   for (module, _, source), v in callers.items() if module == file and source == caller)

    return dict(single=calls('_paths', 'battle_grid.py', 'move_quote'),
                batch=calls('_paths', 'tactical_ai.py', '_grid_candidates'),
                pops=calls('heappop', 'battle_grid.py', '_paths'),
                staged_deepcopy=calls('deepcopy', 'diplomacy.py', 'execute'),
                staged_fork=calls('fork_for_turn', 'diplomacy.py', 'execute'))


def outputs(path):
    return [{k: v for k, v in row.items() if k not in ('wall', 'cpu')} for row in
            map(json.loads, Path(path).read_text().splitlines())]


a, b = (counters(p) for p in sys.argv[1:3])
before, after = (outputs(p) for p in sys.argv[3:5])
assert len(before) == 12 and before == after
assert a['batch'] == b['batch'] and a['single'] == b['single'] and a['pops'] > b['pops']
assert a['staged_deepcopy'] == b['staged_fork'] > 0 and b['staged_deepcopy'] == 0
print('A', a)
print('B', b)
print('12/12 observer profiles matched')
