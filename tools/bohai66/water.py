"""Recheck the previous paired GIS and seasonal windows against the live chart."""
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0,'tools/river64')
import verify

verify.OUT = Path('build/bohai66/paired')
verify.OUT.mkdir(parents=True,exist_ok=True)
data = json.loads(subprocess.check_output(['node','tools/bohai66/chart.cjs']))
verify.ports(data)
verify.measure(data)
print('Both outlets: GIS, four seasons, core, world and 16 px detail')
