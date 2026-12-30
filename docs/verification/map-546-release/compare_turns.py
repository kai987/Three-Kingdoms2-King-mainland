"""Compare pre-political and 5.46 checkpoint inputs without writing fixtures.

Run from repo root, once per pinned engine, as described in ci.md.
"""
import argparse
from pathlib import Path
import json
import unittest

import remake
import test_remake_transport_safety as safety
from node_refill_affordability_fixture import opening

parser = argparse.ArgumentParser()
parser.add_argument('version', choices=['545', '546'])
version = parser.parse_args().version
root = Path.cwd()
fixtures = root / 'tests/fixtures/route-safety-v3053'
assert 'map-546.json' not in Path(safety.__file__).read_text(), 'Run with the original scenario test.'
assert Path(remake.__file__).resolve().is_relative_to(Path(safety.__file__).resolve().parents[1])
safety.ROOT = root
node = safety.digest(opening().to_dict())
assert node == {
    '545': '028f9555e6e392a9a79f6785cdeb9fe770abcb1281a032031463cfbecc7b526c',
    '546': '6177569af386cf6310f89fcdda770ed29a944bf11121981ca782b5c55bdbc23d',
}[version]
print(version, 'cold-route state', node)
baseline = json.loads((fixtures / 'index.json').read_bytes())
for name, delta in json.loads((fixtures / 'map-224.json').read_bytes()).items():
    baseline[name].update(delta)
updated = json.loads((fixtures / 'map-546.json').read_bytes())
assert set(baseline) == set(updated)
receipts = {}
for name, case in baseline.items():
    for old, new in zip(case['legacy_commands'], updated[name], strict=True):
        assert old['action'] == new['action'] and old['turn'] == new['turn']
        receipts[(old['turn'], old['state'])] = (name, new)
assert len(receipts) == 12


class CompareTurns(safety.RoadSafetyTests):
    def assertEqual(self, actual, expected, *args, **kwargs):
        if isinstance(actual, dict) and actual.get('action') == 'observe_turn':
            name, current = receipts.pop((expected['turn'], expected['state']))
            print(name, actual['turn'], actual['state'], actual['rng']['draws'])
            if version == '546':
                expected = current
        return super().assertEqual(actual, expected, *args, **kwargs)


case = CompareTurns('test_archived_safe_receipt_boundaries_through_real_observer_commands')
result = unittest.TextTestRunner().run(case)
assert result.wasSuccessful() and not receipts
