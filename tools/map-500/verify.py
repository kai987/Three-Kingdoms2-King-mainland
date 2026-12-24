"""Check the published samples separately from the terrain compiler."""

from pathlib import Path
import json, gzip
import numpy as np
from shapely.geometry import LineString, box, shape
from shapely import line_interpolate_point, get_coordinates
from scipy.ndimage import distance_transform_edt

root = Path("build/m500/site")
raw = json.loads(gzip.decompress(Path("art/map-500/survey.json.gz").read_bytes()))


def load(name):
    return json.loads((root / name).read_text())


profiles = load("rivers.json")
faces = load("banks500.geojson")["features"]
assert len(faces) == len(profiles) == len(raw["items"]) == 32
for item, face in zip(raw["items"], faces):
    line = LineString(np.array(item["p"]) * [26, -30] + [-1872, 1500])
    a = profiles[item["id"]]
    coords = np.array(a["p"])
    assert line.hausdorff_distance(LineString(coords)) < 1e-7
    assert shape(face["geometry"]).is_valid
    assert face["properties"]["id"] == item["id"]
    arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(coords, axis=0), axis=1))]
    assert np.allclose(
        a["width"], np.interp(arc / line.length, [0, 0.5, 1], [1,1.3,1.6] if item["id"]=="luan" else item["profile"]) * 1.5, atol=1e-7
    )
print("32 river polygons, all original axes retained, 1.5x arc profiles verified.")
for name, origin in raw["samples"].items():
    d = load(name + ".json")
    bounds = box(*origin, origin[0] + 96, origin[1] + 64)

    def pixel(p):
        return (np.asarray(p) - origin) * 16

    mask = np.unpackbits(np.fromfile(root / (name + ".mask"), "u1"), bitorder="little").reshape(
        1024, 1536
    )

    def points(p):
        line = LineString(p)
        q = get_coordinates(
            line_interpolate_point(line, np.linspace(0, line.length, int(10 * line.length) + 3))
        )
        x, y = np.floor(q).astype(int).T
        ok = (x >= 0) & (x < 1536) & (y >= 0) & (y < 1024)
        return y[ok], x[ok]

    def wet(p):
        return mask[tuple(np.floor(p).astype(int)[::-1])]

    def ids(key):
        return {r["id"] for r in d[key]}

    assert ids("cities") == {
        k
        for k, v in raw["active"].items()
        if np.all(pixel(v["xy"]) >= 0) and np.all(pixel(v["xy"]) < [1536, 1024])
    }
    for node in d["cities"]:
        assert node["xy"] == raw["active"][node["id"]]["xy"]
        assert np.allclose(pixel(node["xy"]), node["p"]) and not wet(node["p"])
    for node in d["ports"]:
        ref = raw["ports"][node["id"]]
        assert ref["position"] == node["xy"] and ref["bank"] == node["bank"]
        assert wet(node["p"]) and not wet(pixel(node["bank"]))
    assert ids("lanes") == {k for k, r in raw["paths"].items() if LineString(r["p"]).intersects(bounds)}
    for l in d["lanes"]:
        assert np.allclose(l["p"], pixel(raw["paths"][l["id"]]["p"]))
        assert np.all(mask[points(l["p"])])
    assert {r["i"] for r in d["roads"]} == {
        int(i) for i, r in raw["roads"].items() if LineString(r["p"]).intersects(bounds)
    }
    assert ids("ports") == {r["dst"] for r in d["roads"] if r["pier"]}
    dist = [distance_transform_edt(mask), distance_transform_edt(1 - mask)]
    longest = 0
    for r in d["roads"]:
        ref = raw["roads"][str(r["i"])]
        assert [r["src"], r["dst"]] == [ref["src"], ref["dst"]]
        assert r["ends"] == [ref["p"][0], ref["p"][-1]]
        for key, lines in [("p", r["parts"]), ("pier", r.get("pier"))]:
            if not lines:
                assert key == "pier" and key not in ref
                continue
            source = LineString(pixel(ref[key]))
            visible = box(0, 0, 1536, 1024)
            route = LineString([p for _, line in lines for p in line])
            assert route.intersection(visible).hausdorff_distance(source.intersection(visible)) < 1.5
            for (w, p), (w2, q) in zip(lines, lines[1:]):
                assert p[-1] == q[0] or not visible.intersects(LineString([p[-1], q[0]]))
            for flag, p in lines:
                error = dist[flag][points(p)].max(initial=0)
                longest = max(error, longest)
                assert error <= 1.5, (name, r["id"], error)
    print(
        name,
        "cities/ports/roads/lanes",
        *[len(d[k]) for k in ["cities", "ports", "roads", "lanes"]],
        "max crossing raster discrepancy px",
        round(longest, 3)
    )
