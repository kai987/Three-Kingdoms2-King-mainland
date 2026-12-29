"""Use the existing all-portrait full frame registry convention."""
import sys
from pathlib import Path
sys.path.insert(0,'tools/art37')
from registry import update,read
update(read(Path('docs/verification/art55/installed.json')))
