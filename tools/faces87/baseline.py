"""Measure the named groups on the exact before & after WebPs."""
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from install import OUT, GAME, previous
sys.path.insert(0, 'tools/turn25')
import alignment
import scan

pairs = json.loads((OUT/'pairs.json').read_text())
before = []
try:
    with TemporaryDirectory() as folder:
        vectors = {}
        for key in sorted({k for a,b,_ in pairs for k in (a,b)}):
            filename = f'historical-lady-{key}.webp'
            path = Path(folder)/filename
            path.write_bytes(previous(GAME/'assets/officers'/filename))
            _,_,sha = scan.score(path)
            vectors[key] = alignment.feature(path, dict(sha=sha, pose=scan.known[sha]))
        for a,b,after in pairs:
            before.append(dict(a=a,b=b,before=round(float(vectors[a]@vectors[b]),6),after=after))
finally:
    scan.model.detector.close()
(OUT/'comparison.json').write_text(json.dumps(before,indent=2)+'\n')
