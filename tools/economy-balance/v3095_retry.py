"""Check all development phases between the deferred Cangwu order and its actual retry."""

import argparse
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
from common import to_json
from remake import command_books, facilities, city_development as dev
from remake.campaign import digest
from v3081_observe import engine
from v3086_results import read
from v3095_run import Audit


def audit(root, out):
    base = root / "fixed/experiment"
    g = engine("208-10")
    g.load_save(read(base / "opening.json.gz"), 0)
    a = Audit(g, base, "defer", ("cangwu", 92), None, False)
    refs = {r["turn"]: r["world"] for r in read(base / "defer/run.json")["worlds"]}
    phases = []
    with ExitStack() as stack:
        a.install(stack)
        original = dev.auto_turn

        def phase(game, state, owner, *, shortages=None):
            if owner == state.cities["cangwu"].owner:
                phases.append(
                    dict(
                        turn=state.turn,
                        books_left=command_books.remaining(state, owner),
                        ready=facilities._ready(state, owner),
                        gold=state.cities["cangwu"].gold,
                        in_shortages="cangwu" in (shortages or {}),
                        already_processed=state.extension["city_development"][
                            "auto_turns"
                        ].get(owner)
                        == state.turn,
                    )
                )
            return original(game, state, owner, shortages=shortages)

        stack.enter_context(patch.object(dev, "auto_turn", phase))
        while g.state.turn <= 96:
            g.command("observe_turn", {}, g.revision)
            assert digest(g.to_dict()) == refs[g.state.turn]
    to_json(
        out,
        dict(
            phases=phases,
            retries=a.ai.opportunities,
            decisions=[q for q in a.ai.decisions if q["city"] == "cangwu"],
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    audit(a.root, a.out)
