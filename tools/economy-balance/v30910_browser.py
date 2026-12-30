"""Build and verify real old-save continuations against every full state and RNG."""

import argparse
import gzip
import json
from pathlib import Path

from common import to_json
from remake.campaign import verified_save_content
from v3081_observe import engine
from v3086_results import read
from v3095_browser import snapshot, verify as verify_worlds


def fields(payload):
    s = verified_save_content(payload)["state"]
    return dict(
        turn=s["turn"],
        donor=s["cities"]["jiameng"]["grain"],
        troops={str(i): s["officers"][str(i)]["troops"] for i in (230, 314)},
        marches=[
            dict(
                id=u["id"],
                bag=u["supply"]["remaining"],
                status=u["status"],
                target=u["target"],
            )
            for u in s["extension"]["travel"]["marches"]
            if u["id"] in (189, 190)
        ],
    )


def make(root, out):
    samples = []
    for group, mode, start, end, name in (
        ("history", "control", 44, 45, "original-official"),
        ("history", "adjacent", 40, 41, "original-transfer"),
        ("history", "adjacent", 44, 45, "first-unpaid"),
        ("history", "adjacent", 46, 48, "second-unpaid"),
        ("fixed-both", "node", 44, 45, "after-both-paid"),
        ("history", "adjacent", 52, 55, "actual-returns"),
    ):
        folder = root / group / mode
        g = engine("208-10")
        g.load_save(read(folder / f"turn-{start}.json.gz"), 0)
        lookup = {w["turn"]: w for w in read(folder / "run.json")["worlds"]}
        dst = out / name
        dst.mkdir(parents=True, exist_ok=True)
        payload = g.export_save(compact=bool(len(samples) % 2))
        file = dst / "before.json.gz"
        file.write_bytes(
            gzip.compress(
                json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode(),
                mtime=0,
            )
        )
        expected = [snapshot(payload, "jiameng")]
        receipts = [fields(payload)]
        for t in range(start + 1, end + 1):
            g.load_save(payload, g.revision)
            g.command("observe_turn", {}, g.revision)
            payload = g.export_save(compact=True)
            row = snapshot(payload, "jiameng")
            assert (row["world"], row["rng"]) == (lookup[t]["world"], lookup[t]["rng"])
            expected.append(row)
            receipts.append(fields(payload))
        samples.append(
            dict(
                name=name,
                populationCity="jiameng",
                input_version=read(file)["version"],
                expected=expected,
                receipts=receipts,
            )
        )
    to_json(out / "samples.json", samples)


def verify(suite, out):
    verify_worlds(suite, out)
    rows = []
    for sample in read(suite / "samples.json"):
        for receipt in sample["receipts"][1:]:
            file = out / f"{sample['name']}-{receipt['turn']}.json"
            observed = fields(read(file))
            assert observed == receipt
            rows.append(dict(case=sample["name"], **observed))
    to_json(out / "field-readback.json", rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("make", "verify"))
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    (make if a.action == "make" else verify)(a.source, a.out)
