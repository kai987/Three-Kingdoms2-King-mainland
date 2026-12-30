"""Intermediate-stage prefixes from the exact same scenario and rules manifest."""
import json
from pathlib import Path
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import run

spec=json.loads(Path('docs/verification/tax-long/steps.json').read_text())
run.PLAN['turns']=spec['turns']
if len(sys.argv)==3:
    sys.exit(run.run(int(sys.argv[1]),Path(sys.argv[2])))
paths=sorted(Path('game/data/campaigns').glob('[0-9]*.json'))+[Path('game/data/supplements/279-11.json')]
assert len(paths)==run.PLAN['scenarios']
with ThreadPoolExecutor(int(sys.argv[1])) as pool:
    tasks=[(stage,path) for path in paths for stage in spec['stages']]
    codes=list(pool.map(lambda x:subprocess.call([sys.executable,__file__,str(x[0]),str(x[1])]),tasks))
sys.exit(int(any(codes)))
