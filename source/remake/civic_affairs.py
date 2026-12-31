"""Optional civic trial. All records are plain campaign data, never planning caches."""

from collections import defaultdict

from . import (
    city_revenue,
    civil_staff,
    command_books,
    fiscal,
    officer_bonds,
    operations,
    payroll,
    winter_supply,
)

FIELD = "civic_affairs"
COUNTERS = (
    "borrowed",
    "repaid",
    "convoys",
    "sent_gold",
    "sent_grain",
    "refugees",
    "warnings",
    "averted",
    "revolts",
    "suppressed",
    "defections",
    "separate",
    "dismiss",
    "repudiate",
    "break_treaty",
    "promote",
    "mentor",  # Historical counter in older saves.
    *officer_bonds.COST,
)


RELIEF_COUNTERS = ("in_kind_cities", "in_kind_grain", "in_kind_credit")


LOCAL_COUNTERS = ("district_grants", "district_grain", "district_gold")


def _counters(version):
    return COUNTERS + (RELIEF_COUNTERS if version >= 2 else ()) + (LOCAL_COUNTERS if version >= 3 else ())


def configure(state, *, adaptive=False, local=False, budget=False):
    from .errors import GameError

    if not winter_supply.enabled(state) or not officer_bonds.graph(state):
        raise GameError("民政試行需啟用冬運保俸及家族人際關係。")
    version = 4 if budget else 3 if local else 2 if adaptive else 1
    state.extension[FIELD] = dict(
        version=version,
        loans={},
        warnings={},
        cooldown={},
        reviewed=-1,
        mobilized=-1,
        unrest=-1,
        counts=dict.fromkeys(_counters(version), 0),
    )


def validate(game, state):
    data = state.extension[FIELD]
    now = civil_staff.month_index(state)

    def valid(test):
        if not test:
            raise ValueError("Invalid civic affairs register")

    valid(winter_supply.enabled(state) and officer_bonds.graph(state))
    valid(
        type(data) is dict
        and set(data) - {"relief"}
        == {"version", "loans", "warnings", "cooldown", "reviewed", "mobilized", "unrest", "counts"}
        and ("relief" not in data or data["relief"] is True and data["version"] == 4)
    )
    valid(type(data["version"]) is int and data["version"] in (1, 2, 3, 4))
    for key in ("loans", "warnings", "cooldown", "counts"):
        valid(type(data[key]) is dict)
    for key in ("reviewed", "mobilized", "unrest"):
        valid(type(data[key]) is int and -1 <= data[key] <= now)
    valid(data["counts"].keys() | {"adopt"} == set(_counters(data["version"])))
    valid(all(type(n) is int and 0 <= n <= 10**12 for n in data["counts"].values()))
    valid(data["loans"].keys() <= state.cities.keys())
    valid(all(type(n) is int and 0 < n <= 10**8 for n in data["loans"].values()))
    valid(sum(data["loans"].values()) == data["counts"]["borrowed"] - data["counts"]["repaid"])
    for owner, warning in data["warnings"].items():
        valid(
            owner in game.catalog.factions
            and type(warning) is dict
            and set(warning) == {"city", "actor", "month"}
            and warning["city"] in state.cities
            and type(warning["actor"]) in (int, str)
            and warning["actor"] in state.officers
            and type(warning["month"]) is int
            and warning["month"] == now
        )
    for owner, month in data["cooldown"].items():
        valid(owner in game.catalog.factions and type(month) is int and 0 <= month <= now)


def bridge(state, accounts, payrolls):
    """Once under last_payroll_month, after regular clearing. Only lend the residual."""
    data = state.extension[FIELD]
    loans, counts = data["loans"], data["counts"]
    for key, due in payrolls.items():
        city = state.cities[key]
        if not operations.allowed(state, city, "payroll"):
            continue
        row = accounts[key]
        debt = loans.get(key, 0)
        gap = due["gold"] - city.gold - row["stipend"].get("gold", 0) - row["settlement"]["covered"]
        if gap <= 0:
            if debt and not row["hungry"] and not row["flow"]["due"]:
                keep = fiscal.floors(state, city, gold=due["gold"], due=due)[0]
                paid = min(debt, max(0, city.gold - keep))
                city.gold -= paid
                counts["repaid"] += paid
                if paid == debt:
                    del loans[key]
                else:
                    loans[key] = debt - paid
            continue
        # Local merchants advance against two months of actual tax receipts
        # and one trading allowance. Capture cannot reset the town's debt.
        tax = state.extension[city_revenue.FIELD]["cities"][key]["previous"].get("gold", 0)
        limit = min(3 * due["gold"], 2 * tax + 20 * city_revenue.capacity(state, key))
        loan = min(gap, max(0, limit - debt))
        if loan:
            loans[key] = debt + loan
            counts["borrowed"] += loan
            city.gold += loan  # consumed immediately by pay_city


def seasonal_pay(game, state, accounts, payrolls, consumption, groups):
    """Last resort for AI towns after actual cash, transfers and limited credit.

    Only extend an existing in-kind quote. pay_city is still the sole debit.
    The monthly caller has priced civilians, garrison and salary together and
    excluded hardship towns. No hypothetical harvest or inbound cargo counts.
    """
    from . import city_economy, facilities, strategic_granary

    if not 3 <= state.month <= 8:
        return
    # Isolated towns have no fallback treasury. Preserve their normal reserve.
    # Reuse this month's clearing districts, including current ownership and closures.
    linked = {key for group in groups if len(group) > 1 for key in group}
    danger = winter_supply.threatened(state)
    counts = state.extension[FIELD]["counts"]
    for key, monthly in consumption.items():
        if key not in linked:
            continue
        city, row, due = state.cities[key], accounts[key], payrolls[key]
        old = row["stipend"]
        covered = old.get("gold", 0)
        gap = due["gold"] - city.gold - row["settlement"]["covered"] - covered
        if (gap <= 0 or city.owner in ("neutral", state.player) or key in danger
                or row["flow"]["due"] or not operations.allowed(state, city, "payroll")):
            continue
        # Leave this payroll and at least two months of all mouths untouched.
        # As winter approaches increase the floor back to three months.
        keep = max(2 * monthly + due["grain"], (5 * monthly + 1) // 2 if state.month >= 7 else 0)
        spare = strategic_granary.available(state, city) - fiscal.commitments(state, city)[1] - keep
        if spare <= old.get("grain", 0):
            continue
        if old:
            batch, rate = old["batch"], old["rate"]
        else:
            town = city_economy.town_level(game, state, key)
            batch = facilities._rule(game, "trade_batch_grain")
            rate = facilities.market_rate(game, town, "sell", state.month, state=state, city=key)
        # Do not spend food on a partial payment that leaves arrears. Limit
        # extraordinary draws to one clerk's monthly pay. Current output is
        # a solvency check only, never a credit against future harvests.
        if gap > payroll.CLERK_GOLD or spare * rate < (covered + gap) * batch:
            continue
        total = covered + gap
        grain = (total * batch + rate - 1) // rate
        extra = grain - old.get("grain", 0)
        if city_economy.monthly_income(game, key, state)["grain"] < monthly + extra:
            continue
        row["stipend"] = dict(gold=total, grain=grain, batch=batch, rate=rate)
        counts["in_kind_cities"] += 1
        counts["in_kind_credit"] += gap
        counts["in_kind_grain"] += extra


def mobilize(game, state):
    """One actual escort per needy AI realm at month opening, before staff orders."""
    data = state.extension[FIELD]
    now = civil_staff.month_index(state)
    if state.day != 1 or data["mobilized"] == now:
        return
    data["mobilized"] = now
    from . import logistics, strategic_granary
    from .errors import GameError

    accounts = state.extension["taxation"]["cities"]
    danger = winter_supply.threatened(state)
    realms = defaultdict(list)
    for city in state.cities.values():
        if city.owner not in ("neutral", state.player) and city.id not in danger:
            realms[city.owner].append(city)
    for owner, cities in sorted(realms.items()):
        if len(cities) < 2 or not command_books.can_spend(state, owner, 2):
            continue
        needs, donors = [], {}
        for city in cities:
            key = city.id
            due = payroll.monthly_due(state, city)
            debt = data["loans"].get(key, 0)
            gold = 3 * due["gold"] + debt
            grain = 3 * due["grain"]
            lead = 2 if data["version"] == 4 else 1
            if city.gold < lead * due["gold"] + debt or city.grain < lead * due["grain"]:
                needs.append((-debt, city.gold - due["gold"], key, gold, grain))
            elif not debt and not accounts[key]["flow"]["due"] and not accounts[key]["hungry"]:
                keep, food = fiscal.floors(state, city, gold=100, grain=500, due=due)
                food += strategic_granary.reserve_grain(state, city)
                if city.gold > keep and city.grain > food:
                    donors[key] = (keep, food)
        if not donors:
            continue
        for _, _, key, gold, grain in sorted(needs):
            try:
                sent = logistics.dispatch_ai_supply(
                    game,
                    state,
                    state.cities[key],
                    gold,
                    grain,
                    max_turns=12,
                    require_return=True,
                    payroll_floors=donors,
                )
            except GameError:
                continue  # an otherwise priced journey may fail the final dispatch checks
            if sent:
                cargo = state.extension["logistics"]["convoys"][-1]["cargo"]
                counts = data["counts"]
                counts["convoys"] += 1
                counts["sent_gold"] += cargo["gold"]
                counts["sent_grain"] += cargo["grain"]
                break


def refuge_costs(state, homes, due):
    """One snapshot of incoming transfers and commitments per defeated garrison."""
    from . import strategic_granary

    for march in state.extension["travel"]["marches"]:
        key = march["target"]
        if march["kind"] == "transfer" and key in due and march["owner"] == state.cities[key].owner:
            for ident in march["officers"]:
                gold, grain = payroll.wage_pair(state.officers[ident])
                due[key]["gold"] += gold
                due[key]["grain"] += grain
    danger = winter_supply.threatened(state)
    loans = state.extension[FIELD]["loans"]
    result = {}
    for city in homes:
        gold, grain = fiscal.commitments(state, city)
        result[city.id] = (
            city.id in danger,
            city.gold - gold - loans.get(city.id, 0),
            strategic_granary.available(state, city) - grain,
        )
    return result
