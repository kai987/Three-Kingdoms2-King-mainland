"""Independently audit the static publication, recorded cold/warm loads and paired gestures."""
import argparse
import gzip
import hashlib
import html
import json
import re
import statistics
import subprocess
from pathlib import Path

folder = Path("docs/verification/lod71")
assets = Path("game/assets/map-426")
prefix = "assets/map-426/"
evidence = folder / "manifests.json.gz"
parser = argparse.ArgumentParser()
parser.add_argument("--capture", nargs=2, type=Path, metavar=("OLD", "NEW"))
parser.add_argument("--site", type=Path, help="also hash the published files")
args = parser.parse_args()


def read(name):
    return json.loads((folder / (name + ".json")).read_text())


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def encode(data):
    return (json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n").encode()


def manifest(path):
    obj = json.loads((path / "runtime/build.json").read_text())
    assert sha256(encode(obj["files"])) == obj["content_sha256"]
    return obj


def metadata(path):
    source = (path / "index.html").read_text()
    worker = (path / "map-cache-sw.js").read_bytes()
    assert f'data-map-cache="{sha256(worker)}"' in source
    stamp = re.search(r' data-gis="([0-9a-f]{64})"', source)[1]
    aliases = json.loads(html.unescape(re.search(r' data-shared-tiles="([^"]*)"', source)[1]))
    inventory = json.loads(worker.split(b"const inventory=", 1)[1].split(b";\n", 1)[0])
    return dict(aliases=aliases, stamp=stamp, inventory=inventory)


plan = read("plan")
if args.capture:
    old, new = args.capture
    record = dict(before=manifest(old), after=manifest(new), **metadata(new))
    evidence.write_bytes(gzip.compress(encode(record), mtime=0))
data = json.loads(gzip.decompress(evidence.read_bytes()))
assert data["before"]["commit"] == plan["baseline"]
before, after = (data[k]["files"] for k in ("before", "after"))
for key, files in (("before", before), ("after", after)):
    assert sha256(encode(files)) == data[key]["content_sha256"]
    print(key, len(files), sum(r["bytes"] for r in files.values()))
assert sum(r["bytes"] for r in before.values()) - sum(r["bytes"] for r in after.values()) >= 100_000_000
aliases = data["aliases"]
assert set(before) - set(after) == {prefix + f for f in aliases}
assert set(after) - set(before) == {"map-cache-sw.js"}
seasons = ("", "spring/", "summer/", "winter/")
tiles = {f"{d}{season}eqc-{i}-{j}.webp": (d, i, j)
         for d in ("", "mid/", "d4/", "d6/", "d12/") for season in seasons
         for i in range(-2, 12) for j in range(-2, 12)}
atlases = {d + s + m + ".webp" for d in ("", "atlas1/", "atlas2/", "atlas4/")
           for s in seasons for m in ("world", "expanded")}
assert len(tiles) + len(atlases) == 3952
for f, target in aliases.items():
    assert f != target and tiles[f] == tiles[target] and target not in aliases
physical = {}
for f in sorted(set(tiles) | atlases):
    key = aliases.get(f, f)
    row = before[prefix + f]
    assert row == after[prefix + key], f
    raw = (assets / f).read_bytes()
    assert len(raw) == row["bytes"] and sha256(raw) == row["sha256"], f
    physical[key] = [row["sha256"], row["bytes"]]
logical = {k: before[k]["sha256"] for k in sorted(before) if k.startswith(prefix) and k.endswith(".webp")}
assert data["stamp"] == sha256(encode(logical))
assert data["inventory"] == dict(version=data["stamp"], files=physical)
print("shared", len(aliases), sum(before[prefix + f]["bytes"] for f in aliases))
if args.site:
    published = manifest(args.site)["files"]
    assert all(v == data[k] for k, v in metadata(args.site).items())
    for key, (digest, size) in physical.items():
        raw = (args.site / (prefix + key)).read_bytes()
        assert len(raw) == size and sha256(raw) == digest
        assert published[prefix + key] == after[prefix + key]
    assert published["map-cache-sw.js"] == after["map-cache-sw.js"]
    assert not any((args.site / (prefix + f)).exists() for f in aliases)


def sizes(scene, result):
    requests = [q for q in result["requests"] if q["scene"] == scene]
    visible = {f for r in result["rows"] if r["scene"] == scene for f in [r["overview"], *r["paths"]]}
    assert visible <= {r["file"] for r in requests if r["status"] == 200}
    for r in requests:
        assert r["complete"] and r["status"] in (200, 304)
        assert r["bytes"] == (0 if r["status"] == 304 else before[prefix + r["file"]]["bytes"])
    return [sum(r["bytes"] for r in requests if r["step"] <= step) for step in range(len(plan["zoom"]))]


arms = [read(k) for k in ("before", "after")]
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
        if s < 3 and row["z"] == 32:
            assert row["paths"] and all(tiles[f][0] == "" for f in row["paths"])
levels = {"d4/": 4, "d6/": 6, "mid/": 8, "d12/": 12, "": 16}
for old, new in zip(*(a["rows"] for a in arms)):
    assert {**old, "paths": new["paths"]} == new
    x, y = [{tiles[f][1:]: levels[tiles[f][0]] for f in row["paths"]} for row in (old, new)]
    assert x.keys() == y.keys() and all(y[k] >= x[k] for k in x)
for scene in range(n):
    a, b = [sizes(scene, arm) for arm in arms]
    assert b[-1] <= a[-1] * (.9 if scene < 3 else 1)
    print(scene, a[-1], b[-1], round(100 * (1-b[-1]/a[-1]), 2),
          "higher stops", [(z, r-l) for z, l, r in zip(plan["zoom"], a, b) if r > l])

cache = read("cache")
assert not cache["errors"]
visits = cache["visits"]
assert len(visits) == 5 and visits[-1]["mode"] == "disabled"
assert not visits[-1]["stored"] and not visits[-1]["workerHits"] and visits[-1]["bytes"]
for v in visits:
    assert v["bytes"] == sum(x["bytes"] for x in v["origin"])
    assert all(x["complete"] and x["status"] == 200 and x["bytes"] == physical[x["file"]][1]
               for x in v["origin"])
    assert len(v["stored"]) <= 160 and sum(k[1] for k in v["stored"]) <= 96*1024*1024
    assert all(k in physical.values() for k in v["stored"])
for i in range(2):
    cold, warm = visits[2*i:2*i+2]
    assert (cold["mode"], warm["mode"]) == ("cold", "warm")
    assert cold["scene"] == warm["scene"] == [1, 6][i]
    assert cold["rows"] == warm["rows"] and [r["z"] for r in cold["rows"]] == plan["zoom"]
    assert cold["bytes"] and warm["bytes"] <= cold["bytes"]*.1 and warm["workerHits"]
    print("origin", cold["scene"], cold["bytes"], warm["bytes"], warm["workerHits"])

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

for name in ("trials/first/settle", "trials/texture", "settle"):
    timing = read(name)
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
            if key == "ms":
                print(name, s, gesture, pair)
                if name == "trials/texture":
                    assert pair[1] <= (pair[0] * .9 if gesture == "pinch" else pair[0] + 1000/60)
            if name == "settle" and key == "ms" and pair[1] >= pair[0]:
                print("Latency target missed", s, gesture)

for name, flag, count in (("gesture", "--phones", 36), ("map", "--phones", 120), ("uhd", "--uhd", 120)):
    doc = read(name)
    cmd = ["node", "tools/gl61/map.cjs", str(folder / (name + ".json")), "verify", flag]
    subprocess.run(cmd + (["--sustained"] if count == 120 else []), check=True, stdout=subprocess.DEVNULL)
    for row in doc["rows"]:
        times = row["times"]
        assert len(times) == count and abs(sum(times)-row["elapsed"]) < .01
        assert sorted(times)[(count*95+99)//100-1] == row["p95"]
        assert row["settled"] and row["writes"] == row["zoomWrites"] == 1
    for item in doc["summary"]:
        width = item["width"]
        frames = [r["times"] for r in doc["rows"] if r["arm"] == "optimized" and r["width"] == width]
        print(name, width, *(round(x, 2) for x in (*item["fps"], item["p95"][1], item["reductionPct"])),
              "max frame ms", round(max(map(max, frames)), 2))
        if count == 120 and width == 440:
            assert item["fps"][1] > 55.39
        if count == 120 and width >= 1000:
            assert item["p95"][1] <= 17 and item["fps"][1] >= 59.5
