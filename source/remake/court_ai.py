"""AI household and friendship orders. No player commands or campaign RNG draws."""

from collections import defaultdict
from itertools import combinations

from . import (
    battle_command,
    civil_staff,
    command_books,
    diplomacy,
    fiscal,
    historical_campaigns,
    payroll,
    treasures,
    winter_supply,
)
from . import households as h
from . import officer_bonds as bonds


def cooling(state, now):
    """Also cover manually ended marriages when an observer switches seats."""
    people, former, courts = set(), defaultdict(set), set()
    for row in state.extension[h.FIELD]["couples"]:
        end = row.get("ended")
        if not end:
            continue
        a, b = row["parents"]
        age = now - end["month"]
        if age < 24:
            people.update((a, b))
            courts.add(end["owner"])
        if age < 60:
            former[a].add(b)
            former[b].add(a)
    return people, former, courts


def decision(state, row, offers, status, now, owner):
    """Protect new unions, pregnancies, and stable political connections."""
    if "due" in row:
        return
    bond = bonds.score(state, *row["parents"])
    age = now - row.get("promoted", row["start"])
    if "promote" in offers and age >= 12 and bond >= (80 if status == 8 else 72):
        return "promote"
    if age < 36:
        return
    if "break_treaty" in offers:
        other = offers["break_treaty"]["other"]
        if not other or other == owner or historical_campaigns.allied(state, owner, other):
            return
        if diplomacy.effective_relation(state, owner, other) < 30 and bond <= 30:
            return "break_treaty"
    elif "dismiss" in offers and bond <= 28:
        return "dismiss"
    elif "repudiate" in offers and status >= 2 and bond <= 12:
        return "repudiate"
    elif "separate" in offers and bond <= (20 if status >= 2 else 30):
        return "separate"


def _change(game, state, now, owners, danger, cooldown, courts):
    rows = state.extension[h.FIELD]["couples"]
    if not rows or not owners:
        return set()
    index = h._household_index(state)
    _, locations, _ = index
    leaders = set(state.extension["leaders"].values())
    officers = {battle_command.governor(state, k) for k in state.cities}
    for post in state.extension["domestic"]["factions"].values():
        officers.update((post["civil"], post["military"]))
    done = set()
    for i, row in enumerate(rows):
        a, b = row["parents"]
        # Either court may dissolve a diplomatic match. The husband's court
        # has precedence when both can review the same union this month.
        city = next(
            (
                c
                for c in (locations.get(a), locations.get(b))
                if c
                and c.owner in owners
                and c.owner not in done
                and c.owner not in courts
                and c.id not in danger
            ),
            None,
        )
        if not city:
            continue
        owner = city.owner
        if (
            owner in done
            or owner in courts
            or a in cooldown
            or b in cooldown
            or now - row["start"] < 12
            or not h._active(state, row)
        ):
            continue
        offers = h._changes(state, row, index, owner=owner)
        op = decision(state, row, offers, h._capacity(state, a, leaders, officers), now, owner)
        if not op:
            continue
        gold, grain = fiscal.floors(state, city, gold=offers[op]["gold"])
        if city.gold < gold or city.grain < grain:
            continue
        h._change(state, city, dict(action="family_change", city=city.id, pair=i, op=op), ai_index=index)
        state.extension["civic_affairs"]["counts"][op] += 1
        done.add(owner)
        cooldown.update((a, b))
        game._emit_event(
            state,
            "court_decision",
            city_ids=[city.id],
            factions=[owner] + ([offers[op]["other"]] if offers[op].get("other") else []),
            person_ids=[state.officers[k].person_id for k in (a, b) if k in state.officers],
            details=dict(op=op, bond=bonds.score(state, a, b)),
            audience="world",
        )
    return done


def _friends(game, state, eligible, danger):
    if not eligible:
        return
    data = bonds.graph(state)
    absent = game._march_ids(state)
    married = bonds._married(state)
    students = {e["b"] for e in data["edges"].values() if e["kind"] == "mentor" and h._alive(state, e["a"])}
    best = {}
    for city in state.cities.values():
        owner = city.owner
        if owner not in eligible or city.id in danger or len(city.roster.officer_ids) < 2:
            continue
        gold, grain = fiscal.floors(state, city, gold=150, grain=500)
        if city.gold < gold or city.grain < grain:
            continue
        ready = bonds._residents(game, state, city, absent)
        stock = treasures.count(state, city.id)
        # Bound work at capitols. A different part of the roster is reviewed each year.
        if len(ready) > 16:
            start = (state.year * 13) % len(ready)
            ready = (ready[start:] + ready[:start])[:16]
        ages = {k: civil_staff.person_age(game, state, k, civil_staff.month_index(state)) for k in ready}
        for a, b in combinations(ready, 2):
            edge = bonds.pair(a, b)
            score = bonds.score(state, a, b)
            first, second = state.officers[a], state.officers[b]
            if first.profile.intellect < second.profile.intellect:
                first, second, a, b = second, first, b, a
            peer = edge not in married and data["edges"].get(edge, {}).get("kind", "peer") == "peer"
            if stock >= 2 and min(first.loyalty, second.loyalty) < 65 and score < 65:
                if first.loyalty < second.loyalty:
                    a, b = b, a
                op, rank = "gift", 0
            elif peer and score >= 65:
                op, rank = "sworn", 1
            elif (
                peer
                and score >= 50
                and b not in students
                and first.profile.intellect >= second.profile.intellect + 10
                and ages[a]
                and ages[b]
                and ages[a] >= ages[b] + 5
            ):
                op, rank = "mentor", 2
            elif score < 65:
                op, rank = "visit", 3
            else:
                continue
            cost = bonds.COST[op]
            order = (rank, -score if op == "sworn" else score, city.id, edge)
            if city.gold - gold >= cost and (owner not in best or order < best[owner][0]):
                best[owner] = (order, city, a, b, op)
    for owner in sorted(best):
        _, city, a, b, op = best[owner]
        bonds.order(game, state, city, dict(action="bond_action", city=city.id, first=a, second=b, op=op))
        state.extension["civic_affairs"]["counts"][op] += 1


def review(game, state):
    data = state.extension["civic_affairs"]
    now = civil_staff.month_index(state)
    if data["reviewed"] == now:
        return None
    data["reviewed"] = now
    cooldown, former, courts = cooling(state, now)
    excluded = {r["owner"] for r in state.extension.get(payroll.FIELD, {}).get("shortfalls", {}).values()}
    excluded.update(state.cities[k].owner for k in data["loans"])
    owners = {c.owner for c in state.cities.values() if c.owner not in ("neutral", state.player)}
    due = {
        o
        for o in owners - excluded
        if command_books.can_spend(state, o, 2)
        and (civil_staff._seed(f"wedding:{state.seed}:{o}") + 6) % 12 + 1 == state.month
    }
    danger = winter_supply.threatened(state)
    changed = _change(game, state, now, due, danger, cooldown, courts)
    _friends(game, state, due - changed, danger)
    return due | excluded, cooldown, former
