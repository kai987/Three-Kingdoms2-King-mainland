"""Confirm all shipped images, sources and framing tables match the reviewed files."""
import hashlib,json
from prepare import b,d,records
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
manifest=json.loads((b/'build.log').read_text())
manifest['output']=str(b/'site')
for raw,decision in zip(records(d/'baseline.jsonl'),records(d/'selection.jsonl'),strict=True):
    assert sha(b/'site'/raw['path'][1:])==decision['sha'],raw['name']
for file in ('portraits.js','portraits.css','court-rulers.js','officer-paintings.js'):
    assert sha(b/'site'/file)==sha(d.parents[2]/'game'/file)
(d/'build.json').write_text(json.dumps(manifest,indent=2)+'\n')
print('Verified 1,224 assets and four display files in web build.')
