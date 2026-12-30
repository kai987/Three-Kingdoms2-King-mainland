"""Build the UI supplement, Japanese brush face and traditional Kai reading face."""
from pathlib import Path
import sys
from fontTools import subset
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
import kai
from calibrate import FACES, SOURCE, calibrate

ASSETS = Path("game/assets")
ALIASES = dict(zip("𫖮𫘧𫷷𬘭", "顗騄廞綝"))


def write(font, filename):
    font.recalcTimestamp = False
    font["head"].created = font["head"].modified = 3850070400
    font.flavor = "woff2"
    font.save(ASSETS / filename)
    print(filename, len(font.getBestCmap()), "characters")


def supplement(chars, source):
    kai.load_source(source)
    original = TTFont(SOURCE / FACES[0]).getBestCmap()
    # Preserve coverage even when a label temporarily disappears from the corpus.
    chars = chars | set(TTFont(SOURCE / FACES[1]).getBestCmap())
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
    fb.font["head"].created = fb.font["head"].modified = 3850070400
    fb.font.flavor = "woff2"
    return fb.font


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
    calibrate(TTFont(SOURCE / FACES[0]), ASSETS / FACES[0])
    calibrate(supplement(chars, sys.argv[2]), ASSETS / FACES[1])
    reading_subset(chars, sys.argv[3], "Court Brush JP", "court-brush-jp.woff2")
    reading_subset(chars, sys.argv[2], "Court Reading", "court-reading.woff2", traditional=True)
