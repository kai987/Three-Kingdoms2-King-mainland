"""Resolve observer journey identities after all committed records have been read."""

from collections import defaultdict
from graphlib import CycleError, TopologicalSorter

from v305_verify import content_hash

BIRTH = ('departed', 'battle_return_departed', 'return_successor')


class EvidenceError(ValueError):
    """A contradictory trace cannot be published as complete evidence."""


def members(event):
    return tuple((p['id'], p['owner'], p['alive'], p['troops']) for p in event['people'])


def identity(event):
    return event['owner'], event['unit_id'], event['journey_index']


def reference(event):
    return {key: event.get(key) for key in ('sequence', 'commit', 'tick')}


class Journeys:
    def __init__(self, layer, run, *, start_turn=1):
        self.scope = (layer, run)
        self.start_turn = start_turn
        self.births = {}
        self.entries = defaultdict(dict)
        self.battles = {}
        self.entered = set()
        self.successors = defaultdict(dict)
        self.last_targets = {}
        self.sequence = 0

    def require(self, condition, reason, detail):
        if not condition:
            raise EvidenceError(f'{self.scope}: {reason}: {detail}')

    def record(self, event):
        kind = event['kind']
        self.require(event.get('layer', self.scope[0]) == self.scope[0]
                     and event.get('run', self.scope[1]) == self.scope[1],
                     'inconsistent run scope', reference(event))
        if 'sequence' in event:
            self.require(event['sequence'] > self.sequence, 'nonmonotone event sequence', reference(event))
            self.sequence = event['sequence']
        if kind == 'unit_meal_settled' and event['unit_kind'] == 'march':
            self.last_targets[event['owner'], event['unit_id']] = event['target']
        if kind == 'road_battle_route_settled':
            battle = event['battle_id']
            self.require(battle not in self.battles, 'duplicate battle settlement', battle)
            self.battles[battle] = event
        if kind != 'road_march_transition':
            return
        key, action = identity(event), event['action']
        if action == 'entered_battle':
            entries = self.entries[event['battle_id']]
            self.require(key not in self.entered, 'duplicate or conflicting battle entry', key)
            entries[key] = event
            self.entered.add(key)
        if action not in BIRTH:
            return
        self.require(key not in self.births, 'duplicate journey birth', key)
        self.require(event['path'] and event['path'][0] == event['journey_source']
                     and event['path'][-1] == event['target'], 'inconsistent departure route', key)
        self.births[key] = event
        if action == 'battle_return_departed':
            group = self.successors[event['battle_id']]
            self.require(key[2] == 0 and key[1] not in group, 'duplicate or invalid battle successor', key)
            group[key[1]] = key
        elif action == 'return_successor':
            parent = event.get('predecessor')
            self.require(parent and (parent['unit_id'], parent['journey_index']) == (key[1], key[2]-1)
                         and key[2] > 0 and parent['departure_turn'] <= event['departure_turn']
                         and parent['bag'] == event['bag'], 'invalid explicit predecessor', key)
            old = self.births.get((key[0], key[1], key[2]-1))
            if old is not None:
                self.require(old['departure_turn'] == parent['departure_turn']
                             and parent['target'] in (old['target'], self.last_targets.get(key[:2]))
                             and old['source'] == event['source']
                             and old['original_target'] == event['original_target'],
                             'explicit predecessor contradicts recorded journey', key)

    def _battle_links(self, battle, returns):
        settlement = self.battles.get(battle)
        if settlement is None:
            return (), 'battle_settlement_not_recorded'
        people = {p['id']: p for p in settlement['people']}
        self.require(len(people) == len(settlement['people']), 'duplicate battle participant', battle)
        from_columns = set()
        for entry in self.entries[battle].values():
            crew = {p['id'] for p in entry['people']}
            self.require(len(crew) == len(entry['people']) and crew <= people.keys()
                         and not (crew & from_columns) and entry['city'] == settlement['city']
                         and entry['sequence'] < settlement['sequence']
                         and entry['tick'] <= settlement['tick']
                         and entry['commit'] <= settlement['commit'],
                         'conflicting battle entry', (battle, reference(entry)))
            from_columns.update(crew)
        groups = defaultdict(set)
        for person in settlement['people']:
            if person['successor_march'] is not None:
                groups[person['successor_march']].add(person['id'])
        for ident, key in returns.items():
            birth = self.births[key]
            self.require((settlement['commit'], settlement['tick']) == (birth['commit'], birth['tick'])
                         and settlement['city'] == birth['journey_source'],
                         'battle settlement crosses transaction, tick or site', (battle, key))
            officers = {p['id'] for p in birth['people']}
            self.require(officers and officers == groups[ident] and len(officers) == len(birth['people'])
                         and all((pid, owner, alive, troops) == (
                             pid, people[pid]['owner'], people[pid]['alive'], people[pid]['troops'])
                                 for pid, owner, alive, troops in members(birth)),
                         'conflicting successor_march or personnel', (battle, key))
        if set(groups) - returns.keys():
            return (), 'battle_sibling_return_not_recorded'
        amounts = sum(line.get('in_transit', 0) for line in settlement['settlement'])
        self.require(amounts == sum(self.births[k]['bag'] for k in returns.values()),
                     'battle return bag does not conserve in-transit grain', battle)
        if not from_columns:
            return (), 'battle_entry_not_recorded'
        return tuple(self.entries[battle]), None

    def resolve(self):
        edges = {}
        reason = {}
        contexts = {battle: self._battle_links(battle, returns) for battle, returns in self.successors.items()}
        for key, birth in self.births.items():
            action = birth['action']
            if action == 'battle_return_departed':
                edges[key], reason[key] = contexts[birth['battle_id']]
            elif action == 'return_successor':
                p = birth['predecessor']
                parent = key[0], p['unit_id'], p['journey_index']
                edges[key] = (parent,)
                if parent not in self.births:
                    reason[key] = 'predecessor_before_window' if p['departure_turn'] < self.start_turn else 'predecessor_not_recorded'
            else:
                edges[key] = ()
        try:
            ordered = tuple(TopologicalSorter(edges).static_order())
        except CycleError as exc:
            raise EvidenceError(f'{self.scope}: cyclic journey ancestry: {exc.args[1]}') from exc

        signatures = {}
        for key in ordered:
            birth = self.births.get(key)
            if birth is None:
                continue
            upstream = edges[key]
            parent_keys = tuple(signatures.get(ancestor) for ancestor in upstream)
            if reason.get(key) or any(digest is None for digest in parent_keys):
                reason[key] = reason.get(key) or 'upstream_birth_or_ancestry_not_recorded'
                continue
            parent = parent_keys[0] if parent_keys else None
            if birth['action'] == 'battle_return_departed':
                battle_id = birth['battle_id']
                battle = self.battles[battle_id]
                for ancestor in upstream:
                    self.require(self.births[ancestor]['sequence'] < self.entries[battle_id][ancestor]['sequence'],
                                 'battle entry predates its journey birth', (key, ancestor))
                parent = (battle['tick'], battle['source'], battle['city'], battle['outcome'],
                          members(battle), tuple(sorted(parent_keys)))
            if birth['action'] == 'return_successor':
                self.require(self.births[upstream[0]]['sequence'] < birth['sequence'],
                             'successor predates its explicit predecessor', key)
            signatures[key] = content_hash((
                birth['owner'], birth['action'], birth['birth_turn'], birth['departure_turn'], birth['tick'],
                birth['source'], birth['original_target'], birth['journey_source'], birth['target'], birth['path'],
                members(birth), birth['bag'], birth['credit_units'], parent,
            ))
        return signatures, reason, edges


def pair_identities(left, right, keys_left, keys_right):
    """Match only unique full-ancestry identities and retain ambiguous candidates."""
    indexes = []
    for signatures in (left, right):
        index = defaultdict(list)
        for key, digest in signatures.items():
            index[digest].append(key)
        indexes.append(index)
    pairs = {}
    ambiguous = [set(), set()]
    for digest in indexes[0].keys() | indexes[1].keys():
        a, b = indexes[0][digest], indexes[1][digest]
        if len(a) == len(b) == 1:
            if a[0] in keys_left and b[0] in keys_right:
                pairs[a[0]] = b[0]
        elif len(a) > 1 or len(b) > 1:
            ambiguous[0].update(a)
            ambiguous[1].update(b)
    return pairs, *ambiguous
