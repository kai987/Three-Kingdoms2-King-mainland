"""Identify the observer seat and derive its result from the strategic map."""

SEAT = 'observer'


def winner(state):
    owners = {city.owner for city in state.cities.values()}
    if len(owners) == 1 and 'neutral' not in owners:
        return next(iter(owners))
    return None


def outcome(state):
    if winner(state) is not None:
        return 'victory'
    if all(city.owner == 'neutral' for city in state.cities.values()):
        return 'defeat'
    return None


def switch(state, payload):
    """Change the seat only at a settled city boundary. Keep all paid orders."""
    from .errors import GameError
    fields = state.extension
    if (set(payload) != {'faction'} or not isinstance(payload['faction'], str)
            or state.phase != 'city' or state.battle is not None
            or fields.get('pending_succession') or fields.get('ai_queue')):
        raise GameError('请先完成当前操作或战果结算。')
    target = payload['faction']
    if state.player == SEAT:
        if (target in ('neutral', SEAT) or target in fields['ended_factions']
                or not any(city.owner == target for city in state.cities.values())):
            raise GameError('请选择一个势力。')
        history = fields.setdefault('observer_control', [])
        if target not in history:
            history.append(target)
    elif target != SEAT or state.player not in fields.get('observer_control', ()):
        raise GameError('操作参数无效。')
    state.player = target


def validate_control(catalog, state):
    history = state.extension['observer_control']
    if (not isinstance(history, list) or not history or not all(isinstance(k, str) for k in history)
            or len(history) != len(set(history)) or not set(history) <= catalog.factions.keys() - {'neutral'}
            or (state.player != SEAT and state.player not in history)):
        raise ValueError('Invalid observer seat history')
