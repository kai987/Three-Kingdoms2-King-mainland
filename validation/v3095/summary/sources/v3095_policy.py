"""Offline intervention at the existing AI population-order decision, before either seeded draw."""

import inspect
from remake import (
    city_development as dev,
    city_economy as food,
    command_books,
    facilities,
    faction_economy,
    grain_market,
    strategic_granary,
)
from remake.campaign import digest
from v3094_budget import ledger


def crossover(available, before, after):
    return before <= available < after


def quote(game, state, city, actor):
    town = food.town_level(game, state, city.id)
    if actor is None:
        gain = min(
            dev.POPULATION_UNIT,
            dev.LIMITS["population"] - dev._row(game, state, city.id)["population"],
        )
        low, high, cost = gain, gain, 0
    else:
        offer = dev.quote(game, state, city.id, actor, "develop_population", city.owner)
        low, high, cost = offer["gain_min"], offer["gain_max"], offer["gold_max"]
    budget = ledger(game, state, city)
    bill = budget["meals"][0]
    pop = bill["population"]
    military = food.garrison_grain_cost(
        game.catalog.data,
        city.id,
        state.year + (state.month == 12 and bill["installment"] == 3),
        state.month % 12 + 1 if bill["installment"] == 3 else state.month,
        bill["stationed"] + bill["incoming"],
        bill["reserves"],
    )

    def due(extra):
        return food.turn_rations(
            military + food.civilian_grain(pop + extra, town, state=state),
            bill["installment"],
        )

    current, minimum, maximum = due(0), due(low), due(high)
    holds = faction_economy.pending(
        state, city.owner, granary=strategic_granary.enabled(state)
    ).amount(city.id)
    arrivals = sum(r["credit"] for r in budget["receipts"] if r["period"] == 1)
    free = city.grain - holds - bill["wages"] + arrivals
    return dict(
        population=pop,
        gain_min=low,
        gain_max=high,
        gold_bound=cost,
        town=town,
        pre_due=current,
        low_due=minimum,
        high_due=maximum,
        stock=city.grain,
        held=holds,
        wages=bill["wages"],
        imminent_receipts=arrivals,
        projected_unposted_income=bill["projected_harvest"],
        available=free,
        risk=crossover(free, current, maximum),
        gold=city.gold,
        books=command_books.remaining(state, city.owner),
    )


def purchase(game, state, city, actor, q):
    market = facilities._trade_quote(game, state, city, q["town"], "buy")
    deficit = max(0, q["high_due"] - q["available"])
    lots = (deficit + market["batch_grain"] - 1) // market["batch_grain"]
    buyer = actor
    if buyer is None:
        buyer = next(
            (
                i
                for i in city.roster.officer_ids
                if facilities._resident(
                    game, state, city, i, working=True, healthy=True
                )
            ),
            None,
        )
    required_books = command_books.cost("trade_grain") + command_books.cost(
        "organize_city" if actor is None else "develop_population"
    )
    gold = lots * market["rate"]
    floor = dev._rules(game)["ai_gold_floor"] if actor is not None else 0
    holds = faction_economy.pending(
        state, city.owner, granary=strategic_granary.enabled(state)
    ).amount(city.id, "gold")
    reasons = []
    if q["books"] < required_books:
        reasons.append("command_books")
    if lots > market["max_batches"]:
        reasons.append(market.get("limiting_reason", "market_limit"))
    if city.gold - gold < q["gold_bound"] + floor + holds:
        reasons.append("gold_after_protecting_development")
    if buyer is None:
        reasons.append("market_officer")
    return dict(
        buyer=buyer,
        batches=lots,
        grain=lots * market["batch_grain"],
        gold=gold,
        rate=market["rate"],
        market_stock=grain_market.available(state, city.id, "buy"),
        book_cost=required_books,
        gold_floor=floor,
        held_gold=holds,
        blocking=reasons,
    )


def instrument(controller):
    # Keep the published chooser, ranking, eligibility, development and RNG implementation.
    # All additions live here, in the validation process. Stop if the integration points move.
    src = inspect.getsource(dev.auto_turn)

    def replace(old, new):
        nonlocal src
        if src.count(old) != 1:
            raise RuntimeError(
                "Population replay integration no longer matches the game: " + old
            )
        src = src.replace(old, new)

    replace(
        "    def rank(key, field):",
        "    blocked = set()\n    controller.opportunity(game,state,owner,developers,urgent,shortages)\n\n    def rank(key, field):",
    )
    replace(
        "return priority, local + faction",
        "return controller.rank(owner,key,field,state.turn), priority, local + faction",
    )
    replace(
        "or key not in shortages))",
        "or (key not in shortages and key not in blocked)))",
    )
    replace(
        "for _ in range(command_books.remaining(state, owner)):",
        "while command_books.can_spend(state, owner):",
    )
    replace(
        "            receipt = execute(",
        """            if field == 'population' and not controller.allow(game,state,cities[key],affordable[key]):
                blocked.add(key)
                continue
            receipt = execute(""",
    )
    replace(
        "            totals[field] += receipt['gain']",
        """            if field == 'population':
                controller.done(state,key,receipt)
            totals[field] += receipt['gain']""",
    )
    replace(
        "        before = row[field]",
        """        if field == 'population' and not controller.allow(game,state,cities[key],None):
            blocked.add(key)
            continue
        before = row[field]""",
    )
    replace(
        "        upkeep[key, field] =",
        """        if field == 'population':
            controller.done(state,key,dict(before=before,after=row[field],gain=gain,gold=0))
        upkeep[key, field] =""",
    )
    ns = dict(dev.__dict__, controller=controller)
    exec(compile(src, "<v3095 offline development replay>", "exec"), ns)
    return ns["auto_turn"]


class Decisions:
    def __init__(self, mode, fixed=None, forced=None):
        self.mode, self.fixed, self.forced = mode, fixed, forced
        self.decisions = []
        self.retry = {}
        self.opportunities = []
        self.last = None
        self.occurrences = {}

    def rank(self, owner, city, field, turn):
        start = self.retry.get((owner, city))
        return 0 if field == "population" and start is not None and start < turn else 1

    def opportunity(self, game, state, owner, developers, urgent, shortages):
        for (who, k), start in tuple(self.retry.items()):
            if owner != who or state.turn <= start:
                continue
            city = state.cities[k]
            self.opportunities.append(
                dict(
                    turn=state.turn,
                    owner=owner,
                    city=k,
                    from_turn=start,
                    still_owned=city.owner == owner,
                    paid_actor_available=bool(developers.get(k)),
                    books=command_books.remaining(state, owner),
                    in_shortages=k in shortages,
                    urgent=k in urgent,
                )
            )

    def allow(self, game, state, city, actor):
        turn = state.turn
        key = turn, city.id
        idx = self.occurrences.get(key, 0) + 1
        self.occurrences[key] = idx
        before_rng = (state.rng.state, state.rng.draws)
        q = quote(game, state, city, actor)
        # Historical decision point, material-risk offers and replay targets get full state IDs.
        subject = (self.fixed and (city.id, turn) == self.fixed) or (
            self.forced and (city.id, turn, idx) == self.forced
        )
        row = dict(
            turn=turn,
            city=city.id,
            owner=city.owner,
            actor=actor,
            index=idx,
            **q,
            rng=before_rng,
            world=digest(game.to_dict(state)) if subject or q["risk"] else None,
        )
        assert before_rng == (state.rng.state, state.rng.draws)
        self.decisions.append(row)
        self.last = row
        enabled = (not self.fixed and not self.forced) or subject
        force = bool(self.forced and subject and self.mode == "suppress")
        if enabled and (q["risk"] or force):
            row["market"] = purchase(game, state, city, actor, q)
            if self.mode == "buy" and not row["market"]["blocking"]:
                p = row["market"]
                books_before = q["books"]
                stock = city.grain
                gold = city.gold
                facilities.trade(
                    game,
                    state,
                    dict(
                        city=city.id,
                        actor=p["buyer"],
                        direction="buy",
                        batches=p["batches"],
                    ),
                    city.owner,
                )
                assert (
                    city.grain == stock + p["grain"] and city.gold == gold - p["gold"]
                )
                assert command_books.remaining(
                    state, city.owner
                ) == books_before - command_books.cost("trade_grain")
                row["outcome"] = "bought_then_developed"
                return True
            if self.mode in ("defer", "buy", "suppress"):
                row["outcome"] = "deferred"
                self.retry.setdefault((city.owner, city.id), turn)
                return False
        row["outcome"] = "developed"
        return True

    def done(self, state, key, details):
        row = self.last
        assert (
            row["turn"] == state.turn
            and row["city"] == key
            and row["population"] == details["before"]
        )
        row["actual_gain"] = details["gain"]
        row["actual_gold"] = details["gold"]
        assert row["gain_min"] <= details["gain"] <= row["gain_max"]
        started = self.retry.pop((row["owner"], key), None)
        if started is not None:
            row["retry_from"] = started
