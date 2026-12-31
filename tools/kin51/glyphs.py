"""Read shipped font files directly. No system or network font fallback."""
import json
from pathlib import Path
from fontTools.ttLib import TTFont

data = json.loads(Path('build/kin51/characters.json').read_text())
fonts = {}
for name in ('court-inscription.woff', 'court-inscription-text.woff2', 'court-brush-jp.woff2'):
    with TTFont(Path('game/assets',name)) as face:
        fonts[name] = {chr(code) for code,glyph in face.getBestCmap().items()
                       if glyph != '.notdef' and ('glyf' not in face or face['glyf'][glyph].numberOfContours)}
shared = fonts['court-inscription.woff'] | fonts['court-inscription-text.woff2']
print('Authored characters',len(data['alphabet']),'inherited surname spellings',len(data['surnames']))
for locale in ('zh-Hant','ja'):
    missing = set(data[locale]) - shared
    if locale == 'ja':
        missing -= {c for c in fonts['court-brush-jp.woff2'] if 0x3000 <= ord(c) <= 0x9fff}
    print(locale,len(data[locale]),'missing',len(missing),''.join(sorted(missing)) or '-')
    assert not missing
