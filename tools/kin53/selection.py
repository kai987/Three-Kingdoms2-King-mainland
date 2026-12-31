"""Controlled comparisons, not a forecast of the likelihood of actual weddings."""
import json
from pathlib import Path
from remake.family_ai import _choice

rules = json.loads(Path('build/realm47/options.json').read_text())
assert len(rules) == 2 and all('opening_reserves' not in r for r in rules)
print('Normal setup payloads with opening_reserves:', sum('opening_reserves' in r for r in rules))


def candidate(key, age=28, bond=60, female=False, **fields):
    return dict(key=key, age=age, city='home', owner='wei', surname=key, identity=key,
                parents=[], kin=set(), female=female, wife=False, bonds={'target':bond-50},
                bond_required=True, **fields)


def check(name, people, expected):
    a, b = _choice(people, 90, {'home':10000}, 'leader')
    print(name, a['key'], b['key'] if b else 'seek')
    assert a['key'] == expected


ordinary = candidate('other', age=27, loyalty=65, stats=[52]*5)
child = candidate('child', age=26, dynasty=True, loyalty=100, stats=[99]*5)
ruler = candidate('leader', age=35, dynasty=True)
woman = candidate('target', age=27, female=True)
check('Closer age vs high-stat loyal child, equal bond', [child, ordinary, woman], 'other')
check('Leader vs closer age, equal bond', [ordinary, ruler, woman], 'leader')
check('Higher bond vs leader', [ruler, candidate('other', bond=70), woman], 'other')
check('No eligible partner', [child, ordinary, ruler], 'leader')
