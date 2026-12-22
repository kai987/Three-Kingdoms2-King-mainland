"""Confirm both builds share one survey. No terrain data or artwork is written here."""
import hashlib
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[3]
folder = root / 'build/m37'
sys.path.insert(0, str(root / 'game'))
from river_widths import WIDTHS, PORTS
from build_geography import hydrography, register
from geographic_grid import inverse
import numpy as np

source = json.loads((folder / 'extent.json').read_bytes())
art = source['geography'].pop('riverArt')
digest = hashlib.sha256(json.dumps(source, separators=(',', ':')).encode()).hexdigest()
assert digest == '345728087da05e5e851e9c000683fdb059c3459fe03e1c4ed13a3a9c941e1f12', digest
expected = iter(art['lines'])


class Survey:
    """Every modified path must be a vertex-for-vertex copy of a campaign stroke."""
    count = 0
    vertices = 0

    def add(self, key, path, width):
        if key != 'huai:old-mouth' and (key in WIDTHS or key in PORTS or key.startswith(('yangtze:', 'han:', 'huai:'))):
            data = next(expected)
            assert key == data['key']
            coords = np.asarray(data['points'])
            x, y = inverse(*path.T)
            np.testing.assert_array_equal(coords[:, :2], np.column_stack(((x-72)*26, (50-y)*30)))
            assert np.all(np.diff(coords[:, 2]) >= 0)
            self.count += 1
            self.vertices += len(path)


survey = Survey()
reg, land, paths, channels, *_ = register(folder, False)
hydrography(folder, False, reg, land, paths, channels, survey)
assert next(expected, None) is None
assert survey.count == len(art['lines'])
print('Original terrain grid', digest)
print('Matched survey strokes', survey.count, 'unchanged vertices', survey.vertices)
