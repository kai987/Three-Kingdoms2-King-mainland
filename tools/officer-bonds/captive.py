"""Produce a legal 208 save with two Wu captives for the browser acceptance test."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'source'), str(ROOT / 'tests')]
from test_remake_officer_bonds import Bonds


if __name__ == '__main__':
    Bonds.setUpClass()
    fixture = Bonds()
    fixture.start('wei')
    fixture.capture(564)
    fixture.capture(554)
    fixture.reload()
    path = ROOT / 'build/marriage-affinity'
    path.mkdir(parents=True, exist_ok=True)
    (path / 'captive.json').write_text(json.dumps(fixture.g.export_save(compact=True), ensure_ascii=False))
