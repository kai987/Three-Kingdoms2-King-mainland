"""Compare the serialized faces point-by-point and measure every mapped character."""

import csv
from io import BytesIO
from subprocess import check_output
from pathlib import Path
import sys

from fontTools.ttLib import TTFont
import numpy as np

sys.path.insert(0, "tools/court-seal")
from calibrate import FACES, SOURCE, group, measure, outline, topology

HERE = Path(__file__).parent
dest = Path(sys.argv[1])
dest.mkdir(exist_ok=True, parents=True)
required = {ord(c) for c in (HERE / "chars.txt").read_text()}
data = {}
names = set()
revision = "a5a98186740203c5c362d33ea47ea95f222f9488"
original = set()
header = ["code", "face", "glyph", "kind", "advance", "contours", "points", "components", "holes"]
for stage in ("original", "calibrated"):
    header.extend(stage + "_" + k for k in ("weight", "size", "x", "y"))


def winding(glyph):
    # The point polygon of degenerate source contours must stay degenerate.
    start = 0
    for end in glyph.endPtsOfContours:
        points = glyph.coordinates[start : end + 1]
        area = sum(x * w - y * z for (x, y), (z, w) in zip(points, points[1:] + points[:1]))
        yield (area > 0) - (area < 0)
        start = end + 1


def check_face(filename, writer):
    before, after = [TTFont(folder / filename) for folder in (SOURCE, Path("game/assets"))]
    baseline = TTFont(BytesIO(check_output(["git", "show", f"{revision}:game/assets/{filename}"])))
    cmap = before.getBestCmap()
    for cp, glyph in baseline.getBestCmap().items():
        original.add(chr(cp))
        assert cmap[cp] == glyph
        assert baseline["hmtx"][glyph] == before["hmtx"][glyph]
        assert baseline["glyf"][glyph].compile(baseline["glyf"]) == before["glyf"][glyph].compile(
            before["glyf"]
        ), chr(cp)
    assert cmap == after.getBestCmap()
    assert set(cmap.values()) == set(after.getGlyphOrder()) - {".notdef"}
    for table, fields in [
        ("head", ["unitsPerEm"]),
        ("hhea", ["ascent", "descent", "lineGap"]),
        (
            "OS/2",
            [
                "sTypoAscender",
                "sTypoDescender",
                "usWinAscent",
                "usWinDescent",
                "fsType",
                "usWeightClass",
            ],
        ),
    ]:
        for key in fields:
            assert getattr(before[table], key) == getattr(after[table], key)
    for entry in before["name"].names:
        if entry.nameID not in (3, 5):
            assert (
                after["name"]
                .getName(entry.nameID, entry.platformID, entry.platEncID, entry.langID)
                .toUnicode()
                == entry.toUnicode()
            )
    for cp, name in sorted(cmap.items()):
        char = chr(cp)
        assert char not in data and name != ".notdef", char
        advance = before["hmtx"][name][0]
        assert advance == after["hmtx"][name][0], char
        a, b = [font["glyf"][name] for font in (before, after)]
        assert a.numberOfContours == b.numberOfContours, char
        row = [f"U+{cp:04X}", filename, name, group(char), advance, a.numberOfContours]
        if char.isspace():
            assert not b.numberOfContours
            writer.writerow(row + [0, 0, 0] + ["-"] * 8)
            data[char] = (filename, None)
            continue
        assert a.numberOfContours > 0 and a.endPtsOfContours == b.endPtsOfContours, char
        assert [p & 1 for p in a.flags] == [p & 1 for p in b.flags], char
        assert list(winding(a)) == list(winding(b)), char
        assert b.xMin == after["hmtx"][name][1], char
        assert min(0, a.xMin) <= b.xMin and b.xMax <= max(advance, a.xMax), char
        assert min(-120, a.yMin) <= b.yMin and b.yMax <= max(880, a.yMax), char
        old, new = [outline(t["glyf"][name], t["glyf"]) for t in (before, after)]
        holes = topology(old)
        assert holes and holes == topology(new), char
        metrics = np.array([measure(old), measure(new)])
        names.add((filename, name))
        data[char] = (filename, metrics)
        writer.writerow(
            row + [len(b.coordinates), len(holes), sum(holes)] + [f"{n:.7f}" for n in metrics.flat]
        )


with (dest / "metrics.tsv").open("w", newline="") as output:
    writer = csv.writer(output, delimiter="\t", lineterminator="\n")
    writer.writerow(header)
    for face in FACES:
        check_face(face, writer)
assert set(map(ord, data)) == required | set(map(ord, original))
assert len(original) == len(required) == 3862 and len(names) == 3858
print("Added coverage:", "".join(sorted(data.keys() - original)))
print(len(data), "mapped codes,", len(names), "unique visible glyphs, all checks passed")
print("Han  min / p05 / median / p95 / max   (original -> calibrated)")
for face in ("combined", "paired", *FACES):
    rows = np.array(
        [
            m
            for c, (f, m) in data.items()
            if group(c) == "han"
            and (face in ("combined", f) or (face == "paired" and c in original))
        ]
    )
    print(face, len(rows))
    for label, values, threshold in [
        ("weight", rows[:, :, 0], 0.20),
        ("size", rows[:, :, 1], 0.30),
        ("center", np.hypot(rows[:, :, 2] - 500, rows[:, :, 3] - 380), 0.35),
    ]:
        stats = np.percentile(values, [0, 5, 50, 95, 100], axis=0)
        x, y = stats[3] if label == "center" else stats[3] - stats[1]
        print(
            label,
            *[" ".join(f"{n:.2f}" for n in col) for col in stats.T],
            sep=" | ",
            end=f" | {x:.2f} -> {y:.2f} ({(1-y/x):.1%} reduction)\n",
        )
        if face in ("combined", "paired"):
            assert y <= (1 - threshold) * x
for word in ("開始遊戲", "周瑜督戰", "曹操劉備孫權", "0123456789"):
    weights = np.array([data[c][1][:, 0] for c in word])
    ratios = weights.max(axis=0) / weights.min(axis=0)
    print(word, "weight ratio", *ratios.round(3), "range", *np.ptp(weights, axis=0).round(2))
    assert ratios[1] <= 1.25
    if word.isdecimal():
        assert np.ptp(weights[:, 1]) < np.ptp(weights[:, 0])
