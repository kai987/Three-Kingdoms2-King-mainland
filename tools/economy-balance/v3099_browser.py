"""Verify Wudu old saves through development, defections, unpaid meals and paid food."""

import argparse
import gzip
import json
from pathlib import Path

from common import to_json
from v3081_observe import engine
from v3086_results import read
from v3095_browser import snapshot, verify as verify_worlds
from remake.campaign import verified_save_content


def make(root, out):
    samples = []
    for name, group, arm, start, end in [
        ("original-development", "history", "control", 27, 28),
        ("original-purchase", "history", "local-front", 28, 29),
        ("li-yan-joins", "history", "local-front", 39, 41),
        ("two-departures", "history", "control", 44, 47),
        ("first-unpaid-meals", "fixed-local-front", "control", 47, 51),
        ("later-unpaid-meals", "fixed-local-front", "control", 52, 57),
        ("post-purchase-meal", "fixed-local-front", "local", 47, 50),
        ("post-accession-reload", "fixed-local-front", "local-reload", 41, 43),
    ]:
        city = "wudu"
        game = engine("227-02")
        folder = root / group / arm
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


def verify(suite, output):
    verify_worlds(suite, output)
    fields = []
    for case in read(suite / "samples.json"):
        for expected in case["expected"][1:]:
            f = output / (case["name"] + "-" + str(expected["turn"]) + ".json")
            state = verified_save_content(read(f))["state"]
            city = state["cities"]["wudu"]
            roster = city["roster"]["officer_ids"]
            members = {
                str(i): dict(
                    in_wudu=i in roster,
                    owner=state["officers"][str(i)]["faction_id"],
                    troops=state["officers"][str(i)]["troops"],
                )
                for i in (343, 903, 44, 437)
            }
            t = state["turn"]
            if case["name"] == "li-yan-joins" and t >= 40:
                assert members["903"]["in_wudu"] and members["903"]["owner"] == "wei"
            if case["name"] == "two-departures":
                assert not members["44"]["in_wudu"] and members["44"]["owner"] == "shu"
                if t >= 47:
                    assert (
                        not members["437"]["in_wudu"]
                        and members["437"]["owner"] == "shu"
                    )
            fields.append(
                dict(
                    case=case["name"],
                    turn=t,
                    grain=city["grain"],
                    gold=city["gold"],
                    people=members,
                    rng=state["rng"],
                )
            )
    to_json(output / "field-readback.json", fields)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("make", "verify"))
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    (make if a.action == "make" else verify)(a.source, a.out)
