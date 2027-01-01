"""Recompute the matched ramp, transfer sizes and gesture checks from unrounded measurements."""
import json
import statistics
import subprocess
import sys
from pathlib import Path

folder = Path("docs/verification/lod70")
assets = Path("game/assets/map-426")


def read(name):
    return json.loads((folder / (name + ".json")).read_text())


def level(row):
    files = row["paths"]
    if not files:
        return {"atlas1": .5, "atlas2": 1, "atlas4": 2, "winter": 3}[row["overview"].split("/")[0]]
    prefixes = {file.split("/")[0] for file in files}
    assert len(prefixes) == 1
    return {"d4": 4, "d6": 6, "mid": 8, "d12": 12, "winter": 16}[prefixes.pop()]


def sizes(scene, result):
    requests = [q for q in result["requests"] if q["scene"] == scene]
    visible = {f for r in result["rows"] if r["scene"] == scene for f in [r["overview"], *r["paths"]]}
    fetched = {r["file"] for r in requests if r["status"] == 200}
    assert visible <= fetched, visible - fetched
    for r in requests:
        assert r["complete"] and r["status"] in (200, 304)
        assert r["bytes"] == (0 if r["status"] == 304 else (assets / r["file"]).stat().st_size)
    total = sum(r["bytes"] for r in requests)
    boot = sum(r["bytes"] for r in requests if r["step"] < 0)
    return dict(distinct=sum((assets / f).stat().st_size for f in visible), total=total,
                zoom=total-boot, returned=sum(r["status"] == 200 for r in requests), requests=len(requests))


plan = read("plan")
arms = [read(k) for k in ("before", "window", "after")]
n = len(plan["viewports"])
assert len({a["version"] for a in arms}) == 1
for result in arms:
    assert not result["errors"] and len(result["rows"]) == n * len(plan["zoom"])
    for i, row in enumerate(result["rows"]):
        s, t = divmod(i, len(plan["zoom"]))
        assert (row["scene"], row["step"], row["z"]) == (s, t, plan["zoom"][t])
        assert row["camera"]["zoom"] == row["z"] and row["cities"] > 0
        assert row["overview"].endswith("winter/expanded.webp")
        assert bool(row["paths"]) == (row["direct"] or bool(row["drawn"]))
        if level(row) not in (3, 16):
            assert (row["drawn"] or row["display"]) <= level(row) * 1.15 + .002
        if s < 3 and row["z"] == 32:
            assert level(row) == 16
for old, middle, new in zip(*(a["rows"] for a in arms)):
    assert middle == new
    for k in ("camera", "view", "viewport", "cities", "display"):
        assert old[k] == new[k]
    assert min(level(new), new["drawn"] or new["display"]) >= min(level(old), old["drawn"] or old["display"])
    if old["paths"]:
        assert old["paths"] == new["paths"]
for scene in range(n):
    a, m, b = [sizes(scene, arm) for arm in arms]
    assert m["distinct"] == b["distinct"] and m["total"] == b["total"]
    for key in ("distinct", "total"):
        assert b[key] <= a[key] * (.8 if scene < 3 else 1)
    print(scene, a, b, round(100 * (1-b["total"] / a["total"]), 2))

scenes = read("scenes")
assert not scenes["errors"] and len(scenes["results"]) == 4
for r in scenes["results"]:
    assert r["aligned"] and not r["overflow"] and r["tap"] == "henan"
assert scenes["results"][0]["lossRestored"] == scenes["results"][0]["cities"]
assert all(r["hiddenRoads"] and r["hiddenInSvg"] for r in scenes["results"][:2])
assert scenes["results"][2]["disable"] and scenes["results"][3]["engine"] == "webkit"
assert len(read("restore")) == 2
for r in read("restore"):
    assert not r["errors"] and r["pan"]["jobs"] == [["terrain"]]
    for action in ("repeat", "restore"):
        assert r[action]["same"] and not r[action]["jobs"] and r[action]["camera"] == r["original"]
if "--ramp" in sys.argv:
    sys.exit(0)

timing = read("settle")
assert not timing["errors"] and len(timing["samples"]) == 24
for s, gesture in ((1, "pan"), (1, "wheel"), (5, "pan"), (5, "pinch")):
    rows = [r for r in timing["samples"] if r["scene"] == s and r["gesture"] == gesture]
    assert len(rows) == 6
    for row in rows:
        assert abs(row["targetWidth"]-row["presentedWidth"]) < 1.5
        assert row["refreshed"] and row["ms"] > 0 and len(row["frames"]) == 12
        for key in ("start", "end", "cities", "size", "box", "changedTiles"):
            assert row[key] == rows[0][key], key
    for key in ("ms", "changes", "preview"):
        pair = []
        for arm in (0, 1):
            arm_rows = [r for r in rows if r["arm"] == arm]
            assert sorted(r["round"] for r in arm_rows) == [0, 1, 2]
            pair.append(statistics.median(r[key] for r in arm_rows))
        print(s, gesture, key, pair)
        if key == "ms" and pair[1] >= pair[0]:
            print("Latency target missed", s, gesture)

subprocess.run(["node", "tools/gl61/map.cjs", str(folder / "map.json"), "verify", "--phones"], check=True)
