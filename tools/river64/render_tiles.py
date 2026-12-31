"""Use the original EQC seasonal painter and 5.54 distance kernel."""
import sys
from basin import WORK, BOX, SITE, previous, rio

sys.path.insert(0,'tools/estuary')
from render import render

with rio.open(SITE) as src:
    render(previous(),src.read(1),box=BOX,work=WORK,allowed={y*14+x for y in (3,4,5) for x in (8,9)})
