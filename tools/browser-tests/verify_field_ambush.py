"""Verify whole downloaded states against native execution and the pre-feature continuation."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "source"))
from remake.campaign import digest, verified_save_content


def verify(suite, output, old):
    samples = {r["name"]: r for r in json.loads((suite / "samples.json").read_bytes())}
    original = json.loads(old.read_bytes())
    checks = json.loads((output / "checks.json").read_bytes())
    expected = {(lang, case) for lang in ("zh-Hant", "ja") for case in samples}
    assert (
        len(checks) == len(expected)
        and {(r["language"], r["name"]) for r in checks} == expected
    )
    assert original["opening"] == samples["legacy"]["input"]
    assert (
        original["active"]
        == samples["legacy"]["cast"]
        == samples["legacy-wait"]["input"]
    )
    assert original["continuation"] == samples["legacy-wait"]["cast"]
    results = []
    for r in checks:
        f = output / (r["label"] + ".json")
        raw = f.read_bytes()
        payload = json.loads(raw)
        state = verified_save_content(payload)["state"]
        s = samples[r["name"]]
        assert (
            digest(state) == s["cast"] == r["expectedNative"]
            and r["rng"] == state["rng"]
            and not r["errors"]
        )
        results.append(
            dict(
                name=r["name"],
                locale=r["language"],
                commit=r["commit"],
                world=digest(state),
                file_sha256=hashlib.sha256(raw).hexdigest(),
                version=payload["version"],
                day=state["battle"]["round"],
                rng=r["rng"],
            )
        )
    (output / "readback.json").write_text(json.dumps(results, indent=2) + "\n")
    print(
        "Verified", len(results), "complete worlds and RNG including old-engine saves."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("suite", "out", "baseline"):
        parser.add_argument(key, type=Path)
    a = parser.parse_args()
    verify(a.suite, a.out, a.baseline)
