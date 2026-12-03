"""Load historical ordinary and compact saves, step through deliveries, returns and the Liucheng meal."""

import argparse
import gzip
import json
from pathlib import Path

from common import to_json
from v3081_observe import engine
from v3086_results import read
from v3095_browser import snapshot, verify


def make(root, out):
    samples = []
    for name, arm, start, end, city in [
        ("baxi-outbound", "10", 153, 155, "baxi"),
        ("hanzhong-return", "10", 155, 157, "hanzhong"),
        ("fuling-outbound", "11", 158, 161, "fuling"),
        ("bajun-return", "11", 161, 163, "bajun"),
        ("liucheng-official", "00", 180, 181, "liucheng"),
        ("liucheng-both", "11", 180, 181, "liucheng"),
    ]:
        game = engine("227-02")
        folder = root / "fixed" / arm
        game.load_save(read(folder / f"turn-{start}.json.gz"), 0)
        states = {r["turn"]: r for r in read(folder / "run.json")["worlds"]}
        payload = game.export_save(compact=bool(len(samples) % 2))
        dest = out / name
        dest.mkdir(parents=True, exist_ok=True)
        file = dest / "before.json.gz"
        # Preserve the engine export order in the actual version-two input bytes.
        file.write_bytes(
            gzip.compress(
                json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode(),
                mtime=0,
            )
        )
        payload = read(file)
        expected = [snapshot(payload, city)]
        for turn in range(start + 1, end + 1):
            game.load_save(payload, game.revision)
            game.command("observe_turn", {}, game.revision)
            payload = game.export_save(compact=True)
            row = snapshot(payload, city)
            assert (row["world"], row["rng"]) == (
                states[turn]["world"],
                states[turn]["rng"],
            )
            expected.append(row)
        samples.append(
            dict(
                name=name,
                populationCity=city,
                input_version=read(dest / "before.json.gz")["version"],
                expected=expected,
            )
        )
    to_json(out / "samples.json", samples)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("make", "verify"))
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    (make if a.action == "make" else verify)(a.source, a.out)
