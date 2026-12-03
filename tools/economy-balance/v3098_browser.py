"""Verify old ordinary and compact files across Yulin accessions, real city meals and paid supplies."""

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
    for name, lane, arm, start, end in [
        ("formal-garrison", "normal", "control", 155, 158),
        ("two-recruits", "neighbour", "control", 155, 158),
        ("market-receipt", "neighbour", "local", 157, 159),
        ("shortage", "neighbour", "control", 175, 179),
        ("purchase-followup", "neighbour", "local", 175, 179),
        ("nearby-source", "neighbour", "ordinary", 175, 177),
        ("granary-receipt", "neighbour", "adjacent", 176, 178),
    ]:
        city = "hepu" if name == "nearby-source" else "yulin"
        game = engine("227-02")
        folder = root / ("fixed-" + lane) / arm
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
            yulin = state["cities"]["yulin"]
            members = yulin["roster"]["officer_ids"]
            affiliates = {}
            for ident in ("clerk-000256", "clerk-000188"):
                person = state["officers"].get(ident)
                affiliates[ident] = (
                    dict(
                        roster=ident in members,
                        owner=person["faction_id"],
                        troops=person["troops"],
                    )
                    if person
                    else None
                )
            if case["name"] == "two-recruits":
                for ident, settlement in (("clerk-000256", 156), ("clerk-000188", 157)):
                    # Observation at turn N+1 includes decisions and supply from turn N.
                    if expected["turn"] > settlement:
                        assert (
                            affiliates[ident]["owner"] == "wu"
                            and affiliates[ident]["roster"]
                        )
            convoys = [
                dict(
                    id=r["id"],
                    source=r["source"],
                    target=r["target"],
                    cargo=r["cargo"]["grain"],
                    delivered=r["delivered"]["grain"],
                    status=r["status"],
                )
                for r in state["extension"]["logistics"]["convoys"]
                if r["original_target"] == "yulin"
            ]
            fields.append(
                dict(
                    case=case["name"],
                    turn=state["turn"],
                    grain=yulin["grain"],
                    personnel=affiliates,
                    inbound_and_returning=convoys,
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
