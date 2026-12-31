"""Build only in the staging folder. Keep the approved inscription plates unchanged."""
import hashlib
import json
from pathlib import Path
import sys

from fontTools.ttLib import TTFont
sys.path.insert(0, 'tools/court-seal')
import menu
from calibrate import calibrate

root = Path('build/kin50')
out = root / 'fonts'
out.mkdir(exist_ok=True)
menu.ASSETS = out
kai, brush = [Path(p) for p in sys.argv[1:]]
for path, line in zip((kai,brush),Path('docs/verification/court-reading/inputs.sha256').read_text().splitlines()):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == line.split()[0]
required = set(map(ord,json.loads((root/'chars.json').read_text())['source']))
for name in ('court-inscription-text','court-reading','court-brush-jp'):
    required.update(TTFont(root/'original'/(name+'.woff2')).getBestCmap())
menu.reading_subset(required, brush, 'Court Brush JP', 'court-brush-jp.woff2')
menu.reading_subset(required, kai, 'Court Reading', 'court-reading.woff2', traditional=True)
font = menu.supplement(required, kai)
calibrate(font, out/'court-inscription-text.woff2')
