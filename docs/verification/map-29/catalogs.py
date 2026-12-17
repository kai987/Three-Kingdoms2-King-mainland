"""Verify each prior edition against actual git bytes and a negative control."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

repo = Path(__file__).resolve().parents[3]
sys.path.insert(0,str(repo/'source'))
from remake.campaign import Catalog

previous = 'a48e3492e88d1fe8fbafc9f78f44ee69b4ddff0b'
result = {}
for path in sorted((repo/'game/data/campaigns').glob('*.json')):
    if path.name=='index.json':
        continue
    raw = subprocess.check_output(['git','show',previous+':'+str(path.relative_to(repo))],cwd=repo)
    old = hashlib.sha256(raw).hexdigest()
    current = Catalog(path)
    hashes = current.previous_catalog_hashes
    assert old in hashes and current.sha256 not in hashes, path
    assert current.previous_catalog_hashes is hashes
    legacy = json.loads(raw)
    altered = dict(legacy, start_year=legacy['start_year']-1)
    negative = (json.dumps(altered,ensure_ascii=False,separators=(',',':'))+'\n').encode()
    assert hashlib.sha256(negative).hexdigest() not in hashes
    for field in ('travel_routes','regional_roads'):
        rows = [r for r in current.data[field] if r.get('id') not in
                {'fengyi:hedong:pujin:land','nanjun:xiangyang:dangyang:land'}]
        assert legacy[field]==rows
    result[path.name] = dict(old=old,current=current.sha256)
assert len(result)==29
print(json.dumps(result,indent=1))
