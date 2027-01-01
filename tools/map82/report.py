"""Recompute frame counts from the paired browser traces, without a user save."""
import json
from pathlib import Path
import sys

out = Path("docs/verification/map82")
source = Path("build/map82")
trace = out / "browser.json"
clients = ["chromium", "webkit", "touch"]
if "--collect" in sys.argv:
    keys = [f"{arm}-{client}" for client in clients for arm in ("old", "new")]
    keys += ["ui-chromium", "ui-webkit"]
    data = {k: json.loads((source / f"{k}.json").read_text()) for k in keys}
    for key in keys:
        assert all(not url.startswith(("/", "http", "file:")) for url in data[key]["requests"])
    trace.write_text(json.dumps(data, separators=(",", ":")) + "\n")
data = json.loads(trace.read_text())
checks = set()
for client in clients:
    results = []
    for arm in ("old", "new"):
        sample = data[f"{arm}-{client}"]
        assert sample["version"] == data[f"old-{client}"]["version"]
        assert sample["initial"]["turn"] == 34 and not sample["errors"]
        assert len(sample["rows"]) == 16 and len(sample["frames"]) > sample["gestureStart"]
        checks.update([sample["initial"]["checksum"], sample["end"]["checksum"]])
        missing = sum(not frame[6] for frame in sample["frames"])
        clipped = sum(frame[3] or frame[4] for frame in sample["frames"])
        if arm == "new":
            assert not missing and not clipped
        results.append((missing, len(sample["frames"]), clipped))
    print(client, results)
assert len(checks) == 1
for engine in ("chromium", "webkit"):
    sample = data["ui-" + engine]
    assert not sample["errors"] and sample["arrow"] <= 1
    assert sample["lambert"]["maxError"] < .003 and sample["raster"]["max"] < 2
    assert sample["mother"][0] == "仇" and sample["mother"][1] == "rgb(231, 209, 165)"
    assert sample["flags"] == ["#190005", "#2467ac"]
    print(engine, sample["raster"], sample["flags"], sample["arrow"])
