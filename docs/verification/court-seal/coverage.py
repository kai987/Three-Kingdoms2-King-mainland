"""Check the seal name gate against the shipped cmap and export an installable proof."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[3]
source = ROOT / "game/assets/court-miu.woff"
out = ROOT / "build/ui33"
out.mkdir(parents=True, exist_ok=True)
app = (ROOT / "game/app.js").read_text(encoding="utf8")
gate = app.split("const engraved=/^[", 1)[1].split("]+$/u.test(label)", 1)[0]
license_text = (ROOT / "LICENSE").read_text(encoding="utf8")
with TTFont(source, recalcTimestamp=False) as font:
    cmap = font.getBestCmap()
    assert gate == "".join(map(chr, sorted(cmap)))
    assert set("史傳假想主君漢印丞相東漢曹操漢記軍令劉備孫權司馬炎") <= set(gate)
    assert font["name"].getDebugName(13) == license_text
    assert font["OS/2"].fsType == 0
    assert len(set(cmap.values())) == len(font.getGlyphOrder()) - 1
    for name in set(cmap.values()):
        g = font["glyf"][name]
        assert 0 <= g.xMin < g.xMax <= 1000, name
        assert -120 <= g.yMin < g.yMax <= 880, name
        assert font["vmtx"][name][0] == font["hmtx"][name][0] == 1000
    print(len(set(cmap.values())), "designs,", len(cmap), "code points, complete gate and metrics")
    font.flavor = None
    desktop = out / "Court-Miu-Regular.ttf"
    font.save(desktop)
with TTFont(desktop) as check:
    assert check.getBestCmap() == cmap
    assert check["name"].getDebugName(13) == license_text
with ZipFile(out / "Court-Miu.zip", "w", compression=ZIP_DEFLATED) as package:
    for path in (source, desktop, ROOT / "LICENSE", ROOT / "tools/court-seal/strokes.txt"):
        package.write(path, path.name)
for path in (source, desktop):
    data = path.read_bytes()
    print(sha256(data).hexdigest(), len(data), path.name)
