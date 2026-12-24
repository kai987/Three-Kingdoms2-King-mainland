"""Freeze geometry-only inputs. Run with the original 4.26 survey installed."""

from pathlib import Path
import gzip
import json
import numpy as np
import rasterio
from shapely.geometry import LineString, box

folder = Path("art/map-500")
sites = {"jiangling": (1018, 554), "mobei": (800, 10), "ganges": (305, 687)}
rects = [box(x - 4, y - 4, x + 100, y + 68) for x, y in sites.values()]


def overlaps(r):
    line = LineString(r["p"])
    return any(line.intersects(area) for area in rects)


world = json.loads(Path("build/m426/public/world.json").read_text())
hydro = json.loads(Path("build/m425/public/water208.json").read_text())
e = next(e for e in world["epochs"] if e["date"] == 20810)
roads = {
    i: {k: r[k] for k in ("id", "src", "dst", "p", "pier") if k in r}
    for i in e["roads"]
    if overlaps(r := world["roads"][i])
}
pack = dict(
    date=e["date"],
    samples=sites,
    active=e["active"],
    roads=roads,
    ports={k: r for k, r in world["ports"].items() if k in {t["dst"] for t in roads.values()}},
    paths={
        k: r
        for k, r in world["paths"].items()
        if r["kind"] == "river" and not r.get("event") and overlaps(r)
    },
    items=[
        {k: r[k] for k in ("id", "name", "p", "profile")} for r in hydro["items"] if r.get("profile")
    ],
)
raw = json.dumps(pack, ensure_ascii=False, separators=(",", ":")).encode()
(folder / "survey.json.gz").write_bytes(gzip.compress(raw, mtime=0))
for name, (x, y) in sites.items():
    ys = slice(8 * y - 32, 8 * y + 544)
    xs = slice(8 * x - 32, 8 * x + 800)
    grid = []
    for key, fmt in [("height", "<i2"), ("water", "u1")]:
        a = np.memmap("build/m426/" + key + ".raw", fmt, "r", shape=(14400, 14976))
        grid.append(a[ys, xs].tobytes())
    if name == "jiangling":
        with rasterio.open("build/m423/public/national.tif") as t:
            base = t.read(6, window=((ys.start, ys.stop), (xs.start - 2496, xs.stop - 2496)))
            assert set(np.unique(base)) == {0, 1}
            grid.append(base.astype("u1").tobytes())
    (folder / (name + ".gis.gz")).write_bytes(gzip.compress(b"".join(grid), mtime=0))
