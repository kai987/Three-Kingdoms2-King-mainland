"""Keep stopped controls untouched. Replay only invalid dispatches, with the donor guard."""
import gzip
import json
from pathlib import Path
import subprocess
import sys

folder = Path(sys.argv[1])
for file in sorted((folder/'base').glob('*/*/*.json.gz')):
    doc = json.loads(gzip.decompress(file.read_bytes()))
    if doc['status'] != 'error' or '运输物资数量无效' not in str(doc.get('reason')):
        continue
    target = folder/'retry'/'base'/file.relative_to(folder/'base')
    if target.exists():
        continue
    subprocess.run([sys.executable, '-B', 'tools/grain33/run.py', 'one', str(folder/'retry'),
                    'base', doc['case'], str(doc['seed'])], check=True)
