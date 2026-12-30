"""Run at repository root with fonttools[woff] and brotli. Keep complete cmaps."""
from pathlib import Path
from hashlib import sha256
from urllib.request import urlretrieve

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

cache = Path('build/m557')
cache.mkdir(exist_ok=True, parents=True)
for family, upstream, weight in [('shipporimincho', 'ShipporiMincho-SemiBold.ttf', 600),
                                ('notoserifjp', 'NotoSerifJP%5Bwght%5D.ttf', 500)]:
    for name in [upstream, 'OFL.txt']:
        path = cache / f'{family}-{name}'
        if not path.exists():
            urlretrieve(f'https://raw.githubusercontent.com/google/fonts/main/ofl/{family}/{name}', path)
        print(path, sha256(path.read_bytes()).hexdigest(), flush=True)
    license_text = '\n'.join(line.rstrip() for line in path.read_text().splitlines())+'\n'
    (Path('game/assets') / path.name).write_text(license_text)
    font = TTFont(cache / f'{family}-{upstream}', recalcTimestamp=False)
    original = font.getBestCmap()
    if 'fvar' in font:
        instantiateVariableFont(font, {'wght': weight}, inplace=True)
    font.flavor = 'woff2'
    output = Path(f'game/assets/{family}-{weight}.woff2')
    font.save(output)
    checked = TTFont(output)
    assert checked.getBestCmap() == original and checked['OS/2'].usWeightClass == weight
    print(output, len(original), sha256(output.read_bytes()).hexdigest(), flush=True)
