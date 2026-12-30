"""Optically balance the two Court Inscription faces as one brush hand."""

import argparse
from pathlib import Path
from collections import Counter
import unicodedata

import cv2
import numpy as np
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from shapely.geometry import Polygon

from kai import Trace

SOURCE = Path(__file__).with_name("source")
FACES = ("court-inscription.woff", "court-inscription-text.woff2")
EM = 1000
MID = 380  # hhea range -120..880


def group(char):
    if char.isspace():
        return "space"
    if unicodedata.name(char, "").startswith("CJK "):
        return "han"
    if char.isdecimal():
        return "digit"
    if char.isascii() and char.isalpha():
        return "upper" if char.isupper() else "lower"
    if 0x3040 <= ord(char) < 0x3100 and char.isalpha():
        return "small-kana" if "SMALL" in unicodedata.name(char, "") else "kana"
    return "punctuation"


def outline(glyph, table):
    trace = Trace(table)
    glyph.draw(trace, table)
    return trace.shape()


def measure(shape):
    left, bottom, right, top = shape.bounds
    w, h = right - left, top - bottom
    return (
        2 * shape.area / shape.length,
        0.7 * max(w, h) + 0.3 * min(w, h),
        0.35 * (left + right) + 0.3 * shape.centroid.x,
        0.35 * (bottom + top) + 0.3 * shape.centroid.y,
    )


def clamp(v, low, high):
    return max(low, min(high, v))


def adjustment(kind, shape, advance):
    weight, size, x, y = measure(shape)
    left, bottom, right, top = shape.bounds
    width, height = right - left, top - bottom
    # Path length approximates brush travel. Dense writing needs more room
    # between adjacent strokes; a sparse character should keep more ink.
    travel = shape.length / 2
    scale = 1
    dx = dy = 0
    if kind == "han":
        target = clamp(52.5 - 0.00185 * (travel - 3900), 47, 58)
        extent = clamp(855 + 0.009 * (travel - 3900), 813, 875)
        scale = min(clamp((extent / size) ** 0.79, 0.92, 1.19), 941 / max(width, height))
        dx = clamp(0.82 * (advance / 2 - x), -23, 23)
        dy = clamp(0.82 * (MID - y), -24, 24)
    elif kind in ("kana", "small-kana"):
        target = clamp(61 - 0.003 * (travel - 1800), 55, 66)
        # Small kana must retain their relative size and baseline.
        if kind == "kana":
            scale = clamp((735 / size) ** 0.52, 0.94, 1.075)
            dx = clamp(0.68 * (advance / 2 - x), -22, 22)
            dy = clamp(0.68 * (MID - y), -22, 22)
    elif kind == "digit":
        target = 60
        scale = 665 / height
        dx = clamp(0.6 * (advance / 2 - x), -9, 9)
        dy = MID - (bottom + top) / 2
    elif kind in ("upper", "lower"):
        # Preserve the cap line, x-height, descenders and half-em advances.
        target = 46 if kind == "upper" else 43
        dx = clamp(0.5 * (advance - left - right), -5, 5)
    else:
        # Punctuation has intentional vertical alignment and optical weight.
        # Do not turn dots, quotes or the filled menu triangle into strokes.
        target = weight if weight >= 60 else clamp(weight, 36, 56)
    return scale, dx, dy, clamp((target / scale - weight) * 0.52, -9.5, 9.5)


def outward(shape, points):
    """A smoothed outward normal, cancelling opposing edges in narrow gaps.

    Raster samples define a displacement field only. The output consists of
    the original vector points including all off-curve controls and terminals.
    """
    pitch, sigma = 4, 3
    offset = np.array([64, 184])
    mask = np.zeros((284, 284), np.uint8)
    rings = [
        np.rint((np.asarray(r.coords) + offset) / pitch * 256).astype(np.int32)
        for p in getattr(shape, "geoms", [shape])
        for r in (p.exterior, *p.interiors)
    ]
    cv2.fillPoly(mask, rings, 255, shift=8)
    blur = cv2.GaussianBlur(mask.astype(np.float32) / 255, (25, 25), sigma)
    # The peak derivative of an isolated Gaussian-blurred edge is 1/(sigma*sqrt(2pi)).
    sample = ((points + offset) / pitch).astype(np.float32).reshape(-1, 1, 2)
    return np.column_stack(
        [
            cv2.remap(
                cv2.Sobel(blur, cv2.CV_32F, a, b, scale=-sigma * np.sqrt(2 * np.pi) / 8),
                sample,
                None,
                cv2.INTER_LINEAR,
            ).ravel()
            for a, b in ((1, 0), (0, 1))
        ]
    )


def topology(shape):
    # Ignore sub-pixel slivers in the sampled outline, not contour records.
    pieces = [p for p in getattr(shape, "geoms", [shape]) if p.area >= 36]
    return sorted(sum(Polygon(r).area >= 36 for r in p.interiors) for p in pieces)


def calibrate_glyph(glyph, table, kind, advance):
    shape = outline(glyph, table)
    scale, dx, dy, offset = adjustment(kind, shape, advance)
    points = np.asarray(list(glyph.coordinates), dtype=float)
    delta = outward(shape, points) * offset if abs(offset) >= 0.4 else 0
    origin = np.array([advance / 2, MID])
    original = topology(shape)
    # Preserve any original overhang. Never introduce new clipping.
    lo = np.minimum(points.min(axis=0), [3, -117])
    hi = np.maximum(points.max(axis=0), [advance - 3, 877])
    for fraction in (1, 0.65, 0.35, 0):
        moved = (points - origin + fraction * delta) * scale + origin
        shift = np.clip([dx, dy], lo - moved.min(axis=0), hi - moved.max(axis=0))
        candidate = np.rint(moved + shift).astype(int)
        if np.any(candidate < lo) or np.any(candidate > hi):
            continue
        glyph.coordinates = GlyphCoordinates(candidate.tolist())
        if topology(outline(glyph, table)) == original:
            return fraction
    # Quantization of an extremely small gap can change its topology even
    # without weight correction. Integer translation alone is always safe.
    shift = np.clip([dx, dy], lo - points.min(axis=0), hi - points.max(axis=0))
    glyph.coordinates = GlyphCoordinates(np.rint(points + shift).astype(int).tolist())
    return -1


def calibrate(font, dest):
    if dest.resolve().parent == SOURCE.resolve():
        raise ValueError("The uncalibrated sources must not be overwritten")
    assert font["head"].unitsPerEm == EM
    glyf = font["glyf"]
    processed = {}
    for cp, name in sorted(font.getBestCmap().items()):
        if name in processed:
            continue
        glyph = glyf[name]
        if chr(cp).isspace():
            assert not glyph.numberOfContours
            continue
        assert glyph.numberOfContours > 0
        advance = font["hmtx"][name][0]
        processed[name] = calibrate_glyph(glyph, glyf, group(chr(cp)), advance)
        glyph.recalcBounds(glyf)
        font["hmtx"][name] = (advance, glyph.xMin)
    font.recalcTimestamp = False
    font["head"].fontRevision = 1.4
    family = font["name"].getDebugName(1)
    for record in font["name"].names:
        if record.nameID in (3, 5):
            value = family + " 1.4" if record.nameID == 3 else "Version 1.4"
            record.string = value.encode(record.getEncoding())
    font.save(dest)
    print(dest.name, len(processed), Counter(processed.values()), flush=True)
    for name, amount in processed.items():
        if amount != 1:
            print(name, "translation only" if amount < 0 else f"offset x {amount}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    args = parser.parse_args()
    args.dest.mkdir(parents=True, exist_ok=True)
    for file in FACES:
        calibrate(TTFont(SOURCE / file), args.dest / file)
