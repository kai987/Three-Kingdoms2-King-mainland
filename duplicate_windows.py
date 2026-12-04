"""Measure literal eight-line repeated windows in one commit; no file is edited."""
from collections import Counter, defaultdict
from pathlib import Path
import json, subprocess, sys
base = sys.argv[1]
exts = set('.py .js .mjs .cjs .ts .tsx .rs .css .html .sh .sql'.split())
files = {}
for entry in subprocess.check_output(['git','ls-tree','-rz',base]).split(b'\0'):
    if not entry:
        continue
    kind, path = entry.split(b'\t',1)
    path = path.decode()
    if Path(path).suffix in exts:
        files[path] = kind.split()[2]
p = subprocess.Popen(['git','cat-file','--batch'], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
seen, counts = {}, Counter()
pairs = Counter()
for path, oid in sorted(files.items()):
    p.stdin.write(oid+b'\n')
    p.stdin.flush()
    size = int(p.stdout.readline().split()[-1])
    body = p.stdout.read(size)
    assert p.stdout.read(1) == b'\n'
    lines = body.splitlines()
    counts['physical'] += len(lines)
    covered = set()
    for i in range(len(lines)-7):
        window = tuple(lines[i:i+8])
        if window in seen:
            first = seen[window]
            covered.update(range(i,i+8))
            pairs[(first,path)] += 1
        else:
            seen[window] = path
    counts['covered_later_occurrences'] += len(covered)
p.stdin.close()
assert p.wait() == 0
print(json.dumps(dict(commit=base, counts=counts, top_pairs=[[*k,v] for k,v in pairs.most_common(25)]),indent=2))
