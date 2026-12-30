"""Optional additional sale experiment. Only used by the isolated relief arm."""

from collections import defaultdict

from remake import (
    civic_affairs,
    command_books,
    officer_bonds,
    payroll,
    treasures,
    winter_supply,
)


def install(sales):
    mobilize = civic_affairs.mobilize

    def after_convoys(game, state):
        data = state.extension[civic_affairs.FIELD]
        previous = data["mobilized"]
        mobilize(game, state)
        if data["mobilized"] == previous:
            return
        arrears = state.extension.get(payroll.FIELD, {}).get("shortfalls", {})
        if not arrears:
            return
        danger = winter_supply.threatened(state)
        realms = defaultdict(list)
        for city in state.cities.values():
            if city.owner not in ("neutral", state.player) and city.id not in danger:
                realms[city.owner].append(city)
        _sell_for_payroll(game, state, realms, arrears, sales)

    civic_affairs.mobilize = after_convoys


def _sell_for_payroll(game, state, realms, arrears, sales):
    """Pay for local relief. No sale solely because a treasury has a low balance."""
    from remake import logistics

    affected = {k: row["owner"] for k, row in arrears.items() if row["gold_paid"] < row["gold"]}
    if not affected:
        return
    away = game._march_ids(state) | treasures._battle_ids(state)
    for owner in sorted(set(affected.values()) & realms.keys()):
        if not command_books.can_spend(state, owner, 2) or not treasures._ready(state, owner):
            continue
        candidates = []
        for city in realms[owner]:
            if not any(affected.get(str(k)) == owner for k in city.roster.officer_ids):
                continue
            if not treasures.count(state, city.id):
                continue
            due = payroll.monthly_due(state, city)
            gap, _ = logistics.supply_shortages(state, city, due["gold"], 0)
            if not gap:
                continue
            eligible = officer_bonds._residents(game, state, city, away)
            if eligible:
                actor = min(eligible, key=lambda k: (state.officers[k].troops, str(k)))
                candidates.append((-gap, city.id, actor))
        if candidates:
            _, key, actor = min(candidates)
            result = treasures.sell(game, state, dict(city=key, actor=actor, amount=1), owner)
            sales.append([state.turn, owner, key, result["gold"]])
