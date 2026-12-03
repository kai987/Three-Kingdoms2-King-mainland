"""Seal the exact post-accession decision state and verify its normal turn-boundary save continuation."""

import argparse
from contextlib import ExitStack
from pathlib import Path
from common import to_json
from remake.campaign import digest, verified_save_content
from v3081_observe import engine
from v3086_results import read
from v308_pairs import write
from v3097_inputs import world
from v3099_run import Study


def seal(root):
    d = root / "fixed-local-front"
    key = (39, "personnel", "after")
    expected = []
    for arm in ("control", "local", "adjacent"):
        rows = read(d / arm / "offers.json.gz")
        (q,) = [r for r in rows if (r["turn"], r["phase"], r["side"]) == key]
        expected.append((q["world"], q["rng"]))
    assert expected[0] == expected[1] == expected[2]
    g = engine("227-02")
    g.load_save(read(d / "control/turn-39.json.gz"), 0)
    m = Study(g, "control", True, "wudu")
    original = m.offer
    captured = []

    def at(s, city, phase, side, active):
        if (s.turn, phase, side) == key and city == "wudu":
            snap = g.to_dict(s)
            assert (
                903 in s.cities[city].roster.officer_ids
                and s.officers[903].faction_id == "wei"
            )
            assert (digest(snap), [s.rng.state, s.rng.draws]) == expected[0]
            captured.append(digest(snap))
            write(root / "post-accession-state.json.gz", snap)
        return original(s, city, phase, side, active)

    m.offer = at
    with ExitStack() as stack:
        m.install(stack)
        g.command("observe_turn", {}, g.revision)
    after = world(g)
    archive = verified_save_content(read(d / "control/turn-40.json.gz"))["state"]
    assert len(captured) == 1 and after["world"] == digest(archive)
    assert all(
        read(d / name / "run.json")["opening"] == after
        for name in ("control-reload", "local-reload", "adjacent-reload")
    )
    to_json(
        root / "anchor.json",
        dict(
            in_command_world=captured[0],
            rng=expected[0][1],
            resume_turn=after,
            arms=["control", "local", "adjacent"],
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    seal(p.parse_args().root)
