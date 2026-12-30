"""Quote grain already in neighbouring official granaries via the normal reserve and launch path."""

from remake import granary_planning, strategic_granary, transport_candidates
from remake import transport_coordination as scheduler
from remake.transport_allocation import order
from remake.transport_demands import Demand
from v3096_offers import connected


def additional(game, state, plan, key, gaps, books):
    if not gaps or books < 1 or not strategic_granary.enabled(state, "proactive"):
        return [], {}
    near = connected(game, state, key) & plan.budgets.keys()
    network = granary_planning.Network(game, state, plan.owner, plan, automatic=True)
    rows = network.collect(
        [key], sources=near, urgent_targets={key}, include_return=True
    ).get(key, [])
    op = transport_candidates.Pass(
        game,
        state,
        plan.owner,
        efficient=True,
        features=state.extension[scheduler.POOL]["features"],
    )
    options = []
    for row in rows:
        trip = op.trip(row["route"], row["return_quote"], [row["escort"]], strict=True)
        if not trip:
            continue
        for ahead, miss in gaps:
            deadline = (state.turn - 1 + ahead) * 10
            if op._arrival(trip[2]) >= deadline:
                continue
            d = Demand(
                plan.owner,
                "city",
                key,
                2,
                deadline,
                miss,
                miss,
                installments=((deadline, miss),),
                channels=("granary",),
            )
            q = op._granary_quote(network, row, d, trip)
            if q:
                c = op._market_route(
                    d,
                    q,
                    trip,
                    channel="granary",
                    mode=q["mode"],
                    cargo=q["load"],
                    rations=q["rations"],
                    books=transport_candidates.BOOK,
                    officer=q["escort"],
                )
                if c and c.conservative_net > 0:
                    options.append(op._followup_quote(c, row["route"]))
                    break
    return sorted(options, key=lambda c: order(c, efficient=True)), dict(
        network.rejected[key]
    )
