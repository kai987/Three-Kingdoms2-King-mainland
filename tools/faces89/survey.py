"""Rank framing extremes for contact-sheet inspection, with active assets separated."""
import csv
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from install import OUT, GAME, previous

sys.path.insert(0, 'tools/turn25')
import alignment
import scan
sys.path.insert(0, 'game')
import serve

changes = json.loads((OUT/'changes.json').read_text())
published = set().union(serve.regional_art_static_assets(), serve.court_ruler_static_assets(),
                        serve.frontier_portrait_static_assets())
base = json.loads(Path('docs/verification/faces87/gallery.json').read_text())['inventory']
assert len(base)==3234
rows = []
try:
    for name in base:
        path = Path(name)
        # Remeasure the frozen input even in an already updated checkout.
        rel = str(path.relative_to(GAME))
        if rel in changes:
            with TemporaryDirectory() as folder:
                old = Path(folder)/path.name
                old.write_bytes(previous(path))
                _, _, sha = scan.score(old)
                assert sha == changes[rel]['before']
        else:
            _, _, sha = scan.score(path)
        views = scan.known[sha]
        chin, ratio = '', ''
        if any(views):
            marks = alignment.aligned(views)
            chin = round(float(marks[10]), 5)
            ratio = round(float((1-marks[10])/(marks[10]-marks[6])), 5)
        rows.append((int(name[4:] in published), chin, ratio, name, sha))
finally:
    scan.model.detector.close()
rows.sort(key=lambda r:(-r[0], r[2] if r[2]!='' else -1, r[3]))
report = Path('build/faces89/survey.csv')
report.parent.mkdir(parents=True,exist_ok=True)
with report.open('w') as f:
    out = csv.writer(f, lineterminator='\n')
    out.writerow(['published','chin','space','file','sha256'])
    out.writerows(rows)
print(sum(r[0] for r in rows),'published',len(rows),'total')
print('no landmarks',sum(r[1]=='' for r in rows))
