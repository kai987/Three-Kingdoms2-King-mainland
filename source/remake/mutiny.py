"""Personal mutinies. Never create units, conjure factions or reroll a warning."""

from . import (
    battle_command,
    civil_staff,
    historical_campaigns,
    officer_bonds,
    officer_relations,
    operations,
    payroll,
    succession,
    winter_supply,
)
from .officers import recruitment_loyalty


def risk(state, city, actor, leader, shortages):
    officer = state.officers[actor]
    if (
        not officer.alive
        or not officer.health
        or officer.faction_id != city.owner
        or officer.loyalty > 35
        or officer.troops < 100
        or actor == leader
    ):
        return 0
    row = shortages.get(str(actor), {})
    arrears = row.get("turns", 0) if row.get("owner") == city.owner else 0
    bond = officer_bonds.score(state, actor, leader)
    if bond >= 75 or (officer.loyalty > 20 and arrears < 5 and bond >= 35):
        return 0
    governor = battle_command.governor(state, city.id) == actor
    return min(70, max(0, 28 - officer.loyalty + min(20, arrears * 2) + (50 - bond) // 2 + 5 * governor))


def _event(game, state, city, actor, outcome, other=None):
    officer = state.officers[actor]
    game._emit_event(
        state,
        "officer_unrest",
        person_ids=[officer.person_id],
        city_ids=[city.id] + ([other.id] if other else []),
        factions=[city.owner] + ([other.owner] if other else []),
        details=dict(outcome=outcome, loyalty=officer.loyalty, troops=officer.troops),
        audience="world",
    )


def _resolve(game, state, city, actor, absent, danger):
    from . import domestic

    officer = state.officers[actor]
    strength = officer.troops
    loyal = city.reserves + sum(
        state.officers[k].troops for k in city.roster.officer_ids if k != actor and k not in absent
    )
    # A local armed rising can break out to an accessible foreign garrison.
    # Otherwise the mutineers are disarmed locally and their commander goes free.
    receivers = []
    if strength * 2 > loyal:
        for k in game._neighbors(city.id, state):
            dest = state.cities.get(k)
            if (
                not dest
                or k in danger
                or dest.owner in ("neutral", city.owner)
                or historical_campaigns.attack_blocked(state, city.owner, dest.owner)
                or dest.owner not in state.extension["leaders"]
                or game._city_occupancy(state, dest) >= game.catalog.rules.city_officer_capacity
            ):
                continue
            lord = state.extension["leaders"][dest.owner]
            if lord in state.officers and state.officers[lord].alive:
                receivers.append((-officer_bonds.score(state, actor, lord), len(dest.roster.officer_ids), k))
    dest = state.cities[min(receivers)[2]] if receivers else None
    _event(game, state, city, actor, "defected" if dest else "suppressed", dest)
    counts = state.extension["civic_affairs"]["counts"]
    counts["revolts"] += 1
    city.roster.officer_ids.remove(actor)
    state.extension["officer_actions"][str(actor)] = state.turn
    if dest:
        leader = state.extension["leaders"][dest.owner]
        officer_bonds.allegiance(state, leader, actor, city.owner)
        officer.faction_id = dest.owner
        officer.loyalty = recruitment_loyalty(state.officers[leader].profile.virtue, officer.loyalty)
        dest.roster.officer_ids.append(actor)
        officer_relations.apply(game, state, actor)
        counts["defections"] += 1
    else:
        officer_bonds.change(state, state.extension["leaders"][city.owner], actor, -20, "betray")
        domestic.add_reserves(game, state, city, strength, morale_value=domestic.morale(state, city.id))
        officer.faction_id = None
        officer.loyalty = officer.troops = 0
        state.extension["free_locations"][str(actor)] = city.id
        counts["suppressed"] += 1


def review(game, state):
    """At the month boundary, before payroll refresh and roster reconciliation."""
    data = state.extension["civic_affairs"]
    now = civil_staff.month_index(state)
    if data["unrest"] == now:
        return
    data["unrest"] = now
    absent = game._march_ids(state)
    leaders = state.extension["leaders"]
    danger = winter_supply.threatened(state)
    if state.battle:
        danger.update((state.battle["source"], state.battle["target"]))
    council = state.extension.get("strategy_council", {})
    absent.update(r["captain"] for r in council.get("fleets", {}).values())
    absent.update(r["leader"] for r in council.get("districts", {}).values())
    shortages = state.extension.get(payroll.FIELD, {}).get("shortfalls", {})
    candidates = {}
    for city in state.cities.values():
        owner = city.owner
        leader = leaders.get(owner)
        if (
            leader is None
            or city.id in danger
            or now - data["cooldown"].get(owner, 0) < 24
            or owner in state.extension["pending_succession"]
        ):
            continue
        for actor in city.roster.officer_ids:
            if actor in absent or not operations.command_id(state, actor):
                continue
            score = risk(state, city, actor, leader, shortages)
            if score:
                candidates.setdefault(owner, {})[actor] = (score, city.id)
    prior = data["warnings"]
    data["warnings"] = {}
    for owner in sorted(candidates.keys() | prior.keys()):
        choices = candidates.get(owner, {})
        if choices:
            for key in succession.ruler_relatives(state, leaders[owner], list(choices)):
                choices.pop(key, None)
        if owner in prior:
            warning = prior[owner]
            actor = warning["actor"]
            city = state.cities[warning["city"]]
            if actor in choices and choices[actor][1] == city.id and warning["month"] == now - 1:
                _resolve(game, state, city, actor, absent, danger)
                data["cooldown"][owner] = now
            else:
                data["counts"]["averted"] += 1
                if city.owner == owner and actor in state.officers:
                    _event(game, state, city, actor, "averted")
            continue
        if choices:
            actor = max(choices, key=lambda k: (choices[k][0], str(k)))
            score, key = choices[actor]
            if civil_staff._seed(f"unrest:{state.seed}:{owner}:{actor}:{now}") % 100 < score:
                data["warnings"][owner] = dict(city=key, actor=actor, month=now)
                data["counts"]["warnings"] += 1
                _event(game, state, state.cities[key], actor, "warning")
