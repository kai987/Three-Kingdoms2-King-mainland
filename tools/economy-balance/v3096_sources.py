"""Verify the neighbours' real policy floors and the dated in-flight and allied sources."""

import argparse
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
from common import to_json
from remake import (
    diplomacy,
    grain_dispatch,
    grain_relief,
    logistics,
    transport_capacity as cap,
)
from remake import transport_coordination as scheduler, winter_travel
from remake.campaign import digest
from v3081_observe import engine
from v3086_results import read
from v3096_inputs import SPEC
from v3096_offers import connected


def verify(root, out):
    audit = []
    for case in SPEC["fixed"]:
        d = root / "fixed" / case["name"]
        city = case["city"]
        g = engine(case["scenario"])
        g.load_save(read(d / "opening.json.gz"), 0)
        state = g.state
        opening = [
            dict(
                id=r["id"],
                owner=r["owner"],
                source=r["source"],
                target=r["target"],
                status=r["status"],
                delivered=r["delivery_done"],
                target_march=r["target_march"],
                grain=r["cargo"]["grain"],
                initial_grain=r["initial_cargo"]["grain"],
                departure=r["journeys"][0]["departure_turn"],
                eta=r["journeys"][-1]["arrival_turn"],
                path=r["journeys"][-1]["quote"]["path"],
            )
            for r in state.extension["logistics"]["convoys"]
            if r["target"] == city and not r["delivery_done"]
        ]
        refs = {r["turn"]: r["world"] for r in read(d / "normal/run.json")["worlds"]}
        phases = []
        aid = []
        seen = set()
        original = scheduler.run
        request = diplomacy._request_grain

        def capture(game, s, owner, phase):
            key = s.turn, phase
            if (
                s.turn <= case["miss"]
                and s.cities[city].owner == owner
                and key not in seen
            ):
                seen.add(key)
                plan = scheduler._routing_plan(game, s, owner)
                reserve = s.extension[scheduler.POOL]["features"].get("reserve", False)
                groups, blocked = grain_dispatch._donors(
                    game, s, plan, coordinated=True, reserve=reserve
                )
                neighbors = connected(game, s, city)
                for n in sorted(neighbors):
                    if n not in plan.budgets:
                        continue
                    c = s.cities[n]
                    b = plan.budgets[n]
                    policy = cap.ai_policy(
                        s,
                        owner,
                        s.extension["logistics"]["cities"][n]["policy"],
                        automatic=True,
                    )
                    floor = max(policy["reserve_grain"], b["minimum_export_floor"])
                    if b["threatened"] or not reserve or b["front"]:
                        floor = max(floor, b["safety_reserve"])
                    routes = logistics._safe_options(game, s, c, s.cities[city], policy)
                    back = logistics._safe_options(game, s, s.cities[city], c, policy)
                    phases.append(
                        dict(
                            turn=s.turn,
                            phase=phase,
                            source=n,
                            deliver_to=city,
                            stock=c.grain,
                            policy=policy,
                            floor=floor,
                            promises=b["reserved_grain"],
                            spare_before_round_trip=max(
                                0, c.grain - floor - b["reserved_grain"]
                            ),
                            roster=c.roster.officer_ids.copy(),
                            eligible_now=logistics._eligible(
                                game, s, c, automatic=True, capacity_checks=True
                            ),
                            selected=[
                                a[1]
                                for grp in groups.values()
                                for a in grp
                                if a[0] == n
                            ],
                            active_slots=cap.active_count(s, c),
                            dispatched_this_turn=cap.dispatch_count(s, n),
                            reason=blocked.get(n),
                            outbound=[
                                (m, r["path"], winter_travel.quote_days(game, s, r))
                                for m, r in routes
                            ],
                            homeward=[
                                (m, r["path"], winter_travel.quote_days(game, s, r))
                                for m, r in back
                            ],
                        )
                    )
            return original(game, s, owner, phase)

        def allied(game, s, owner, ally, target, amount):
            if target.id != city:
                return request(game, s, owner, ally, target, amount)
            stocks = {c.id: c.grain for c in s.cities.values() if c.owner == ally}
            result = request(game, s, owner, ally, target, amount)
            aid.append(
                dict(
                    turn=s.turn,
                    target=city,
                    owner=owner,
                    ally=ally,
                    requested=amount,
                    result=result,
                    debits={
                        k: old - s.cities[k].grain
                        for k, old in stocks.items()
                        if s.cities[k].grain != old
                    },
                )
            )
            return result

        with (
            patch.object(scheduler, "run", capture),
            patch.object(diplomacy, "_request_grain", allied),
        ):
            while g.state.turn <= case["end"]:
                g.command("observe_turn", {}, g.revision)
                assert digest(g.to_dict()) == refs[g.state.turn]
        audit.append(
            dict(
                case=case["name"],
                opening_convoys=opening,
                source_phases=phases,
                allied_aid=aid,
            )
        )
    to_json(out, audit)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    verify(a.root, a.out)
