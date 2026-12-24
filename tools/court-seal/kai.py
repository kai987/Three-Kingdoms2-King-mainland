"""Generate scoped seal and control faces from TW-Kai and the approved title lettering."""

from fontTools.ttLib import TTFont
from fontTools.pens.basePen import BasePen
from fontTools.pens.boundsPen import BoundsPen
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
from shapely.affinity import affine_transform, scale
from fontTools.svgLib.path import parse_path
from pathlib import Path
import sys
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from shapely.geometry.polygon import orient

def load_source(path):
    global ft, gs, cmap
    ft = TTFont(path)
    gs = ft.getGlyphSet()
    cmap = ft.getBestCmap()


names = ["曹操", "劉備", "孫權", "關羽", "趙雲", "諸葛亮"]


class Trace(BasePen):
    def __init__(self, glyphset=None):
        super().__init__(gs if glyphset is None else glyphset)
        self.rings = []

    def _moveTo(self, p):
        self.pts = [p]

    def _lineTo(self, p):
        self.pts.append(p)

    def _qCurveToOne(self, a, b):
        u = self.pts[-1]
        for i in range(1, 9):
            t = i / 8
            s = 1 - t
            self.pts.append(tuple(s * s * u[j] + 2 * s * t * a[j] + t * t * b[j] for j in (0, 1)))

    def _curveToOne(self, a, b, c):
        u = self.pts[-1]
        for i in range(1, 17):
            t = i / 16
            s = 1 - t
            self.pts.append(
                tuple(s**3 * u[j] + 3 * s * s * t * a[j] + 3 * s * t * t * b[j] + t**3 * c[j] for j in (0, 1))
            )

    def _closePath(self):
        if len(self.pts) > 2:
            self.rings.append(Polygon(self.pts).buffer(0))

    def shape(self):
        a = Polygon()
        for p in self.rings:
            a = a.symmetric_difference(p)
        return a


def geom(c):
    g = gs[cmap[ord(c)]]
    b = BoundsPen(gs)
    g.draw(b)
    x, y, X, Y = b.bounds
    t = Trace()
    g.draw(t)
    sx = 0.1835 * 1000 / ft["head"].unitsPerEm
    sy = 0.205 * 1000 / ft["head"].unitsPerEm
    return affine_transform(t.shape(), [sx, 0, 0, -sy, 125 - (x + X) * sx / 2, 100 + (y + Y) * sy / 2])




# Letter space 250 by 200. Replace only the outer terminal, leaving the counterforms and the underlying brush ductus of TW-Kai.
def shape(d):
    t = Trace()
    parse_path(d, t)
    return t.shape()


def ink(c, a):
    def redraw(cut, *paths):
        nonlocal a
        a = a.difference(box(*cut)).union(unary_union([shape(d) for d in paths]))

    if c == "曹":
        redraw((146, 23, 185, 52), "M144 36 C160 33 166 38 181 28 Q177 43 161 43 L145 44Z")
        redraw((60, 40, 93, 55), "M97 43 C84 45 78 39 73 45 Q69 50 78 52 Q84 51 97 49Z")
    if c == "操":
        redraw(
            (162, 133, 221, 191),
            "M166 135 Q181 141 191 150 C199 156 202 161 214 160 C209 167 199 174 191 172 Q184 170 178 157 Q174 148 166 135Z",
        )
        redraw((168, 103, 221, 131), "M166 114 C182 111 196 115 210 106 Q207 121 194 122 L166 122Z")
    if c == "劉":
        redraw((117, 148, 155, 166), "M114 157 Q142 152 152 143 Q150 154 138 157 L114 164Z")
    if c == "備":
        redraw((172, 56, 223, 91), "M168 69 C190 65 193 75 213 61 Q210 77 196 77 L169 78Z")
    if c == "孫":
        redraw(
            (179, 131, 224, 182),
            "M181 136 Q199 143 207 152 Q211 157 217 156 Q211 170 202 166 Q197 165 194 157 Q189 146 181 136Z",
        )
    if c == "權":
        redraw(
            (171, 143, 215, 183),
            "M166 158 Q189 155 196 157 Q203 157 211 149 Q210 161 200 165 Q189 168 166 167Z",
        )
    if c == "關":
        redraw(
            (149, 159, 200, 196),
            "M177 156 L187 156 Q188 181 175 188 Q158 179 148 163 C161 168 167 169 173 167 Q177 166 177 156Z",
        )
    if c == "羽":
        redraw(
            (141, 139, 207, 193),
            "M176 138 L190 138 Q190 170 176 178 Q156 165 145 148 Q156 152 169 154 Q176 155 176 138Z",
        )
    if c == "趙":
        redraw(
            (151, 156, 227, 199),
            "M149 162.7 C171 170 193 173 214 166 C204 180 181 186 165 186 Q158 185 149 181.6Z",
        )
    if c == "雲":
        redraw((152, 116, 209, 141), "M150 124 Q173 120 181 123 Q190 125 198 116 Q194 134 179 134 L150 134Z")
        redraw((49, 125, 81, 150), "M83 132 C69 134 61 129 56 136 Q54 146 68 145 L83 140Z")
    if c == "諸":
        a = a.difference(box(163, 52, 168.4, 65))
        redraw((175, 68, 216, 103), "M170 80 C189 76 195 84 212 72 Q209 88 198 89 L170 91Z")
    if c == "葛":
        redraw((159, 17, 201, 45), "M156 24 C172 21 178 28 190 17 Q189 32 177 32 L157 34Z")
    if c == "亮":
        redraw((146, 23, 201, 50), "M142 33 C156 28 170 35 185 24 Q183 40 170 41 L142 42Z")
    return a


def parts(a):
    return list(getattr(a, "geoms", [a]))


def counters(a):
    return sorted((Polygon(h).area for p in parts(a) for h in p.interiors if Polygon(h).area > 14))


def make(c):
    raw = geom(c)
    a = ink(c, raw)
    # Weight in stamp coordinates, with extra care for paired 口, 門 and 言.
    w = {
        "關": 0.67,
        "權": 0.71,
        "諸": 0.67,
        "劉": 0.72,
        "曹": 0.90,
        "葛": 0.78,
        "趙": 0.82,
        "羽": 0.98,
        "亮": 0.89,
        "雲": 0.82,
        "操": 0.81,
    }.get(c, 0.85)
    keep = []
    for j, p in enumerate(parts(a)):
        if p.area < 15:
            continue
        u = p.buffer(w, quad_segs=6)
        for k, q in enumerate(parts(a)):
            if k == j or q.area < 15:
                continue
            gap = p.distance(q)
            if gap < 2 * w + 0.8:
                u = u.difference(q.buffer(w + min(gap * 0.45, 0.76)))
        keep.append(u.buffer(-0.9).buffer(0.9).simplify(0.045))
    b = unary_union(keep)
    b = unary_union([p for p in parts(b) if p.area > 6])
    ratio = b.area / raw.area
    amount = {"曹": 1.08, "葛": 1.06, "關": 1.045, "孫": 1.013, "趙": 1.01}.get(c, 1.03)
    b = scale(b, xfact=amount, yfact=0.978, origin=(125, 100))
    print(
        c,
        "ratio",
        round(ratio, 3),
        "before and after",
        len(parts(raw)),
        len(parts(b)),
        "openings",
        len(counters(raw)),
        len(counters(b)),
        "bounds",
        [round(x) for x in b.bounds],
    )
    assert (
        b.is_valid
        and 1.08 < ratio < 1.28
        and len(counters(b)) == len(counters(raw))
        and len(parts(raw)) == len(parts(b))
    ), c
    assert b.bounds[0] > 20 and b.bounds[2] < 230 and b.bounds[1] > 3 and b.bounds[3] < 197
    return b


def adapt(c, display=False):
    # Keep fine counters open. Broad horizontals lift gently towards the right.
    a = geom(c)
    x, y, X, Y = a.bounds
    amount = 0.70 if display else max(0.58, min(0.95, 1.25 - a.area / 15500))
    for w in (amount, amount / 2, 0.12, 0):
        b = a.buffer(w, quad_segs=3) if w else a
        if len(counters(b)) == len(counters(a)) and len(parts(a)) == len(parts(b)):
            break
    b = scale(b, xfact=1.066 if display else 1.035, yfact=0.97 if display else 0.978, origin=(125, 100))
    if not display:
        from shapely.ops import transform

        def wave(x, y):
            r = max(0, (x - 154) / 63)
            return (x + r * r * 2, y - 3.6 * r * r)

        b = transform(wave, b)
    return b


def glyph(shape):
    p = TTGlyphPen(None)
    for piece in parts(shape.simplify(0.15, preserve_topology=True)):
        if piece.area < 0.15:
            continue
        q = orient(piece, sign=1)
        for ring in q.exterior, *q.interiors:
            points = [(round(500 + 5 * (x - 125)), round(880 - 5 * y)) for x, y in ring.coords[:-1]]
            p.moveTo(points[0])
            for xy in points[1:]:
                p.lineTo(xy)
            p.closePath()
    g = p.glyph()
    assert g.numberOfContours > 0
    return g


def build(face, chars, base=None):
    dest = Path(sys.argv[3])
    approved = set("".join(names))
    fb = FontBuilder(1000, isTTF=True)
    previous = TTFont(base) if base else None
    mapping = previous.getBestCmap().copy() if base else {32: "space"}
    glyphs = (
        {k: previous["glyf"][k] for k in previous.getGlyphOrder()}
        if base
        else {k: TTGlyphPen(None).glyph() for k in (".notdef", "space")}
    )
    metrics = dict(previous["hmtx"].metrics) if base else {}
    if base:
        # In v1.1 two calendar outlines were sampled one character too far left.
        month, upper = (mapping[ord(c)] for c in "月上")
        glyphs[month], metrics[month] = glyphs[upper], metrics[upper]
        glyphs[upper] = glyph(adapt("上", display=True))
        del metrics[upper]
    aliases = dict(zip("𫖮𫘧𫷷𬘭", "顗騄廞綝"))
    for c in sorted(set(chars)):
        if ord(c) in mapping:
            continue
        key = aliases.get(c, c)
        name = f"uni{ord(key):04X}"
        if name not in glyphs:
            glyphs[name] = glyph(make(key) if key in approved and not base else adapt(key, bool(base)))
        mapping[ord(c)] = name
    fb.setupGlyphOrder(list(glyphs))
    fb.setupCharacterMap(mapping)
    fb.setupGlyf(glyphs)
    for k, g in glyphs.items():
        if k not in metrics:
            metrics[k] = (1000, getattr(g, "xMin", 0))
            assert not g.numberOfContours or (
                g.xMin >= 0 and g.xMax <= 1000 and g.yMin >= -120 and g.yMax <= 880
            ), (k, g.xMin, g.xMax, g.yMin, g.yMax)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=880, descent=-120)
    fb.setupOS2(sTypoAscender=880, sTypoDescender=-120, usWinAscent=880, usWinDescent=120, fsType=0)
    family = "Court " + face
    fb.setupNameTable(
        dict(
            familyName=family,
            styleName="Regular",
            fullName=family + " Regular",
            uniqueFontIdentifier=family + " 1.2",
            psName="Court" + face + "-Regular",
            version="Version 1.2",
            copyright="TW-Kai (c)2026 Ministry of Digital Affairs. Modified lettering and metrics.",
            licenseDescription="TW-Kai source under Open Government Data License, version 1.0. https://data.gov.tw/dataset/5961",
            licenseInfoURL="https://data.gov.tw/en/license",
        )
    )
    fb.setupPost()
    fb.font.recalcTimestamp = False
    fb.font["head"].created = fb.font["head"].modified = 3850070400
    fb.save(dest / f"Court-{face}-Regular.ttf")
    fb.font.flavor = "woff"
    fb.save("game/assets/court-" + face.lower() + ".woff")
    print(face, len(mapping), "characters")


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit("Usage: kai.py TW-Kai.ttf chars.txt output-directory Court-Inscription-1.1.ttf")
    load_source(sys.argv[1])
    build("Kai", Path(sys.argv[2]).read_text().strip() + "守備軍")
    build("Inscription", Path(__file__).with_name("labels.txt").read_text().strip(), sys.argv[4])
