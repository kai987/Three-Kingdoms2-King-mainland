"""Check paired political-kinship roles, distinct relations and unexpected additions."""
from collections import Counter
from pathlib import Path
import json
import sys


def load(path):
    rows = [json.loads(line) for line in Path(path).read_text().splitlines()]
    indexed = {(r['scenario'], r['mode']): r for r in rows}
    assert len(indexed) == len(rows) == 60
    return indexed


def measure(pairs):
    counts = Counter()
    missed = set()
    adopted = set()
    for old, new in pairs:
        assert (old['samples'], old['blood']) == (new['samples'], new['blood'])
        assert not any(new[field] for field in ('missing','mismatch','unknown','adoption_gaps'))
        def roles(row):
            return {(leader, key):role for leader, key, role in row['registered']}
        first, second = roles(old), roles(new)
        assert first.items() <= second.items()
        gains = Counter(role for k,role in second.items() if k not in first)
        expected = Counter(role for _, _, role in old['missing'])
        expected['adopted'] += len(old['adoption_gaps'])
        assert gains == expected, (old['scenario'], old['mode'], gains, expected)
        counts.update(gains)
        missed.update((a,b) for a,b,_ in old['missing'])
        adopted.update(tuple(row) for row in old['adoption_gaps'])
    return dict(openings=len(pairs), comparisons=sum(row['samples'] for _,row in pairs),
                blood=sum(row['blood'] for _,row in pairs), added=dict(counts),
                missing_after=0, unexpected=0, previous_roles_lost=0,
                distinct_blood_fixes=len(missed), adoption_fixes=sorted(adopted))


if __name__ == '__main__':
    old, new = map(load, sys.argv[1:])
    assert old.keys() == new.keys()
    assert {mode for _,mode in new} == {'core', 'full'}
    assert all((scenario, mode) in new for scenario,_ in new for mode in ('core','full'))
    groups = {'primary': lambda x:x != '279-11', 'supplement':lambda x:x == '279-11', 'all':lambda x:True}
    print(json.dumps({name:measure([(old[k],new[k]) for k in new if include(k[0])])
                      for name,include in groups.items()}, indent=2, ensure_ascii=False))
