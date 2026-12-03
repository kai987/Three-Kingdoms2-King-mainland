"""Price two consecutive city settlements using only information visible at the loading node."""

from remake import (
    city_economy,
    granary_demand,
    logistics,
    payroll,
    transshipment,
    transport_infrastructure as wharf,
)
from v3093_quote import quote as ordinary_quote


def receipts(game, state, city):
    """City unloading follows its same-boundary meal. Physically funded wharf delivery precedes it."""
    rows = []
    intermediate = {
        batch["convoy"]
        for plan in transshipment._plans(state).values()
        for batch in plan["batches"]
        if batch["target"] != plan["target"]
    }
    for unit in state.extension.get("logistics", {}).get("convoys", ()):
        if (
            unit["target"] != city.id
            or unit["owner"] != city.owner
            or unit["delivery_done"]
            or not unit["cargo"]["grain"]
        ):
            continue
        trip = unit["journeys"][-1]
        projected = logistics.planning_inbound(game, unit, state)
        fact = granary_demand.inbound(game, state, unit, projected)
        reason = fact["status"]
        if (
            unit["target_march"] is not None
            or "convoy_relief" in unit
            or unit["id"] in intermediate
        ):
            reason = "committed_elsewhere"
        elif any(leg.get("hazard") for leg in trip["quote"]["routes"]):
            reason = "route_hazard"
        elif logistics._receiving_blocker(game, state, unit, city, returning=False):
            reason = "receiving_limit"
        # Arrival at the end of installment 1 cannot fund installment 1.
        period = fact["eta"] + 1
        rows.append(
            dict(
                channel="convoy",
                id=unit["id"],
                period=period,
                net=fact["net"],
                credit=fact["net"] if reason == "reliable" and period <= 2 else 0,
                reason=reason,
            )
        )
    if state.extension.get(wharf.FIELD) == wharf.COORDINATED_VERSION:
        jobs = [
            r
            for r in wharf.jobs(state)
            if r["owner"] == city.owner
            and r["target"] == city.id
            and not r["returning"]
            and r["arrival"] is None
        ]
        # Aggregated mixed chains cannot be assigned to a single settled receipt.
        if len(jobs) == 1 and len(jobs[0]["paid"]) == 3:
            for period, net in (
                wharf.planned_receipts(game, state, city.owner, 2)
                .get(city.id, {})
                .items()
            ):
                rows.append(
                    dict(
                        channel="wharf",
                        id=jobs[0]["id"],
                        period=period,
                        net=net,
                        credit=net,
                        reason="funded",
                    )
                )
    return rows


def protected_floor(meals, inflows):
    """Minimum present stock that pays every prefix, even when a later receipt is large."""
    balance = minimum = 0
    for index, meal in enumerate(meals, 1):
        balance += meal["due"] - sum(
            r["credit"] for r in inflows if r["period"] == index
        )
        minimum = max(minimum, balance)
    return minimum


def ledger(game, state, city):
    development = state.extension["city_development"]["cities"][city.id]
    population = development["population"]
    absent = city_economy.absent_troops(game, state)
    present = {
        i
        for i in city.roster.officer_ids
        if i not in absent and state.officers[i].alive
    }
    residents = city_economy.civilian_grain(
        population, city_economy.town_level(game, state, city.id), state=state
    )
    troops = sum(state.officers[i].troops for i in present)
    moves = state.extension["travel"]["marches"]
    reserve = city.reserves
    year, month = state.year, state.month
    meals = []
    for index in (1, 2):
        installment = ((state.day - 1) // 10 + index - 1) % 3 + 1
        wage = income = 0
        if installment == 3:
            year, month = year + (month == 12), month % 12 + 1
            forecast = city_economy.monthly_income(
                game, city.id, state, date=(year, month)
            )
            reserve += forecast["reserves"]
            income = forecast["grain"]
            wage = payroll.monthly_due(state, city)["grain"]
        # At this point the next city meal precedes ordinary arrival handling.
        # Include existing returning/transfer orders due before the later bill.
        arriving = {
            i
            for u in moves
            if u["owner"] == city.owner
            and u["target"] == city.id
            and (u["status"] == "returning" or u["kind"] == "transfer")
            and u["arrival_turn"] < state.turn + index
            for i in u["officers"]
            if i not in present and state.officers[i].alive
        }
        reinforcement = sum(state.officers[i].troops for i in arriving)
        military = city_economy.garrison_grain_cost(
            game.catalog.data, city.id, year, month, troops + reinforcement, reserve
        )
        food = city_economy.turn_rations(residents + military, installment)
        meals.append(
            dict(
                tick=(state.turn - 1 + index) * 10,
                installment=installment,
                population=population,
                stationed=troops,
                incoming=reinforcement,
                reserves=reserve,
                food=food,
                wages=wage,
                due=food + wage,
                projected_harvest=income,
            )
        )
    # Unposted harvest, spot purchases and discretionary military orders are not cash on hand.
    inflows = receipts(game, state, city)
    return dict(meals=meals, receipts=inflows, required=protected_floor(meals, inflows))


def price(game, state, unit, here, role, pivot, weight, *, two):
    offer = ordinary_quote(game, state, unit, here, role, pivot, weight)
    store = offer["store"]
    budget = ledger(game, state, state.cities[here])
    offer["two_meals"] = budget
    floor = max(store["meal"], budget["required"])
    store["one_meal_free"] = store["above_promises"]
    outstanding = store["other_staging"] + store["other_contracts"]
    store["two_meal_free"] = max(
        0, store["stock"] - floor - outstanding - store["own_claim"]
    )
    if two:
        store["above_promises"] = store["two_meal_free"]
        store["normal_entitlement"] = max(
            0, min(store["own_claim"], store["stock"] - floor - outstanding)
        )
        if offer["amount"]:
            offer["amount"] = min(offer["amount"], store["above_promises"])
            if not offer["amount"]:
                offer["reason"] = "two_meal_floor"
    return offer
