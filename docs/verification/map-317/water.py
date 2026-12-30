"""Independent colour and topology check on the two painted tile sets."""
import json
from pathlib import Path
import numpy as np
from geographic_grid import forward
from measure import water

root = Path("build/m317")
drawing = json.loads((root / "native/extent.json").read_bytes())["geography"]["riverArt"]
channels = {r["key"]: np.asarray(r["points"])[:, :2] for r in drawing["lines"]}
profiles = ["yellow:wei-jin-mouth", "964 199:995 186", "han:upper", "710 426:845 525",
            "xia:huarong", "yong:marsh", *[k for k in channels if k.startswith("yunmeng:")]]
assert len(profiles) == 11
assert np.array_equal(channels[profiles[0]], channels[profiles[1]])
delta = channels[profiles[0]][-1]
mouth = channels[profiles[2]][-1]
assert np.allclose(delta, [1203.9, 375.6])
assert np.allclose(mouth, channels[profiles[3]][-1])
assert np.allclose(mouth, channels["yangtze:hankou:wuchang"][0])
assert np.min(np.linalg.norm(channels["Yangtze"] - mouth, axis=1)) < .01
assert np.min(np.linalg.norm(channels["han:upper"] - channels["xia:huarong"][-1], axis=1)) < .01
print("EQC", "estuary", *delta, "confluence", *mouth, "tidal cells", len(drawing["tidal"]))
for projection in ("eqc", "laea"):
    mask = water(projection, "current")
    def wet(points):
        if projection == "laea":
            points = forward(points/[26, -30]+[72, 50])
        x, y = (points.T*8).astype(int)
        return mask[y, x]
    for name in profiles:
        points = channels[name]
        test = wet(points)
        print(projection, name, len(test), "dry vertices", int((~test).sum()))
        assert test.all(), name
    assert wet(np.array([[1206,370],[1209,353]])).all()
    islands = np.array([[1072,595],[1070,600],[1061,597],[1064,588],[1082,597]])
    assert not wet(islands).any()
    print(projection, "2 tidal samples, 5 floodplain land samples passed")
