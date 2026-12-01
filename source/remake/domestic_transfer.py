"""Opt-in independent personnel transfer after an ordinary cargo dispatch."""

from .errors import GameError

FIELD = 'domestic_transfer_rules_version'
VERSION = 3073


def configure(state, version):
    if type(version) is not int or version not in (0, VERSION):
        raise GameError('調動武將規則版本無效。')
    if version:
        state.extension[FIELD] = version


def normalize(extension):
    value = extension.get(FIELD)
    if type(value) is int and value == 0:
        del extension[FIELD]


def validate(state):
    if FIELD in state.extension:
        value = state.extension[FIELD]
        if type(value) is not int or value != VERSION:
            raise ValueError('Invalid domestic transfer rules')


def enabled(state):
    return state.extension.get(FIELD) == VERSION
