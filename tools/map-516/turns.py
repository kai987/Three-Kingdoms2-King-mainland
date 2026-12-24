"""Re-use the audited v2.26 timing boundary on the two checked out source trees."""
import os
from pathlib import Path
import runpy
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / 'build/m516'
OUTPUT = ROOT / 'docs/verification/map-516/turns.jsonl'
SCRIPT = ROOT / 'docs/verification/map-226/turns.py'

if __name__ == '__main__':
    env = dict(os.environ, PYTHONHASHSEED='0', MARCH_CORE_BACKEND='python', PYTHONPATH='')
    with OUTPUT.open('wb') as log:
        for i in range(3):
            runs = [('base', BUILD / 'base'), ('new', ROOT)]
            for version, cwd in (runs[::-1] if i % 2 else runs):
                subprocess.run([sys.executable, '-B', SCRIPT, BUILD, version, str(i)],
                               cwd=cwd, env=env, check=True, stdout=log)
                print(i, version, flush=True)
    runpy.run_path(str(SCRIPT))['compare'](OUTPUT)
