"""The opt-in allocation of real depot stock to an ordinary outbound column."""
from dataclasses import dataclass

from . import city_economy, logistics_rules as rules, winter_weather
from .errors import GameError

FIELD = 'node_refill_rules_version'
VERSION = 3062


def configure(state, version):
    if type(version) is not int or version not in (0, VERSION):
        raise GameError('中繼補糧規則版本無效。')
    if version:
        state.extension[FIELD] = version


def validate(state):
    if FIELD in state.extension and (type(state.extension[FIELD]) is not int or state.extension[FIELD] != VERSION):
        raise ValueError('Invalid node refill rules')


def supported(state):
    return (getattr(state, 'extension', {}).get(FIELD) == VERSION and
            rules.version(state) == rules.CURRENT and winter_weather.stage(state) >= 2)


def outbound(unit):
    return unit.get('kind') in ('attack', 'transfer') and unit.get('status') == 'outbound'


def at_relay(state, unit, city_id, progress, quote, distance):
    return (bool(city_id and 0 < progress < quote['days'] and distance) and
            city_id != unit.get('source') and state.cities[city_id].owner == unit['owner'])


def deficit(units, weight, funds, divisor):
    return max(0, rules.ceil_div(units * weight - funds, divisor))


def pickup(available, basic, meal, wanted, blocker):
    return min(available, meal if blocker or available < basic else wanted)


@dataclass(frozen=True, slots=True)
class CoreMeal:
    year: int
    month: int
    installment: int
    population: int
    active: int
    reserves: int
    town: int
    grain: int


@dataclass(frozen=True, slots=True)
class Allowance:
    own: int
    other: int
    honored: int
    free: int
    meal: CoreMeal

    @property
    def total(self):
        return self.honored + self.free


class Protection:
    """Read holds live. Share roster/meal inputs only within one date and batch."""

    def __init__(self, game, state):
        self.game, self.state = game, state
        self.absent = None
        self.marches = None
        self.meals = {}
        self.road_receivers = None

    def meal(self, city):
        state, game = self.state, self.game
        if city.id not in self.meals:
            if self.absent is None:
                self.absent = city_economy.absent_troops(game, state)
            active = sum(state.officers[i].troops for i in city.roster.officer_ids
                         if i not in self.absent and state.officers[i].alive)
            year, month, reserves = state.year, state.month, city.reserves
            installment = (state.day - 1) // 10 + 1
            if installment == 3:
                year, month = year + (month == 12), month % 12 + 1
                reserves += city_economy.monthly_income(game, city.id, state, date=(year, month))['reserves']
            population = state.extension.get('city_development', {}).get('cities', {}).get(city.id, {}).get('population', 0)
            town = city_economy.town_level(game, state, city.id)
            residents = city_economy.civilian_grain(population, town, state=state)
            garrison = city_economy.garrison_grain_cost(game.catalog.data, city.id, year, month, active, reserves)
            self.meals[city.id] = CoreMeal(year, month, installment, population, active, reserves, town,
                                          city_economy.turn_rations(residents + garrison, installment))
        return self.meals[city.id]

    def on_road_order(self, army):
        from . import route_safety

        if self.road_receivers is None:
            pool = self.state.extension.get(route_safety.POOL, {})
            self.road_receivers = {task['target'] for task in pool.get('missions', {}).values()
                                   if task['kind'] == 'march' and task['phase'] == 'approach'}
        return army in self.road_receivers

    def allowance(self, city, *, army=None, route_day=None):
        from . import staging_supply

        own = other = 0
        if self.state.extension.get(staging_supply.FIELD):
            if self.marches is None:
                self.marches = {row['id']: row for row in self.state.extension['travel']['marches']}
            for row in staging_supply.active(self.state, marches=self.marches):
                if row['city'] != city.id:
                    continue
                if row['army'] == army and row['route_day'] == route_day:
                    own += row['reserved']
                else:
                    other += row['reserved']
        meal = self.meal(city)
        honored = min(own, max(0, city.grain - other))
        free = max(0, city.grain - other - own - meal.grain)
        return Allowance(own, other, honored, free, meal)
