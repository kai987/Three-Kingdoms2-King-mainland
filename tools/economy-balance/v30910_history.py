"""Restore both V3099 Chibi paths, collecting signed turns and individual physical meal receipts."""

import argparse, hashlib
from contextlib import ExitStack
from copy import deepcopy
from pathlib import Path
from common import ROOT, to_json
from remake import march_supply
from v3081_observe import engine
from v3086_results import read
from v308_pairs import write
from v3097_inputs import world
from v3099_run import Study

SPEC = read(ROOT / "docs/chibi-army-meals-v30910/protocol.json")
PARENT = "raw/208-10-939102"


def unit_identity(row):
    mission = row["mission"]
    return dict(
        id=row["id"],
        born=mission["departure_turn"],
        owner=row["owner"],
        home=row["source"],
        goal=mission["target"],
        mission=mission["kind"],
        people=list(row["officers"]),
        leg=len(row["history"]),
        segment_source=row["journey_source"],
        segment_target=row["target"],
    )


def detail(s, r):
    unit = next(
        (x for x in s.extension["travel"]["marches"] if x["id"] == r["unit_id"]), None
    )
    if unit is None:
        return dict(**deepcopy(r), identity=None)
    here = r["current_city"]
    return dict(
        **deepcopy(r),
        identity=unit_identity(unit),
        path=unit["quote"]["path"],
        city_owner=s.cities[here].owner if here in s.cities else None,
        last=march_supply.last_city(unit),
        next=march_supply.next_city(unit),
        troops=sum(s.officers[i].troops for i in unit["officers"]),
    )


def history(parent, root, arm):
    d = parent / PARENT / arm
    out = root / "history" / arm
    out.mkdir(parents=True, exist_ok=True)
    hashes = dict(
        l.split("  ", 1)[::-1] for l in (parent / "SHA256SUMS").read_text().splitlines()
    )
    for f in ("opening.json.gz", "run.json", "events.json.gz"):
        assert (
            hashlib.sha256((d / f).read_bytes()).hexdigest()
            == hashes[f"{PARENT}/{arm}/{f}"]
        )
    ref = read(d / "run.json")
    g = engine(SPEC["scenario"])
    g.load_save(read(d / "opening.json.gz"), 0)
    m = Study(g, arm, False, "wudu")
    event = m.event
    days = []

    def record(kind, r):
        if (
            kind == "unit_meal_settled"
            and r["unit_kind"] == "march"
            and r["owner"] == SPEC["owner"]
            and r["event_turn"] >= 26
        ):
            days.append(detail(m.live, r))
        return event(kind, r)

    m.event = record
    history = []
    with ExitStack() as st:
        m.install(st)
        for turn in range(1, 81):
            if (
                turn in (17, 18, 28, 30, 34, 36)
                or 38 <= turn <= 57
                or turn in (60, 65, 70, 75, 80)
            ):
                write(out / f"turn-{turn}.json.gz", g.export_save(compact=True))
            g.command("observe_turn", {}, g.revision)
            w = world(g)
            assert w == ref["worlds"][turn - 1], (arm, turn)
            history.append(w)
    write(out / "days.json.gz", days)
    write(out / "events.json.gz", m.events)
    to_json(out / "run.json", dict(worlds=history, actions=m.acted))
    import json

    assert json.loads(json.dumps(m.acted)) == ref["actions"]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("parent", type=Path)
    p.add_argument("root", type=Path)
    p.add_argument("arm", choices=("control", "adjacent"))
    a = p.parse_args()
    history(a.parent, a.root, a.arm)
