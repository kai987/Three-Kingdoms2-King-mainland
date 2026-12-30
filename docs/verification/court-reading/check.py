"""Verify running text retains the TW-Kai glyphs, metrics and name variants."""
from pathlib import Path
from subprocess import check_output
import sys

from fontTools.ttLib import TTFont

sys.path.insert(0, 'tools/court-seal')
from menu import ALIASES

source = TTFont(sys.argv[1])
face = TTFont('game/assets/court-reading.woff2')
corpus = check_output(['node', 'tools/court-seal/menu-chars.cjs']).decode()
needed = {ord(c) for c in corpus if ord(c) >= 0x3000}
before, after = source.getBestCmap(), face.getBestCmap()
assert not needed - after.keys()
assert not any(cp < 0x3000 for cp in after)
assert face['name'].getDebugName(6) == 'CourtReading-Regular'
assert 'TW-Kai' in face['name'].getDebugName(13)
assert source['head'].unitsPerEm == face['head'].unitsPerEm
for cp in sorted(needed):
    char = chr(cp)
    src = before[cp if cp in before else ord(ALIASES[char])]
    dst = after[cp]
    a, b = source['glyf'][src], face['glyf'][dst]
    assert src != '.notdef' and dst != '.notdef', char
    assert a.getCoordinates(source['glyf'])[:2] == b.getCoordinates(face['glyf'])[:2], char
    assert source['hmtx'][src] == face['hmtx'][dst], char
    assert char.isspace() or b.numberOfContours != 0, char
print(len(needed), 'matched outlines and metrics,', len(needed-before.keys()), 'name aliases, no missing characters')
