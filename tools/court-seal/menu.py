"""Build the UI supplement, Japanese brush face and traditional Kai reading face."""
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


def balance_titles(source):
    """Replace the heavier plate cuts with the companion face's regular hand."""
    kai.load_source(source)
    path = ASSETS / "court-inscription.woff"
    font = TTFont(path, recalcTimestamp=False)
    cmap = font.getBestCmap()
    for char in "開始戰役口中下旬":
        name = cmap[ord(char)]
        shape = kai.adapt(char, display=True)
        # Preserve the opening plate's larger ink box beside 遊戲.
        if char in "開始":
            shape = kai.scale(shape, xfact=1.11, yfact=1.13, origin=(125, 100))
        outline = kai.glyph(shape)
        outline.recalcBounds(font["glyf"])
        font["glyf"][name] = outline
        advance, _ = font["hmtx"][name]
        font["hmtx"][name] = (advance, outline.xMin)
    font["head"].fontRevision = 1.3
    font["name"].setName("Version 1.3", 5, 3, 1, 1033)
    font.save(path)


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


def reading_subset(chars, source, family, filename, *, traditional=False):
    font = TTFont(source)
    opts = subset.Options()
    opts.name_IDs = ["*"]
    opts.layout_features = []
    selection = subset.Subsetter(options=opts)
    # Keep the same numbers, Western punctuation and Latin initials as the Chinese interface.
    required = {cp for cp in chars if cp >= 0x3000}
    aliases = {}
    if traditional:
        # Retain TW-Kai's running-text proportions, including full-width punctuation.
        cmap = font.getBestCmap()
        aliases = {ord(c): ord(t) for c, t in ALIASES.items()
                   if ord(c) in required and ord(c) not in cmap}
    selection.populate(unicodes=required | set(aliases.values()))
    selection.subset(font)
    if traditional:
        cmap = font.getBestCmap().copy()
        cmap.update({cp: cmap[target] for cp, target in aliases.items()})
        missing = required - cmap.keys()
        if missing:
            raise ValueError("Missing Kai characters: " + "".join(map(chr, sorted(missing))))
        FontBuilder(font=font).setupCharacterMap(cmap)
    names = font["name"]
    for record in names.names:
        if record.nameID in (1, 3, 4, 6, 16):
            record.string = (family.replace(" ", "") + "-Regular" if record.nameID == 6 else family).encode(record.getEncoding())
    if traditional:
        names.setName("TW-Kai subset. Open Government Data License, version 1.0", 13, 3, 1, 1033)
        names.setName("https://data.gov.tw/en/license", 14, 3, 1, 1033)
    else:
        names.setName(Path("game/assets/unifont-OFL-1.1.txt").read_text(), 13, 3, 1, 1033)
    write(font, filename)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit("Usage: menu.py chars.txt TW-Kai.ttf YujiSyuku-Regular.ttf")
    chars = set(map(ord, Path(sys.argv[1]).read_text().strip())) | {32}
    balance_titles(sys.argv[2])
    extend(chars, sys.argv[2])
    reading_subset(chars, sys.argv[3], "Court Brush JP", "court-brush-jp.woff2")
    reading_subset(chars, sys.argv[2], "Court Reading", "court-reading.woff2", traditional=True)
