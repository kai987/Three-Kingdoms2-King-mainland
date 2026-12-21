"""Diplomacy 1.0. No RNG and no mutable caches shared across orders."""
from collections import Counter, defaultdict
from itertools import combinations

from . import diplomacy as d, historical_campaigns as history

TRADE = 'last_trade'
TERMS = {'truce': 6, 'passage': 12, 'commerce': 12}
FIELDS = {TRADE, *TERMS}
ACTIONS = {*TERMS, 'renounce'}
COMPENSATION = 300


def remaining(state, kind, a, b):
    dates = d._section(state, kind)
    return max(0, dates.get(d._pair(a, b), 0) - state.turn) if dates else 0


def record_trade(state, a, b):
    if not d.modern(state):
        return
    pair = d._pair(a, b)
    trades = d._pool(state).setdefault(TRADE, {})
    if trades.get(pair) != state.turn:
        trades[pair] = state.turn
        d._change_relation(state, a, b, 2 if remaining(state, 'commerce', a, b) else 1)


def forget(state, pair):
    for name in FIELDS:
        d._section(state, name).pop(pair, None)


def prune(state):
    ended = set(state.extension['ended_factions'])
    for name in FIELDS:
        section = d._section(state, name)
        for pair, date in list(section.items()):
            expired = date <= state.turn if name in TERMS else date < state.turn - 3
            if expired or ended.intersection(pair.split('|')) or d._rupture_now(state, pair):
                del section[pair]


def validate(data, factions, turn):
    for name in FIELDS:
        low, high = ((turn+1, turn+TERMS[name]) if name in TERMS else (max(1, turn-3), turn))
        for key, date in data.get(name, {}).items():
            pair = key.split('|') if isinstance(key, str) else []
            if (len(pair) != 2 or pair[0] >= pair[1] or not set(pair) <= factions
                    or type(date) is not int or not low <= date <= high):
                raise ValueError('Invalid diplomatic agreement or trade date')


def options(state, owner, row, hostile):
    other, score = row['id'], row['score']
    pair = d._pair(owner, other)
    terms = {k: turns for k in TERMS if (turns := remaining(state, k, owner, other))}
    row['agreements'] = terms
    row['conflict'] = (owner, other) in hostile or (other, owner) in hostile
    row['recent_trade'] = pair in d._section(state, TRADE)
    free = (not row['conflict'] and not d._rupture_now(state, pair)
            and other not in state.extension['pending_succession'])
    pact = row['alliance']
    row['actions'].update(
        truce=free and not pact and score < d.NORMAL and 'truce' not in terms,
        passage=free and not pact and score >= 60 and 'passage' not in terms,
        commerce=free and score >= d.NORMAL and row['recent_trade'] and 'commerce' not in terms,
        renounce=bool(pact and not pact['historical'] and not pact.get('defensive')))
    if 'truce' in terms:
        row['actions']['surrender'] = False


def truce_receiver(other):
    from . import facilities
    receiver = min(other, key=lambda c: (c.gold, c.id))
    return receiver if receiver.gold + COMPENSATION <= facilities.LIMIT else None


def sign(state, city, target, other, action):
    from .errors import GameError

    owner = city.owner
    pair = d._pair(owner, target)
    if action == 'renounce':
        d._section(state, 'treaties').pop(pair)
        forget(state, pair)
        # A public breach costs trust once per other surviving court.
        for faction in sorted({c.owner for c in state.cities.values()} - {owner, target, 'neutral'}):
            d._change_relation(state, owner, faction, -5)
        return d._change_relation(state, owner, target, -40)
    if action == 'truce':
        receiver = truce_receiver(other)
        if city.gold < COMPENSATION or receiver is None:
            raise GameError('停戰賠款無法交割。')
        city.gold -= COMPENSATION
        receiver.gold += COMPENSATION
    d._pool(state).setdefault(action, {})[pair] = state.turn + TERMS[action]
    return d.effective_relation(state, owner, target)


def borders(game, state):
    neighbors = defaultdict(set)
    for route in game._known_routes(state):
        a, b = state.cities.get(route['from']), state.cities.get(route['to'])
        if a and b and a.owner != b.owner and 'neutral' not in (a.owner, b.owner):
            neighbors[a.owner].add(b.owner)
            neighbors[b.owner].add(a.owner)
    return neighbors


def month_end(game, state):
    """Once at month rollover, before moving the clock. One delta per unordered pair."""
    if not d.modern(state):
        return
    neighbors = borders(game, state)
    counts = Counter(c.owner for c in state.cities.values() if c.owner != 'neutral')
    hostile = {d._pair(a, b) for a, b in d.active_conflicts(state)[1]}
    shared = set()
    pressures = set()
    pairs = {d._pair(a, b) for a, adjacent in neighbors.items() for b in adjacent}
    pairs.update(d._pair(a, b) for a, b in history.alliances(state))
    pairs.update(d._section(state, 'truce'))
    for leader, adjacent in neighbors.items():
        if counts[leader] < 5:
            continue
        exposed = sorted(f for f in adjacent if counts[leader] >= 3 * counts[f]
                         and not history.allied(state, f, leader))
        pressures.update(d._pair(leader, f) for f in exposed)
        shared.update(d._pair(a, b) for a, b in combinations(exposed, 2) if b in neighbors[a])
    for pair in sorted(pairs):
        a, b = pair.split('|')
        if not counts[a] or not counts[b] or pair in hostile or d._rupture_now(state, pair):
            continue
        score = d.relation(state, a, b)
        if history.allied(state, a, b):
            delta = min(2, max(0, 100-score))
        elif remaining(state, 'truce', a, b):
            delta = min(5, max(0, d.NORMAL-score))
        elif score == 0:
            continue
        elif pair in pressures and pair not in d._section(state, TRADE):
            delta = max(-2, min(0, 30-score))
        elif pair in shared:
            delta = min(2, max(0, 70-score))
        else:
            delta = int(score < 60)
        if delta:
            d._change_relation(state, a, b, delta)


def attack_cost(state, owner, target):
    """Preserve valuable partners unless another campaign objective takes precedence."""
    if not d.modern(state) or target == 'neutral':
        return 0
    leader = state.officers.get(state.extension['leaders'].get(owner))
    virtue = leader.profile.virtue if leader else 50
    goodwill = d.effective_relation(state, owner, target) - d.NORMAL
    trade = d._pair(owner, target) in d._section(state, TRADE)
    return (goodwill + 30 * trade) * (1 + virtue // 40)
