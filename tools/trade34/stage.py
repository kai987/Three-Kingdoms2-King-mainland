"""Use only SHA-verified and completed grain33 active runs as matched controls."""
from pathlib import Path
import gzip
import json
import shutil
import sys
import runpy
from hashlib import sha256

config = runpy.run_path('tools/trade34/run.py')
plan = config['PLAN']
source, out = map(Path,sys.argv[1:])
manifest = {name.split('/archive/')[1]:h for h,name in
            (line.split('  ',1) for line in Path('docs/verification/grain33/archive.sha256').read_text().splitlines())}
for seed in plan['seeds']:
    for case in config['CASES']:
        name = Path(str(seed))/str(plan['stage'])/(case+'.json.gz')
        rel = next(prefix + str(name) for prefix in ('raw/retry/rotation/','raw/rotation/') if prefix + str(name) in manifest)
        path, target = source/rel,out/'base'/name
        assert sha256(path.read_bytes()).hexdigest() == manifest[rel]
        record = json.load(gzip.open(path))
        assert record['status']=='complete' and len(record['rows'])==plan['turns']+1
        target.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(path,target)
