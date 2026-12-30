"""Apply the independent installed GIS checker to the original and shared approaches."""
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

sys.path.insert(0, 'tools/punjab')
import check

out = Path('build/rain36/shared.js')
out.parent.mkdir(exist_ok=True, parents=True)
subprocess.run(['node', 'tests/test_remake_map_shared_ferries.cjs'],
               env={**os.environ, 'ROAD_EVIDENCE': str(out)}, check=True)
print('Unchanged 5.54 / Guangxin / Punjab / Pearl grid')
check.check_roads()
print('Same grid with shared banks, including the historical Micang variant')
with patch.object(check, 'open', lambda path: open(out if path == 'game/map-gis-data.js' else path), create=True):
    check.check_roads()
