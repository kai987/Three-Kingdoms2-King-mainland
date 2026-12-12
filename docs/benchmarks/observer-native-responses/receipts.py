"""Evaluate ordered game receipts in an isolated source checkout."""
import json
from pathlib import Path
import runpy
import sys

base=Path(sys.argv[1])
sys.path[:0]=['source','tools/campaign-checkpoints']
capture=runpy.run_path('tools/campaign-checkpoints/verify-recovery-planning.py')['page_receipts']
rows={}
for offset in (0,180,720,735):
    file=base/'735.json' if offset==735 else base/'inputs'/f'{offset:03}.json'
    rows[offset+1]=capture(file,5)
print(json.dumps(rows,separators=(',',':')))
