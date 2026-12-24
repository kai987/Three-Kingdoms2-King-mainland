"""Build the 208 sample geometry. All distances in the fields are native output pixels."""

import csv, gzip, json, math
from pathlib import Path
import cv2
import numpy as np
import shapely as sh
from shapely.affinity import affine_transform
from scipy import ndimage as nd
from shapely.geometry import LineString, box

cv2.setNumThreads(1)
work = Path("build/m500")
work.mkdir(exist_ok=True, parents=True)
site = work / "site"
site.mkdir(exist_ok=True)
source = Path("art/map-500")
data = json.loads(gzip.decompress((source / "survey.json.gz").read_bytes()))
assert data["date"] == 20810
epoch = data
samples = data["samples"]
W, H, S = 1536, 1024, 16
profiles = {}
audit = {}


def write(file, obj):
    file.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n")


def footprint(points, w):
    edges = np.diff(points, axis=0)
    normals = edges[:, ::-1] * [-1, 1] / np.linalg.norm(edges, axis=1)[:, None]
    a, b = points[:-1], points[1:]
    l = normals * w[:-1, None] / 2
    r = normals * w[1:, None] / 2
    quads = sh.polygons(np.stack([a - l, b - r, b + r, a + l], axis=1))
    caps = sh.buffer(sh.points(points), w / 2, quad_segs=16)
    polygon = sh.union_all(np.r_[quads, caps])
    assert polygon.is_valid and polygon.covers(LineString(points))
    geo = affine_transform(sh.set_precision(polygon, 1e-7), [1 / 26, 0, 0, -1 / 30, 72, 50])
    return geo


def catalogue():
    faces = []
    sections = []
    for item in data["items"]:
        if not item.get("profile"):
            continue
        p = np.asarray(item["p"]) * [26, -30] + [-1872, 1500]
        d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        # The old size-3 template made the Luan as broad as the Gan. Locally
        # recalibrate its visual class without changing the global 1.5 scale.
        base = np.array([1.0,1.3,1.6] if item["id"]=="luan" else item["profile"])
        assert np.all(np.diff(base) > 0)
        # Split even a long source segment at the taper's midpoint.
        u = np.unique(np.r_[d, d[-1] * 0.5])
        points = np.column_stack([np.interp(u, d, v) for v in p.T])
        w = np.interp(u / d[-1], [0, 0.5, 1], base * 1.5)
        profiles[item["id"]] = dict(p=points.tolist(), width=w.tolist(), name=item["name"])
        # Build full 1.5x bank polygons as well as the three local rasters.
        geo = footprint(points,w)
        assert geo.covers(LineString(item["p"]))
        if item["id"]=="luan":
            write(site/"luan-base.json",dict(profile=base.tolist(),geometry=sh.geometry.mapping(footprint(points,w/1.5))))
        faces.append(
            dict(
                type="Feature",
                geometry=sh.geometry.mapping(geo),
                properties=dict(id=item["id"], name=item["name"], ratio=1.5),
            )
        )
        for i in range(61):
            target = np.interp(i / 60, [0, 0.5, 1], base)
            actual = np.interp(u[-1] * i / 60, u, w)
            assert abs(actual - 1.5 * target) < 0.001
            sections.append([item["id"], i, round(target, 7), round(actual, 7)])
    assert len(profiles) == 32
    with (work / "widths.tsv").open("w") as f:
        csv.writer(f, delimiter="\t", lineterminator="\n").writerows(
            [["id", "step/60", "base", "design"]] + sections
        )
    write(site / "rivers.json", profiles)
    write(site / "banks500.geojson", dict(type="FeatureCollection", features=faces))


def densify(p, step):
    q = np.asarray(p)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    u = np.unique(np.r_[d, np.linspace(0, d[-1], math.ceil(d[-1] / step) + 1)])
    return np.column_stack([np.interp(u, d, v) for v in q.T])


def cut(name, x, y):
    pad = 64
    bounds = box(x, y, x + 96, y + 64)
    region = bounds.buffer(pad / S, join_style=2)
    origin = np.array([x, y])
    shape = (H + 2 * pad, W + 2 * pad)
    raw = gzip.decompress((source / (name + ".gis.gz")).read_bytes())
    cells = (H // 2 + pad) * (W // 2 + pad)

    def grid(offset, fmt):
        return np.frombuffer(raw, fmt, cells, offset * cells).reshape(H // 2 + pad, W // 2 + pad)

    def pixels(p):
        return np.floor((np.asarray(p) - origin) * S + pad).astype("i4")

    def local(p):
        return ((np.asarray(p) - origin) * S).round(6).tolist()

    def line(mask, p, thickness):
        cv2.polylines(mask, [pixels(p)], False, 1, thickness)

    def samples(p):
        a, b = pixels(densify(p, 0.02 / S)).T
        ok = (a >= pad) & (a < W + pad) & (b >= pad) & (b < H + pad)
        return b[ok], a[ok]

    def enlarge(a):
        return np.repeat(np.repeat(a, 2, axis=0), 2, axis=1)

    def crop(a):
        return a[pad:-pad, pad:-pad].copy()

    old = enlarge(grid(2, "u1"))
    # The two outlying sheets were never subject to the 4.25 expansion.
    base = enlarge(grid(3, "u1")) if name == "jiangling" else old.copy()
    surface = np.zeros(shape, "u1")
    centre = np.zeros_like(surface)
    matched = []
    # Linear radius sweep along the whole source arc. At most 1/4 px between discs.
    for k, r in profiles.items():
        if not LineString(r["p"]).intersects(region.buffer(5)):
            continue
        matched.append(k)
        line(centre, r["p"], 1)
        xy = (np.array(r["p"]) - origin) * S + pad
        for a, b, wa, wb in zip(xy, xy[1:], r["width"], r["width"][1:]):
            if np.any(np.minimum(a, b) > np.array(shape[::-1]) + 70) or np.any(np.maximum(a, b) < -70):
                continue
            n = max(1, math.ceil(np.linalg.norm(b - a) * 4))
            for j in range(n + 1):
                v = a + (b - a) * (j / n) - 0.5
                radius = (wa + (wb - wa) * j / n) * S / 2
                cv2.circle(
                    surface, tuple(np.rint(v * 16).astype("i4")), round(radius * 16), 1, -1, shift=4
                )
    wet = base | surface
    anchors = np.zeros(shape, "u1")
    lanes = []
    for key, r in data["paths"].items():
        if r["kind"] != "river" or r.get("event") or not LineString(r["p"]).intersects(region):
            continue
        line(anchors, r["p"], 9)
        if LineString(r["p"]).intersects(bounds):
            lanes.append(dict(id=key, p=r["p"]))
    seats = []
    protect = np.zeros(shape, "u1")
    for k, v in epoch["active"].items():
        a, b = local(v["xy"])
        if 0 <= a < W and 0 <= b < H:
            seats.append(
                dict(id=k, name="江陵" if k == "nanjun" else v["label"], seat=v["seat"], xy=v["xy"])
            )
            # Reserve ground around the actual wall footprint, tapering
            # the headland into existing land along its approach roads.
            width = 102 if k in ("nanjun", "pataliputra") else 82
            seats[-1]["width"] = width
            cv2.ellipse(
                protect,
                tuple(pixels(v["xy"])),
                (round(0.71 * width), round(0.46 * width)),
                6,
                0,
                360,
                1,
                -1,
            )
    ports = []
    roads = []
    for i in epoch["roads"]:
        r = data["roads"][i]
        if not LineString(r["p"]).intersects(bounds):
            continue
        assert r["p"][0] == epoch["active"][r["src"]]["xy"]
        if "pier" in r:
            port = data["ports"][r["dst"]]
            assert r["pier"] == [port["bank"], port["position"]] and r["p"][-1] == port["bank"]
            ports.append(dict(id=r["dst"], name=port["label"], bank=port["bank"], xy=port["position"]))
            cv2.circle(protect, tuple(pixels(port["bank"])), 4, 1, -1)
        else:
            assert r["p"][-1] == epoch["active"][r["dst"]]["xy"]
        roads.append(
            dict(i=int(i), id=r["id"], src=r["src"], dst=r["dst"], p=r["p"], pier=r.get("pier"))
        )

    # Round out grid stair steps. Preserve wet navigation and city anchors.
    def blur(a, sigma):
        return cv2.GaussianBlur(a.astype("f"), (0, 0), sigma)

    valid = (blur(wet, 3.4) > 0.455).astype("u1")
    # Retain a continuous approach along roads leading to a river headland.
    for road in roads:
        for node in seats:
            if node["id"] not in (road["src"], road["dst"]):
                continue
            approach = road["p"][:: 1 if node["id"] == road["src"] else -1]
            near = densify(approach, 0.1)[:46]
            line(protect, near, 24)
    safe = (protect > 0) & (nd.maximum_filter(centre | anchors, 13) == 0)
    valid[safe] = 0
    valid[anchors + centre > 0] = 1

    # Analytic signed bank coordinate for the renderer. Vary only the shore fringe.
    def dist(a):
        return cv2.distanceTransform(a, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)

    sdf = blur(dist(valid) - dist(1 - valid), 2.2)
    rng = np.random.default_rng(500)
    for period, strength in [(33, 1.15), (12, 0.78), (5, 0.46), (2, 0.24)]:
        noise = rng.normal(0, strength, (shape[0] // period, shape[1] // period)).astype("f")
        sdf += cv2.resize(noise, shape[::-1], interpolation=cv2.INTER_CUBIC)
    shore = dist(1 - protect) - dist(protect)
    sdf = np.minimum(sdf, blur(shore, 2))
    sdf = np.maximum(sdf, 6 - dist(((anchors | centre) == 0).astype("u1")))
    sdf[safe] = np.minimum(-0.7, sdf[safe])
    # Tiny enclosed unlabelled GIS pools get a marsh symbol, not the same
    # brightly outlined channel as a river. The wet mask stays unchanged.
    count, regions, stats, _ = cv2.connectedComponentsWithStats((sdf > 0).astype("u1"))
    pools = stats[:, 4] < 2400
    pools[0] = False
    pools[np.unique(regions[anchors + centre > 0])] = False
    margin = nd.maximum_filter(pools[regions], size=35)
    margin = blur(margin, 3)
    for v in seats:
        assert sdf[tuple(pixels(v["xy"])[::-1])] < 0
    for v in ports:
        assert sdf[tuple(pixels(v["xy"])[::-1])] > 0
        assert sdf[tuple(pixels(v["bank"])[::-1])] < 0
    for l in lanes:
        assert np.all(sdf[samples(l["p"])] > 0), l["id"]
    for k in matched:
        assert np.all(sdf[samples(profiles[k]["p"])] > 0), k

    # Separate dry and wet intervals at their new banks. No game edge is added.
    def segments(p):
        q = densify(p, 0.45 / S)
        a, b = pixels(q).T
        inside = (a >= 0) & (a < shape[1]) & (b >= 0) & (b < shape[0])
        water = sdf[b.clip(0, shape[0] - 1), a.clip(0, shape[1] - 1)] > 0
        labels = np.where(inside, water, -1)
        cuts = np.r_[0, np.flatnonzero(np.diff(labels)) + 1, len(q)]
        parts = []
        for i, j in zip(cuts, cuts[1:]):
            if labels[i] == -1 or j - i < 1:
                continue
            s = q[i : min(j + 1, len(q))]
            if len(s) < 2:
                continue
            path = np.asarray(LineString(s).simplify(0.022).coords)
            parts.append([int(water[i]), local(path)])
        return parts

    for road in roads:
        path = road.pop("p")
        road["ends"] = [path[0], path[-1]]
        road["parts"] = segments(path)
        if road["pier"]:
            road["pier"] = segments(road["pier"])
    for l in lanes:
        l["ends"] = [l["p"][0], l["p"][-1]]
        l["p"] = local(l["p"])
    for node in seats + ports:
        node["p"] = local(node["xy"])
    survey = dict(
        name=name, origin=[x, y], cities=seats, ports=ports, roads=roads, lanes=lanes, profiles=matched
    )
    write(work / (name + ".json"), survey)
    # One shared distance field per region avoids darker overlapping roads.
    road_mask = np.ones((H, W), "u1")
    for road in roads:
        for wetpart, points in road["parts"] + (road["pier"] or []):
            if not wetpart:
                coords = np.rint((np.array(points) - 0.5) * 16).astype("i4")
                cv2.polylines(road_mask, [coords], False, 0, 1, shift=4)
    centre_distance = dist(road_mask)
    road_field = blur(centre_distance, 1.0)
    road_field[centre_distance > 18] = 30
    road_field.astype("<f4").tofile(work / (name + ".roads"))
    elev = grid(0, "<i2")
    elevation = cv2.resize(elev.astype("f"), shape[::-1], interpolation=cv2.INTER_CUBIC)
    np.stack([crop(sdf), crop(elevation), crop(margin)], axis=0).astype("<f4").tofile(
        work / (name + ".bin")
    )
    audit[name] = dict(
        originalWet=round(float(crop(old).mean()), 6),
        baseWet=round(float(crop(base).mean()), 6),
        wet=round(float((crop(sdf) > 0).mean()), 6),
        profiles=matched,
        cities=len(seats),
        ports=len(ports),
        roads=len(roads),
        lanes=len(lanes),
        addedForLanes=int(crop((anchors > 0) & (wet == 0)).sum()),
        overlapTown=int(crop((protect > 0) & (surface > 0)).sum()),
    )
    print(name, audit[name], flush=True)


if __name__ == "__main__":
    catalogue()
    for key, xy in samples.items():
        cut(key, *xy)
    write(work / "survey.json", audit)
