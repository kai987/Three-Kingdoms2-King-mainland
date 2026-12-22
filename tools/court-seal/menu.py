"""Build the missing UI 3.7 outlines and a localized Japanese brush subset."""
from pathlib import Path
import sys
from fontTools import subset
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
import kai

ASSETS = Path("game/assets")
ALIASES = dict(zip("𫖮𫘧𫷷𬘭", "顗騄廞綝"))


def write(font, filename):
    font.recalcTimestamp = False
    font["head"].created = font["head"].modified = 3850070400
    font.flavor = "woff2"
    font.save(ASSETS / filename)
    print(filename, len(font.getBestCmap()), "characters")


def extend(chars, source):
    kai.load_source(source)
    original = TTFont(ASSETS / "court-inscription.woff").getBestCmap()
    mapping = {}
    outlines = {".notdef": TTGlyphPen(None).glyph()}
    metrics = {".notdef": (1000, 0)}
    scale = 1000 / kai.ft["head"].unitsPerEm
    for cp in sorted(chars - original.keys()):
        char = ALIASES.get(chr(cp), chr(cp))
        name = f"uni{ord(char):04X}"
        mapping[cp] = name
        if name in outlines:
            continue
        if 0x3400 <= ord(char) <= 0x9fff:
            outline = kai.glyph(kai.adapt(char, display=True))
            advance = 1000
        else:
            # Keep punctuation on the baseline, preserve Latin half widths.
            src = kai.gs[kai.cmap[ord(char)]]
            pen = TTGlyphPen(None)
            src.draw(TransformPen(pen, (scale, 0, 0, scale, 0, 80)))
            outline = pen.glyph()
            advance = round(src.width * scale)
        outlines[name] = outline
        outline.recalcBounds(outlines)
        metrics[name] = (advance, getattr(outline, "xMin", 0))
    fb = FontBuilder(1000, isTTF=True)
    fb.setupGlyphOrder(list(outlines))
    fb.setupCharacterMap(mapping)
    fb.setupGlyf(outlines)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=880, descent=-120)
    fb.setupOS2(sTypoAscender=880, sTypoDescender=-120, usWinAscent=880, usWinDescent=120, fsType=0)
    fb.setupNameTable(dict(
        familyName="Court Inscription Text", styleName="Regular",
        fullName="Court Inscription Text Regular", psName="CourtInscriptionText-Regular",
        uniqueFontIdentifier="Court Inscription Text 1.0", version="Version 1.0",
        copyright="TW-Kai (c)2026 Ministry of Digital Affairs. Modified lettering and metrics.",
        licenseDescription="Open Government Data License 1.0. https://data.gov.tw/dataset/5961",
        licenseInfoURL="https://data.gov.tw/en/license"))
    fb.setupPost()
    write(fb.font, "court-inscription-text.woff2")


def reading_subset(chars, source, family, filename):
    font = TTFont(source)
    opts = subset.Options()
    opts.name_IDs = ["*"]
    opts.layout_features = []
    selection = subset.Subsetter(options=opts)
    # Keep the same numbers, Western punctuation and Latin initials as the Chinese interface.
    selection.populate(unicodes={cp for cp in chars if cp >= 0x3000})
    selection.subset(font)
    names = font["name"]
    for record in names.names:
        if record.nameID in (1, 3, 4, 6, 16):
            record.string = (family.replace(" ", "") + "-Regular" if record.nameID == 6 else family).encode(record.getEncoding())
    names.setName(Path("game/assets/unifont-OFL-1.1.txt").read_text(), 13, 3, 1, 1033)
    write(font, filename)


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit("Usage: menu.py chars.txt TW-Kai.ttf YujiSyuku-Regular.ttf LXGWWenKaiTC-Medium.ttf")
    chars = set(map(ord, Path(sys.argv[1]).read_text().strip())) | {32}
    extend(chars, sys.argv[2])
    reading_subset(chars, sys.argv[3], "Court Brush JP", "court-brush-jp.woff2")
    reading_subset(chars, sys.argv[4], "Court Reading", "court-reading.woff2")
