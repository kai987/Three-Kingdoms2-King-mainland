"""Build Court Miu from its own centerlines. No input fonts or network access."""
from pathlib import Path
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.svgLib.path import parse_path
from shapely import LineString, union_all
from shapely.geometry.polygon import orient

HERE = Path(__file__).resolve().parent
OUTPUT = HERE.parents[1] / 'game' / 'assets' / 'court-miu.woff'
# Modern equivalents share the seal form. Text stays in the original locale.
ALIASES = dict(zip('传仮汉东记军孙権权刘备吴绍吕张马术禅鲁进黄晋关呉', '傳假漢東記軍孫權權劉備吳紹呂張馬術禪魯進黃晉關吳', strict=True))


def outline(width, drawing):
    pen = RecordingPen()
    parse_path(drawing, pen)
    strokes = []
    for command, args in pen.value:
        if command == 'moveTo':
            points = []
        if command in ('moveTo', 'lineTo'):
            x, y = args[0]
            points.append((50*x, 880-50*y))
        elif command in ('closePath', 'endPath'):
            if command == 'closePath':
                points.append(points[0])
            strokes.append(LineString(points).buffer(width*25, quad_segs=3))
        else:
            raise ValueError(command)
    # Join crossings before rounding inside corners. TrueType outer rings run clockwise.
    shape = union_all(strokes).buffer(10, quad_segs=2).buffer(-10, quad_segs=2).simplify(1.3)
    out = TTGlyphPen(None)
    for part in getattr(shape, 'geoms', [shape]):
        poly = orient(part, sign=-1)
        for ring in [poly.exterior, *poly.interiors]:
            out.moveTo(ring.coords[0])
            for point in ring.coords[1:-1]:
                out.lineTo(point)
            out.closePath()
    return out.glyph()


def build():
    glyphs = {'.notdef': outline(1, 'M3 2H17V18H3Z')}
    cmap = {}
    for line in (HERE/'strokes.txt').read_text(encoding='utf8').splitlines():
        if not line or line.startswith('#'):
            continue
        char, width, path = line.split(maxsplit=2)
        assert ord(char) not in cmap
        name = f'uni{ord(char):04X}'
        glyphs[name] = outline(float(width), path)
        cmap[ord(char)] = name
    for alias, char in ALIASES.items():
        cmap[ord(alias)] = cmap[ord(char)]
    fb = FontBuilder(1000, isTTF=True)
    fb.font['head'].created = fb.font['head'].modified = 3850070400
    fb.font.recalcTimestamp = False
    fb.setupGlyphOrder(list(glyphs))
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics({k: (1000, g.xMin) for k, g in glyphs.items()})
    fb.setupHorizontalHeader(ascent=880, descent=-120)
    fb.setupVerticalMetrics({k: (1000, 880-g.yMax) for k, g in glyphs.items()})
    fb.setupVerticalHeader(ascent=500, descent=-500)
    fb.setupOS2(sTypoAscender=880, sTypoDescender=-120, usWinAscent=880, usWinDescent=120, fsType=0)
    fb.setupNameTable(dict(familyName='Court Miu', styleName='Regular', fullName='Court Miu Regular',
                           uniqueFontIdentifier='CourtMiu-Regular-1.0', psName='CourtMiu-Regular',
                           version='Version 1.0', copyright='Copyright (c) 2026 Kai',
                           licenseDescription=(HERE.parents[1]/'LICENSE').read_text(encoding='utf8')))
    fb.setupPost()
    fb.font.flavor = 'woff'
    fb.save(OUTPUT)
    print(len(glyphs)-1, 'designs,', len(cmap), 'code points')


if __name__ == '__main__':
    build()
