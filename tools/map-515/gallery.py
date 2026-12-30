"""Build the local art contact sheet against the assembled static game."""
import json, runpy
from pathlib import Path
out=Path('build/m503/public/map515')
out.mkdir(parents=True,exist_ok=True)
plan=runpy.run_path('tools/map-515/plan.py')
data=plan['names']
order=[pid for row in plan['sheets'].values() for pid in row['ids']]+list(plan['registry'])
assert len(set(order))==len(order)==1220
people=[[pid,data[pid]] for pid in order]
local=out/'game'
if not local.exists():
    local.symlink_to(Path('build/m426/site').resolve(),target_is_directory=True)
(out/'index.html').write_text(Path('tools/map-515/gallery.html').read_text().replace('/*PERSONS*/',json.dumps(people,ensure_ascii=False)))
