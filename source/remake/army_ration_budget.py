"""Opt-in ordinary-column provisions using published conditions only."""
from bisect import bisect_right
from dataclasses import dataclass

from . import logistics_rules as rules, winter_climate, winter_forecast, winter_travel, winter_weather
from .errors import GameError
from .historical_campaigns import transit_allowed

FIELD = 'army_ration_budget_rules_version'
VERSION = 306
INSURANCE_LIMIT = rules.RATION_SCALE


def configure(state, version):
    if type(version) is not int or version not in (0, VERSION):
        raise GameError('行軍備糧規則版本無效。')
    if version:
        state.extension[FIELD] = version


def validate(state):
    if FIELD in state.extension and (type(state.extension[FIELD]) is not int or state.extension[FIELD] != VERSION):
        raise ValueError('Invalid army ration budget rule')


def enabled(state):
    return getattr(state, 'extension', {}).get(FIELD) == VERSION


def supported(state):
    return enabled(state) and rules.version(state) == rules.CURRENT and winter_weather.stage(state) >= 2


def ordinary(state, army):
    return supported(state) and army.get('kind') in ('attack', 'transfer')


def endpoint(state, quote, owner, position):
    """Stop at the first own node or at the last reachable physical boundary."""
    start = 0
    for index, leg in enumerate(quote['routes']):
        end = start + leg['days'] * winter_travel.QUANTA
        if end > position:
            holder = state.cities[leg['to']].owner
            if holder == owner or index == len(quote['routes']) - 1:
                return end, leg['to']
            if not transit_allowed(state, owner, holder):
                # A column already between nodes still has to finish that leg.
                return (end, leg['to']) if position > start else (start, leg['from'])
        start = end
    return position, quote['path'][-1]


@dataclass(frozen=True, slots=True)
class Segment:
    position: int
    stop: int
    city: str
    first_meal: int
    published: int | None
    days: int
    basic: int
    weight: int
    reason: str
    cumulative: tuple[int, ...] = ()

    def need(self, units, divisor, funds=0, *, insurance=True):
        weight = self.weight if insurance else self.basic
        return max(0, rules.ceil_div(units * weight - funds, divisor))

    def load(self, units, divisor, stock, funds=0):
        return max(self.need(units, divisor, funds, insurance=False),
                   min(stock, self.need(units, divisor, funds)))

    def deadline(self, game, state, quote, units, funds):
        """First underfunded projected meal. Insurance has a dated charge."""
        if self.cumulative:
            return self.first_meal + bisect_right(self.cumulative, funds // units)
        lo, hi = 1, self.days
        if self.reason == 'future_weather':
            parts = rules.plan(quote, game.catalog.data['travel_rules'])
        while lo < hi:
            day = (lo + hi) // 2
            weight = (rules.weight(parts, self.position // winter_travel.QUANTA, day)
                      if self.reason == 'future_weather' else winter_travel.checkpoint_horizon_weight(
                          game, state, quote, day, position=self.position, stop=self.stop))
            if units * min(self.weight, weight) > funds:
                hi = day
            else:
                lo = day + 1
        return self.first_meal + max(0, lo - 1)


def segment(game, state, quote, owner, *, position=0, first_meal=None):
    """Projection for the weighted weather schema; unsupported callers keep their quote."""
    if game is None or not supported(state) or 'routes' not in quote:
        return None
    first_meal = (state.turn - 1) * 10 + 1 if first_meal is None else first_meal
    stop, city = endpoint(state, quote, owner, position)
    if stop <= position:
        return None
    forecasts = winter_travel._planning_forecasts(game, state, quote)
    public = state.extension[winter_weather.POOL]['tick']
    forecast_enabled = winter_climate.forecast_enabled(state)
    if forecasts is None:
        return _quote_segment(game, state, quote, position, first_meal, stop, city, public, forecast_enabled)
    # The planning window keys the physical route and weather. Resolve access
    # and the stop afresh before sharing its price across different armies.
    key = 'army_segment', position, first_meal, stop, city, public, forecast_enabled
    if key not in forecasts:
        forecasts[key] = _quote_segment(game, state, quote, position, first_meal, stop, city, public, forecast_enabled)
    return forecasts[key]


def _quote_segment(game, state, quote, position, first_meal, stop, city, public, forecast_enabled):
    weather_tick = max(1, public)
    if weather_tick > first_meal:
        # The state has already advanced beyond this duty. Never read its later conditions.
        if position % winter_travel.QUANTA:
            return None
        offset = position // winter_travel.QUANTA
        days = (stop - position) // winter_travel.QUANTA
        normal = rules.weight(rules.plan(quote, game.catalog.data['travel_rules']), offset, days)
        return Segment(position, stop, city, first_meal, public, days, normal, normal, 'future_weather')
    days, basic, blocked = winter_travel.checkpoint_forecast(game, state, quote, position=position, stop=stop)
    if blocked:
        return None  # Keep the existing ice wait/abort rules and their finite supply quote.
    # The original departure sufficiency condition still applies. Terminal rest is already priced.
    basic = max(basic, winter_travel.ration_weight(game, state, quote, position=position, stop=stop))
    if not forecast_enabled:
        return Segment(position, stop, city, first_meal, public, days, basic, basic, 'no_seasonal_forecast')
    offset = first_meal - weather_tick
    ordinal = winter_weather.ordinal(winter_weather.date_at(game.catalog.data, weather_tick)) % 360
    projection, cumulative = winter_forecast.ration_profile(
        game, state, quote, position=position, stop=stop, ordinal=ordinal, start_in=offset)
    if projection.bounded or not cumulative:
        return Segment(position, stop, city, first_meal, public, days, basic, basic, 'bounded_forecast')
    weight = max(basic, min(projection.food, basic + INSURANCE_LIMIT))
    if weight == basic:
        return Segment(position, stop, city, first_meal, public, days, basic, basic, 'current_conditions')
    return Segment(position, stop, city, first_meal, public, projection.days, basic, weight,
                   'seasonal_tail', cumulative)


def plan(game, state, quote, owner, units, divisor, available, *, itinerary=None):
    """Re-fund each obligation, even when a read-only group shares its segments.

    Only staging's synchronous candidate scan provides an itinerary. Position
    and elapsed days depend on the directed route and published conditions.
    Loads, paid amounts, credit and repeated visits depend on this army.
    """
    position = funds = elapsed = 0
    city = quote['path'][0]
    rows = []
    committed = {}
    while position < quote['days'] * winter_travel.QUANTA:
        if itinerary is not None and len(rows) < len(itinerary):
            budget = itinerary[len(rows)]
        else:
            budget = segment(game, state, quote, owner, position=position,
                             first_meal=(state.turn - 1) * 10 + elapsed + 1)
            if itinerary is not None:
                itinerary.append(budget)
        if budget is None:
            return None
        stock = max(0, available(city) - committed.get(city, 0))
        load = budget.load(units, divisor, stock, funds)
        paid = min(stock, load)
        rows.append((city, elapsed, budget, load, paid))
        committed[city] = committed.get(city, 0) + paid
        funds = max(0, funds + paid * divisor - units * budget.weight)
        position, city = budget.stop, budget.city
        elapsed += budget.days
        if position < quote['days'] * winter_travel.QUANTA and state.cities[city].owner != owner:
            return None
    return rows
