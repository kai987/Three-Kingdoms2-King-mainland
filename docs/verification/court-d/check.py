"""Offline verification of campaign text and the approved D reference glyphs."""
from hashlib import sha256
from pathlib import Path
from subprocess import check_output

from fontTools.ttLib import TTFont

assets = Path('game/assets')
base = TTFont(assets / 'court-inscription.woff')
extra = TTFont(assets / 'court-inscription-text.woff2')
a, b = base.getBestCmap(), extra.getBestCmap()
assert not a.keys() & b.keys()
chars = check_output(['node', 'tools/court-seal/menu-chars.cjs'])
missing = set(chars.decode()) - set(map(chr, a.keys() | b.keys()))
assert not missing, sorted(missing)
for cp, name in b.items():
    if not chr(cp).isspace():
        assert extra['glyf'][name].numberOfContours != 0, chr(cp)
for char, digest in {'根':'ee0e446aeaae17f89df6c9e522488d5e499973b60ac8fc73ec16252e03904572', '士':'3228faedf6712e7334699201ce93524cd2035fcd1f07294eab56a481f4924322'}.items():
    glyph = extra['glyf'][b[ord(char)]]
    assert sha256(glyph.compile(extra['glyf'])).hexdigest() == digest
print('Corpus SHA-256', sha256(chars).hexdigest())
print(len(chars.decode()), 'required code points,', len(a), 'original,', len(b), 'added, 0 missing')
