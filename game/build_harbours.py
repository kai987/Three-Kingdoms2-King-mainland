"""Compile cartographic paths without changing campaign route identities."""

import argparse
import base64
from functools import lru_cache
import json
from pathlib import Path
import subprocess
import sys

import cv2
import numpy as np
from skimage.graph import route_through_array

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "source"))
from remake import canals, world_campaign


def survey():
    data = json.loads((ROOT / "data/campaigns/208-10.json").read_text())
    pack = world_campaign.additions(data)
    n = len(data["travel_routes"])
    canals.configure(data)
    extra = data["travel_routes"][n:]
    return json.loads(
        subprocess.check_output(
            ["node", str(ROOT / "harbour_survey.cjs")],
            input=json.dumps(dict(pack=pack, extra=extra)).encode(),
        )
    )


def water_mask():
    raw = base64.b64decode((ROOT / "map-bridge-banks.js").read_text().split('"')[1])
    sizes = []
    n = bit = 0
    for b in raw:
        n += (b & 127) << bit
        if b < 128:
            sizes.append(n)
            n = bit = 0
        else:
            bit += 7
    return np.repeat(
        np.arange(len(sizes), dtype=np.uint32).astype(np.uint8) % 2, sizes
    ).reshape(14400, 14976)


def points(d):
    a = np.array([v.split() for v in d[1:].replace("M", "L").split("L")], float)
    return a[np.r_[True, np.any(np.diff(a, axis=0), axis=1)]]


def samples(ps, step=0.0625):
    ds = np.r_[0, np.cumsum(np.linalg.norm(np.diff(ps, axis=0), axis=1))]
    grid = np.linspace(0, ds[-1], int(np.ceil(ds[-1] / step)) + 1)
    return np.column_stack([np.interp(grid, ds, a) for a in ps.T])


def crop(ps, pad):
    lo = np.maximum(0, np.floor((ps.min(axis=0) - pad) * 8).astype(int))
    hi = np.ceil((ps.max(axis=0) + pad) * 8).astype(int)
    return lo, wet[lo[1] : hi[1], lo[0] : hi[0]]


def mask(ps):
    x, y = np.floor(8 * ps).astype(int).T
    return wet[y, x].astype(bool)


def simplify(ps, epsilon=0.16):
    return (
        cv2.approxPolyDP(ps.astype("float32"), epsilon, False)
        .reshape(-1, 2)
        .astype(float)
    )


def fair(ps, rounds=2):
    for _ in range(rounds):
        x = 0.75 * ps[:-1] + 0.25 * ps[1:]
        y = 0.25 * ps[:-1] + 0.75 * ps[1:]
        ps = np.vstack([ps[0], np.stack([x, y], axis=1).reshape(-1, 2), ps[-1]])
    return ps


def nearest_water(p):
    lo, tile = crop(p[None], 12)
    dist = cv2.distanceTransform(tile, cv2.DIST_L2, 5)
    coords = np.argwhere(dist >= 5)[:, ::-1]
    return (
        coords[np.linalg.norm(coords + 0.5 - (8 * p - lo), axis=1).argmin()] + lo + 0.5
    ) / 8


def berth(p, sites, sea, other, approach):
    # Prefer a dry approach on the town's side of the original waterway.
    lo, tile = crop(p[None], 18)
    depth = cv2.distanceTransform(tile, cv2.DIST_L2, 5)
    # A neighbouring pool may be closer to the city but disconnected
    # from the incoming channel. Follow it towards the open reach first.
    _, component = cv2.connectedComponents((depth >= 1.4).astype(np.uint8))
    target = nearest_water(approach)
    i, j = np.floor(target * 8 - lo).astype(int)
    channel = component[j, i]
    candidates = np.argwhere((depth >= 5) & (depth < 8) & (component == channel))[
        :, ::-1
    ]
    candidates = (candidates + lo + 0.5) / 8
    delta = np.linalg.norm(candidates - p, axis=1)
    candidates = candidates[delta < 16]
    delta = delta[delta < 16]
    if not len(delta):
        raise ValueError(("no bank", p))
    cost = delta * 0.72
    # For small islands and divided channels prefer the bank actually
    # reachable from the fort. A remote branch must not win on depth alone.
    _, land = cv2.connectedComponents(1 - tile)
    ix, iy = np.floor(candidates * 8 - lo).astype(int).T
    for site in sites:
        u, v = np.floor(site * 8 - lo).astype(int)
        if 0 <= u < tile.shape[1] and 0 <= v < tile.shape[0] and land[v, u]:
            shore = cv2.distanceTransform(
                (land != land[v, u]).astype(np.uint8), cv2.DIST_L2, 5
            )
            cost += np.minimum(
                22, np.maximum(shore[iy, ix] - depth[iy, ix] - 0.3, 0) * 1.8
            ) / len(sites)
        length = np.linalg.norm(candidates - site, axis=1)
        cost += (
            length * 0.49 + np.maximum((12 if sea else 9) - length, 0) * 2.1
        ) / len(sites)
        for ratio in np.linspace(0.06, 0.88, 18):
            cost += mask(candidates * (1 - ratio) + ratio * site) * 0.56 / len(sites)
    for q in other:
        if np.linalg.norm(p - q) < 25:
            cost += np.maximum(7 - np.linalg.norm(candidates - q, axis=1), 0) * 2.2
    return candidates[cost.argmin()]


@lru_cache(None)
def connect(start, end):
    if start > end:
        return connect(end, start)[::-1]
    ps = np.array([start, end])
    for pad in (5, 16, 42, 85):
        lo, tile = crop(ps, pad)
        depth = cv2.distanceTransform(tile, cv2.DIST_L2, 5)
        a, b = np.floor(ps * 8 - lo).astype(int)[:, ::-1]
        for margin in (3, 1.4):
            cost = 1 + 4 / (depth + 0.1)
            cost[depth < margin] = np.inf
            try:
                path, _ = route_through_array(cost, tuple(a), tuple(b))
            except ValueError:
                continue
            raw = (np.array(path)[:, ::-1] + lo + 0.5) / 8
            raw[0], raw[-1] = ps
            for e in (0.42, 0.2, 0.09):
                result = simplify(fair(simplify(raw, e)), 0.042)
                if mask(samples(result)).all():
                    return result
            return raw
    raise ValueError(("disconnected water", start, end))


def repair(ps, a, b):
    # Keep the authored bends and only reroute the ends and dry intervals.
    ps = ps.copy()
    if np.linalg.norm(a - ps[0]) > 0.01:
        i = np.linalg.norm(ps[: min(30, len(ps) - 1)] - a, axis=1).argmin()
        ps = np.vstack([a, ps[i:]])
    if np.linalg.norm(b - ps[-1]) > 0.01:
        i = np.linalg.norm(ps[::-1][: min(30, len(ps) - 1)] - b, axis=1).argmin()
        ps = np.vstack([ps[: len(ps) - i], b])
    ps[0], ps[-1] = a, b
    # Also leave clearance for projection rounding near a narrow headland.
    q = samples(ps)
    clear = mask(q)
    for shift in ((0.14, 0), (-0.14, 0), (0, 0.14), (0, -0.14)):
        clear &= mask(q + shift)
    if clear.all():
        return ps
    bad = np.flatnonzero(~clear)
    ends = np.flatnonzero(np.diff(bad) > 80)
    result = []
    cursor = 0
    for i, j in zip(bad[np.r_[0, ends + 1]], bad[np.r_[ends, len(bad) - 1]]):
        left = max(cursor, i - 32)
        right = min(len(q) - 1, j + 32)
        while left > cursor and not clear[left]:
            left -= 1
        while right < len(q) - 1 and not clear[right]:
            right += 1
        if left > cursor:
            result.extend(simplify(q[cursor : left + 1], 0.025))
        result.extend(connect(tuple(q[left]), tuple(q[right])))
        cursor = right
    if cursor < len(q) - 1:
        result.extend(simplify(q[cursor:], 0.025))
    return np.array(result)


def lanes(t):
    pins = {}
    port = {p["code"]: p for p in t["ports"].values()}
    aliases = {}
    prior = []
    for k, l in t["legs"].items():
        ps = points(l["d"])
        for code, p in [(l["a"], ps[0]), (l["b"], ps[-1])]:
            if code in pins:
                continue
            if l.get("canal") not in (None, "hai"):
                pins[code] = p
            elif code in port:
                city = port[code]["id"]
                sites = np.array(list(t["places"][city].values()))
                alias = next(
                    (
                        c
                        for c, q in prior
                        if port[c]["id"] == city
                        and port[c]["mode"] == port[code]["mode"]
                        and np.linalg.norm(q - p) < 5
                    ),
                    None,
                )
                if alias:
                    pins[code] = pins[alias]
                    aliases[code] = alias
                else:
                    track = samples(ps if code == l["a"] else ps[::-1], 0.25)
                    # The Gaya coast has a separate lagoon behind the spit.
                    lead = 64 if city == "gaya" else 40
                    approach = track[min(len(track) // 2, lead)]
                    pins[code] = berth(
                        p,
                        sites,
                        l["mode"] == "sea",
                        [pins[c] for c, q in prior],
                        approach,
                    )
                    prior.append((code, p))
            else:
                pins[code] = nearest_water(p)
    paths = {}
    for k, l in t["legs"].items():
        ps = points(l["d"])
        cut = l.get("canal") not in (None, "hai")
        a, b = pins[l["a"]], pins[l["b"]]
        if cut:
            assert np.allclose([a, b], ps[[0, -1]])
            path = ps
        else:
            path = (
                connect(tuple(a), tuple(b))
                if l.get("canal") == "hai"
                else repair(ps, a, b)
            )
        path = path.round(3)
        path = path[np.r_[True, np.any(np.diff(path, axis=0), axis=1)]]
        if not cut:
            bad = (~mask(samples(path, 0.04))).sum()
            if bad:
                raise ValueError(("dry samples", k, bad))
        paths[k] = path.tolist()
    return paths, {c: p.round(3).tolist() for c, p in pins.items()}, aliases


def elevations():
    raw = base64.b64decode((ROOT / "map-road-field.js").read_text().split('"')[1])
    cells = []
    it = iter(raw)
    for b in it:
        if b == 255:
            n = next(it)
            cells.extend([next(it)] * n)
        else:
            cells.append(b)
    return np.array(cells).reshape(900, 936) // 16


def towpath(start, end, field):
    ps = np.array([start, end])
    lo, tile = crop(ps, 7)
    y, x = np.indices(tile.shape)
    heights = field[(y + lo[1]) // 16, (x + lo[0]) // 16]
    edge = cv2.distanceTransform(1 - tile, cv2.DIST_L2, 5)
    relief = cv2.GaussianBlur(heights.astype(float), (0, 0), 9)
    # Broad undulations discourage stair-step diagonals on level plains.
    roll = 0.09 * np.sin((x + lo[0]) / 28) * np.cos((y + lo[1]) / 32)
    cost = 1 + roll + (relief / 8) ** 2 + 0.85 * np.exp(-edge / 5) + tile * 15
    a, b = np.floor(ps * 8 - lo).astype(int)[:, ::-1]
    steps, _ = route_through_array(cost, tuple(a), tuple(b))
    line = (np.array(steps)[:, ::-1] + lo + 0.5) / 8
    line[0], line[-1] = ps
    # Round bends within the surveyed corridor. The last piece under
    # the jetty meets the same literal coordinate as its shipping lane.
    curve = simplify(fair(simplify(line, 0.53), 3), 0.045)
    # A slight bow on long exposed sections, only if it stays on dry ground.
    result = [curve[0]]
    for a, b in zip(curve, curve[1:]):
        length = np.linalg.norm(b - a)
        if length > 6:
            for sign in [1, -1]:
                f = np.linspace(0, 1, int(length) + 1)[:, None]
                normal = np.array([a[1] - b[1], b[0] - a[0]]) / length
                arc = (
                    a
                    + (b - a) * f
                    + sign * normal * np.sin(f * np.pi) ** 2 * min(1.4, 0.055 * length)
                )
                if not mask(samples(arc)).any():
                    result.extend(arc[1:-1])
                    break
        result.append(b)
    return np.array(result).round(3).tolist()


def publish(t, paths, pins, aliases):
    assert len(paths) == len(t["legs"])
    field = elevations()
    roads = {}
    for key, p in t["ports"].items():
        code = p["code"]
        if code in aliases:
            roads[key] = p["id"] + "@" + aliases[code]
            continue
        roads[key] = {
            coord: towpath(site, pins[code], field)
            for coord, site in t["places"][p["id"]].items()
        }
    directions = {l["a"] + ":" + l["b"]: paths[k] for k, l in t["legs"].items()}
    assert len(directions) == len(paths)
    data = dict(lanes=directions, roads=roads, approaches=t["approaches"])
    return (
        "// Generated by build_harbours.py\nglobalThis.GameHarbourData="
        + json.dumps(data, separators=(",", ":"))
        + ";\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "out", type=Path, help="Scratch directory for the survey and mask"
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check the published atlas without writing it",
    )
    args = parser.parse_args()
    out = args.out
    out.mkdir(exist_ok=True, parents=True)
    (out / "survey.json").write_text(json.dumps(survey()))
    np.save(out / "wet.npy", water_mask())
    t = json.loads((out / "survey.json").read_text())
    wet = np.load(out / "wet.npy", mmap_mode="r")
    paths, pins, aliases = lanes(t)
    print("paths", len(paths), "pins", len(pins), "merged", len(aliases))
    (out / "paths.json").write_text(json.dumps([paths, pins, aliases]))

    payload = publish(t, paths, pins, aliases)
    target = ROOT / "map-harbour-data.js"
    if args.check:
        if payload != target.read_text():
            raise SystemExit("Stale harbour atlas")
    else:
        target.write_text(payload)
