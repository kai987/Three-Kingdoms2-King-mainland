"""Use the isolated archive plus rotation.patch. The unchanged game is the control."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import subprocess
import sys

sys.path.insert(0,'tools/reserves')
import observe
from remake import fiscal

root = Path('build/abundance')
assert Path(fiscal.__file__).resolve().is_relative_to((root/'base').resolve())
plan = json.loads(Path('docs/verification/abundance/plan.json').read_text())
observe.OUT = root/'raw'
if sys.argv[1]=='one':
    sys.exit(observe.one('final',sys.argv[2]))
assert sys.argv[1] in ('pilot','rest')
names = plan['pilot']
if sys.argv[1]=='rest':
    assert json.loads((root/'screen.json').read_text())['expand']
    names = [f'{seed}/{key}' for key in observe.KEYS for seed in observe.OLD['seeds']
             if f'{seed}/{key}' not in names]
assert len(names)==len(set(names))==(8 if sys.argv[1]=='pilot' else 82)
with ThreadPoolExecutor(8) as pool:
    sys.exit(int(any(list(pool.map(lambda n:subprocess.call([sys.executable,__file__,'one',n]),names)))))
