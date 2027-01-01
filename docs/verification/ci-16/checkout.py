"""Count logical bytes of resupply checkout on one fixed tree. Use Git with check-rules."""
from pathlib import Path
import os, subprocess, tempfile, json
root = Path(__file__).resolve().parent
base='e85f0c48bfe41cba012987cf220665e9bd1dc4bf'
def git(*args, data=None):
    return subprocess.check_output([os.environ.get('GIT','git'), *args],input=data)
def selection(src,tree):
    job=src.split('  resupply-ui:\n',1)[1].split('  gate:\n',1)[0]
    rules=job.split('sparse-checkout: |',1)[1].split('      - uses:',1)[0].split()
    with tempfile.NamedTemporaryFile() as f:
        f.write(('\n'.join(rules)+'\n').encode()); f.flush()
        output=git('sparse-checkout','check-rules','-z','--no-cone','--rules-file',f.name,
                   data=b'\0'.join(tree)+b'\0')
    return set(output.split(b'\0'))-{b''}
path='.github/workflows/web-checks.yml'
tree={}
for entry in git('ls-tree','-rlz',base).split(b'\0'):
    if entry:
        meta,name=entry.split(b'\t',1)
        if meta.split()[1]==b'blob':
            tree[name]=int(meta.split()[-1])
a=selection(git('show',base+':'+path).decode(),tree)
b=selection(Path(path).read_text(),tree)
diff=a-b
assert b<a and all(p.startswith(b'game/assets/map-426/') or
                   (p.startswith(b'game/assets/map-detail/') and p.endswith(b'.webp')) for p in diff)
def requests(layout):
    return set((root/f'resupply-{layout}.txt').read_text().splitlines())
assert requests('full')==requests('thin') and requests('full')
assert not any(p.startswith(('/assets/map-426/','/assets/map-detail/')) for p in requests('full'))
print(json.dumps({label:dict(files=len(items),bytes=sum(tree[f] for f in items))
                  for label,items in [('before',a),('after',b),('removed',diff)]},indent=2))
