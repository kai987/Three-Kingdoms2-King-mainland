"""At each proposed payment replay its control, authenticate the exact quote and audit prior military commitments."""

import argparse
from contextlib import ExitStack
from pathlib import Path
from common import to_json
from remake import command_books
from v3081_observe import engine
from v3086_results import read
from v3097_inputs import world
from v3098_run import Front


class Proof(Front):
    def pay(self, state, c, at):
        pending = [
            r
            for r in state.extension["ai_strategy"]
            .get(c.demand.owner, {})
            .get("orders", ())
            if r["march_id"] is None and r["departure_turn"] >= state.turn
        ]
        protected = {i for r in pending for i in r["officers"]}
        self.record = dict(
            turn=state.turn,
            world=at["world"],
            owner=c.demand.owner,
            channel=c.channel,
            source=c.source,
            target=c.target,
            escorts=list(c.escorts),
            load=c.load,
            gold=c.gold,
            books=c.command_books,
            reserved_books=at["committed_sortie_books"],
            available_books=command_books.remaining(state, c.demand.owner),
            source_stock=state.cities[c.source].grain,
            source_gold=state.cities[c.source].gold,
            assigned_officers=list(sorted(protected, key=str)),
            conflicts=list(set(c.escorts) & protected),
            approved=[
                {
                    k: r.get(k)
                    for k in ("officers", "source", "target", "departure_turn")
                }
                for r in pending
            ],
            underway=[
                dict(
                    id=r["id"],
                    owner=r["owner"],
                    kind=r["kind"],
                    people=r["officers"],
                    source=r["source"],
                    target=r["mission"]["target"],
                    born=r["mission"]["departure_turn"],
                )
                for r in state.extension["travel"]["marches"]
                if r["owner"] == c.demand.owner
            ],
        )
        self.acted.append(self.record)
        return False


def proof(root, folder, output):
    run = read(folder / "run.json")
    actions = run["interventions"]
    if not actions:
        return
    (x,) = actions
    is_fixed = folder.parent.name.startswith("fixed")
    mode = run["mode"]
    label = folder.name.split("-")
    earliest = int(label[-1]) if label[-1].isdigit() else 1
    g = engine(run["scenario"])
    control = read(folder.parent / "control/run.json")
    source = (
        root / "prefix" / run["lane"] / "turn-151.json.gz"
        if is_fixed
        else folder / "opening.json.gz"
    )
    g.load_save(read(source), 0)
    m = Proof(g, mode, is_fixed, earliest, folder.name.endswith("-front"))
    with ExitStack() as st:
        m.install(st)
        while g.state.turn <= x["turn"]:
            g.command("observe_turn", {}, g.revision)
            assert (
                world(g) == control["worlds"][g.state.turn - 1 - run["opening"]["turn"]]
            )
    r = m.record
    assert (
        not r["conflicts"] and r["books"] <= r["available_books"] - r["reserved_books"]
    )
    assert all(
        r[k] == x[k]
        for k in ("turn", "source", "target", "world", "channel", "load", "escorts")
    )
    to_json(output, r)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "arm", "output"):
        p.add_argument(key, type=Path)
    a = p.parse_args()
    proof(a.root, a.arm, a.output)
