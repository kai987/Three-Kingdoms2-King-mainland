"""One FIFO per realm. A local recommendation occupies one of its ten seats.

The first three months live on the existing city ledger. Filing moves the
record, never copies it. Only filed and overflow records need extra save data.
"""

from collections import defaultdict
from copy import deepcopy

from . import civil_staff as staff, command_books
from .errors import GameError

LIMIT = 10
REFRESH_GOLD = 60
FIELD = 'reserves'


def _entry(site, person):
    # Even positions are original offers, odd positions are later admissions.
    # This keeps an archived live offer before a same-turn inherited group.
    return dict(site=site, person=person, entered=2 * int(person['id'][6:]))


def _shelf(pool, owner):
    return pool.setdefault(FIELD, {}).setdefault(owner, dict(kept=[], waiting=[]))


def _clean(pool, owner):
    shelf = pool.get(FIELD, {}).get(owner)
    if shelf is not None and not (shelf['kept'] or shelf['waiting']):
        del pool[FIELD][owner]
        if not pool[FIELD]:
            del pool[FIELD]


def index(pool, owners=None):
    """One read-only scan per batch. Rebuild after any move, offer or hire."""
    groups = defaultdict(list)
    for site, row in pool['cities'].items():
        if row['candidate'] and (owners is None or row['owner'] in owners):
            groups[row['owner']].append(_entry(site, row['candidate']))
    for owner, shelf in pool.get(FIELD, {}).items():
        if owners is None or owner in owners:
            groups[owner].extend(shelf['kept'])
    for entries in groups.values():
        entries.sort(key=lambda e: e['entered'])
    return groups


def file(pool, owner, site, person):
    if owner != 'neutral':
        _shelf(pool, owner)['kept'].append(_entry(site, person))


def _remove(pool, owner, entry, now, *, waiting=False):
    local = pool['cities'][entry['site']]
    if local['candidate'] is entry['person']:
        local.update(candidate=None, cooldown_until_month=now + staff.RULES['cooldown_months'], misses=0)
    else:
        pool[FIELD][owner]['waiting' if waiting else 'kept'].remove(entry)
        _clean(pool, owner)


def transfer(game, state, former, winner):
    """Close the fallen court before the next battle, even within one AI turn."""
    pool = state.extension.get('civil_staff')
    if not pool or former == 'neutral' or former == winner:
        return
    for site, row in pool['cities'].items():
        if row['owner'] == former and row['candidate']:
            file(pool, former, site, row['candidate'])
            row['candidate'] = None
    shelf = pool.get(FIELD, {}).pop(former, None)
    if not shelf:
        return
    dest = _shelf(pool, winner)
    available = max(0, LIMIT - len(index(pool, {winner})[winner]))
    received = sorted(shelf['kept'], key=lambda r: r['entered']) + shelf['waiting']
    for e in received:
        e['entered'] = 2 * pool['next_id'] - 1
    dest['kept'].extend(received[:available])
    dest['waiting'].extend(received[available:])
    if winner == state.player:
        game._note(state, f'接收文吏候選 {len(received)} 人，待補 {len(dest["waiting"])} 人。')


def reconcile(game, state, changes):
    """Reconcile event-driven city changes and age archived people once per month."""
    pool = state.extension['civil_staff']
    shelves = pool.get(FIELD, {})
    if not shelves:
        return
    if state.extension.get('lifespan') != 'none':
        for owner, shelf in list(shelves.items()):
            for items in shelf.values():
                items[:] = [e for e in items if staff.death_year(e['person']) >= state.year]
            _clean(pool, owner)
    if not changes:
        return
    owners = {c.owner for c in state.cities.values()}
    for owner in list(shelves):
        if owner in owners:
            continue
        winner = changes.get(owner)
        if winner in owners and winner != 'neutral':
            transfer(game, state, owner, winner)
        else:
            del shelves[owner]
    if not shelves:
        pool.pop(FIELD, None)


def trim(game, state, *, notify=True):
    pool = state.extension['civil_staff']
    groups = index(pool)
    for owner, entries in groups.items():
        for entry in entries[:-LIMIT]:
            _remove(pool, owner, entry, staff.month_index(state))
            if not notify:
                continue
            staff._emit(
                game,
                state,
                'staff_expired',
                state.cities[entry['site']],
                person=entry['person'],
                factions=[owner],
                reason='replaced',
            )
    return groups


def _find(state, owner, ident, *, allow_waiting=False, main=None):
    pool = state.extension['civil_staff']
    if main is None:
        main = index(pool, {owner})[owner]
    for entry in main:
        if entry['person']['id'] == ident:
            return entry, False
    if allow_waiting:
        for entry in pool.get(FIELD, {}).get(owner, {}).get('waiting', ()):
            if entry['person']['id'] == ident:
                return entry, True
    raise GameError('候選人已變動，請重新選擇。')


def _take(state, owner, entry, waiting):
    _remove(state.extension['civil_staff'], owner, entry, staff.month_index(state), waiting=waiting)
    return entry['person']


def order(game, state, data, *, refresh=False):
    if set(data) != ({'city', 'candidate'} if refresh else {'city', 'candidate', 'action'}):
        raise GameError('請指定候選人與操作。')
    city = game._owned_city(state, data['city'])
    pool = state.extension['civil_staff']
    owner = city.owner
    main = index(pool, {owner})[owner]
    entry, waiting = _find(state, owner, data['candidate'], allow_waiting=True, main=main)
    site, person = entry['site'], entry['person']
    action = 'refresh' if refresh else data['action']
    if action == 'refresh' and refresh:
        if city.gold < REFRESH_GOLD or pool['next_id'] > 1000000:
            raise GameError('刷新需備妥 60 金與一張命令書。')
        command_books.spend(state, city, 'refresh_staff')
        city.gold -= REFRESH_GOLD
        fresh = staff.new_candidate(game, state, site)
        _take(state, owner, entry, waiting)
        _shelf(pool, owner)['waiting' if waiting else 'kept'].append(_entry(site, fresh))
        staff._emit(game, state, 'staff_candidate', city, person=fresh, reason='refreshed')
    elif action == 'drop':
        _take(state, owner, entry, waiting)
    elif action == 'keep' and pool['cities'][site]['candidate'] is person:
        file(pool, owner, site, _take(state, owner, entry, waiting))
    elif action == 'admit' and waiting and len(main) < LIMIT:
        _take(state, owner, entry, waiting)
        entry['entered'] = 2 * pool['next_id'] - 1
        _shelf(pool, owner)['kept'].append(entry)
    else:
        raise GameError('請先清出候選名額，或重新選擇人選。')


def hire(game, state, city, key):
    entry, waiting = _find(state, city.owner, key)
    if (
        city.gold < staff.RULES['hire_gold']
        or staff._in_battle(state, city.id)
        or game._city_occupancy(state, city) >= game.catalog.rules.city_officer_capacity
    ):
        raise GameError('請先備妥雇金與空位。')
    person = _take(state, city.owner, entry, waiting)
    staff.employ(game, state, city, person, pooled=True)


def spouse(game, state, home, candidate):
    """Move the same identity into the unpaid local registry, even in a full city."""
    # The marriage screen/AI already indexed the whole realm. Check just
    # the original site and its realm shelf before consuming that exact ID.
    pool = state.extension['civil_staff']
    site = candidate['site']
    row = pool['cities'][site]
    main = pool.get(FIELD, {}).get(home.owner, {}).get('kept', [])
    if row['owner'] == home.owner and row['candidate']:
        main = [*main, _entry(site, row['candidate'])]
    entry, waiting = _find(state, home.owner, candidate['key'], allow_waiting=True, main=main)
    person = _take(state, home.owner, entry, waiting)
    staff.employ(game, state, home, person, pooled=True, local=True)


def view(game, state):
    pool = state.extension['civil_staff']
    owner = state.player

    def display(e):
        person = e['person']
        return dict(
            deepcopy(person),
            site=e['site'],
            age=staff.age_at(person, staff.month_index(state)),
            live=pool['cities'][e['site']]['candidate'] is person,
        )

    return dict(
        limit=LIMIT,
        refresh_gold=REFRESH_GOLD,
        family_enabled='households' in state.extension,
        main=[display(e) for e in index(pool, {owner})[owner]],
        waiting=[display(e) for e in pool.get(FIELD, {}).get(owner, {}).get('waiting', ())],
    )


def validate(game, state, record, *, legacy=False):
    pool = state.extension['civil_staff']
    shelves = pool.get(FIELD, {})
    if type(shelves) is not dict or (FIELD in pool and not shelves):
        raise ValueError('Invalid clerk shelves')
    live = defaultdict(int)
    for row in pool['cities'].values():
        if row['candidate']:
            live[row['owner']] += 1
    owners = {c.owner for c in state.cities.values()}
    for owner, shelf in shelves.items():
        if (
            owner not in owners
            or owner == 'neutral'
            or type(shelf) is not dict
            or set(shelf) != {'kept', 'waiting'}
            or not any(shelf.values())
            or not all(type(items) is list for items in shelf.values())
        ):
            raise ValueError('Invalid candidate pool')
        live[owner] += len(shelf['kept'])
        for items in shelf.values():
            for e in items:
                if (
                    type(e) is not dict
                    or set(e) != {'site', 'person', 'entered'}
                    or type(e['site']) is not str
                    or e['site'] not in state.cities
                    or type(e['person']) is not dict
                ):
                    raise ValueError('Invalid candidate entry')
                record(e['person'], city_id=e['site'], filed=True)
                original = 2 * int(e['person']['id'][6:])
                if (
                    not staff._int(e['entered'], original, 2 * pool['next_id'] - 1)
                    or e['entered'] != original
                    and e['entered'] % 2 == 0
                ):
                    raise ValueError('Invalid admission order')
    if not (legacy and FIELD not in pool) and any(n > LIMIT for n in live.values()):
        raise ValueError('Too many candidates')
