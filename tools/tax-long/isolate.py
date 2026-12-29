"""Follow up the two short-prefix service outliers, keeping the original pairs."""
import gzip
import json
from pathlib import Path
import sys

import run

key = sys.argv[1]
assert key in ('196-06','234-02')
prefix = json.loads(gzip.decompress((run.OUT/'4'/(key+'.json.gz')).read_bytes()))
run.OUT = run.OUT/'followup'
assert not run.run(4,Path('game/data/campaigns')/(key+'.json'))
result = json.loads(gzip.decompress((run.OUT/'4'/(key+'.json.gz')).read_bytes()))
assert result['rows'][:len(prefix['rows'])]==prefix['rows']
