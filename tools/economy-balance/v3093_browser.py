"""Verify normal saves and continuations of already-paid diagnostic supplies in the real client."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path
from common import to_json
from v3081_observe import engine
from v3086_results import read
from v3092_browser import snapshot
from v3093_inputs import SPEC


def make(root, output, *, paid_modes=("protected-early", "last")):
    samples = []
    for case in SPEC["fixed"]:
        name = case["name"]
        configs = [("normal", None)]
        if name == "shu-221":
            configs.append((paid_modes[0], 61))
        elif name == "shi-346":
            configs.append((paid_modes[1], 92))
        for mode, start in configs:
            source = root / "final/fixed" / name / mode
            events = read(source / "events.json.gz")
            moves = [
                r for r in events if r["event"] == "move" and r["unit_id"] == case["id"]
            ]
            (receipt,) = [
                r for r in moves if r["action"] in ("city_received", "retreat_received")
            ]
            offers = read(source / "offers.json.gz")
            key = f"{name}-{mode}"
            sample = dict(
                name=key,
                march=case["id"],
                cities=sorted(
                    {
                        receipt["city"],
                        *(r["city"] for r in offers),
                        *(r["pivot"] for r in offers),
                    }
                ),
                returning=dict(
                    home=receipt["city"], people=[r["id"] for r in receipt["people"]]
                ),
            )
            input_file = (
                source / f"turn-{start}.json.gz"
                if start
                else root / "checkpoints" / name / "checkpoint.json.gz"
            )
            g = engine(case["scenario"])
            g.load_save(read(input_file), 0)
            before = g.export_save(compact=(len(samples) % 2 == 1))
            path = output / key
            path.mkdir(parents=True, exist_ok=True)
            # A real ordinary export retains insertion order. Sorted keys are safe for
            # hashing, but changing them in this input can change AI iteration order.
            file = path / "before.json.gz"
            wire = json.dumps(
                before, ensure_ascii=False, separators=(",", ":")
            ).encode()
            file.write_bytes(gzip.compress(wire, mtime=0))
            persisted = read(file)
            g.load_save(persisted, g.revision)
            expected = [snapshot(persisted, sample)]
            refs = {r["turn"]: r for r in read(source / "run.json")["worlds"]}
            while g.state.turn < receipt["event_turn"]:
                g.command("observe_turn", {}, g.revision)
                save = g.export_save(compact=True)
                current = snapshot(save, sample)
                ref = refs[current["turn"]]
                assert (current["world"], current["rng"]) == (
                    ref["world"],
                    ref["rng"],
                ), (key, current["turn"])
                expected.append(current)
                g.load_save(save, g.revision)
            assert expected[-1]["march"] is None and all(
                p[2] for p in expected[-1]["crew"]
            )
            samples.append(
                dict(
                    sample,
                    expected=expected,
                    input_version=before["version"],
                    receipt=receipt["people"],
                )
            )
    to_json(output / "samples.json", samples)


def verify(suite, output):
    samples = read(suite / "samples.json")
    checks = read(output / "checks.json")
    assert len(samples) == len(checks) == 5
    downloads = []
    for case, check in zip(samples, checks):
        assert case["name"] == check["name"] and not check["errors"]
        for expected in case["expected"][1:]:
            file = output / f"{case['name']}-{expected['turn']}.json"
            actual = snapshot(read(file), case)
            assert actual == expected, (case["name"], actual["turn"])
            downloads.append(
                dict(
                    case=case["name"],
                    sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
                    **actual,
                )
            )
    to_json(output / "native-readback.json", downloads)
    print(
        "Verified",
        len(downloads),
        "downloaded campaign states in",
        len(samples),
        "windows",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("make", "verify"))
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    (make if args.action == "make" else verify)(args.source, args.output)
