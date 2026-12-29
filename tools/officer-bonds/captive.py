"""Produce the custody and political marriage saves for browser acceptance."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'source'), str(ROOT / 'tests')]
from test_remake_officer_bonds import Bonds, h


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
    fixture.start('shu')
    fixture.order('marry', first=951, second=162)
    fixture.reload()
    (path / 'ruler.json').write_text(json.dumps(fixture.g.export_save(compact=True), ensure_ascii=False))
    fixture.political_mother(widowed=True)
    home = fixture.state.cities['jiangxia']
    people = [h._candidate(fixture.g, fixture.state, key, home,
                           h._age(fixture.g, fixture.state, key), female)
              for key, female in ((951, False), (162, True))]
    h._couple(fixture.g, fixture.state, *people, 'internal')
    fixture.reload()
    (path / 'widow.json').write_text(json.dumps(fixture.g.export_save(compact=True), ensure_ascii=False))
