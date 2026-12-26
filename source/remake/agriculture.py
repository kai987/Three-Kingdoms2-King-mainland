"""Optional agricultural production. See docs/verification/map-567."""
from .agro_data import BASE, EDITIONS
from .errors import GameError

FIELD = 'agriculture'
GIS = 1


def configure(game, state, mode):
    if type(mode) is not int or mode != GIS:
        raise GameError('農政設定無效。')
    state.extension[FIELD] = dict(mode=mode)


def validate(game, state):
    pool = state.extension[FIELD]
    if not isinstance(pool, dict) or set(pool) != {'mode'} or type(pool['mode']) is not int or pool['mode'] != GIS:
        raise ValueError('Agriculture version')


def natural(catalog, key):
    data = catalog.data
    edition = data['start_year']*100 + data['start_month']
    return EDITIONS.get(edition, {}).get(key, BASE.get(key, 1000))


def factor(game, state, key):
    return natural(game.catalog, key)


def details(game, state, key):
    return dict(natural=natural(game.catalog, key), total=factor(game, state, key))
