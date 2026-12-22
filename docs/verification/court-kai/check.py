"""Verify that native and web artwork use identical, nonempty outlines."""
from hashlib import sha256
from pathlib import Path
from subprocess import check_output
import sys
from fontTools.ttLib import TTFont

delivery = Path(sys.argv[1])
names = set(check_output(['node', 'tools/court-seal/coverage.cjs'], text=True))
for face, required in [('Kai', names), ('Inscription', set('搜尋輸入關鍵字進入定位城池出征編兵行軍路線中級'))]:
    browser = TTFont(f'game/assets/court-{face.lower()}.woff')
    design = TTFont(delivery / f'Court-{face}-Regular.ttf')
    mapping = browser.getBestCmap()
    assert mapping == design.getBestCmap()
    assert not required - set(map(chr, mapping))
    for cp, glyph in mapping.items():
        if cp == 32:
            continue
        assert browser['glyf'][glyph].numberOfContours
        assert browser['glyf'][glyph].compile(browser['glyf']) == design['glyf'][glyph].compile(design['glyf'])
        assert browser['hmtx'][glyph] == design['hmtx'][glyph]
    print(face, len(required), 'required code points,', len(mapping) - 1, 'matching non-space entries')

    if face == 'Inscription':
        shapes = [browser['glyf'][mapping[ord(c)]] for c in '十月上']
        # Both glyphs have open brushwork. Pin the visibly verified contours, not the number of paths.
        assert [sha256(g.compile(browser['glyf'])).hexdigest() for g in shapes] == [
            'a12919445b76372c52a576d2eca90428e12bf1d7f34d154c23b6b0b5d0dc9b47',
            '84c5492c27a470f933ddb7358e7ff6171a3e4f17b20bb1a2c6e06eb4b2dbf296',
            'a18cc355bc5208236e154fa78758500fa583cddcbf536e6bf2503601c39d6b9d',
        ]
        print("十月上 matched reviewed outlines")
