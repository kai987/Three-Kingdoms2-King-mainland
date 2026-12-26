"""Recheck unchanged delta probes against newly encoded overview maps."""
import csv
from hashlib import sha256
from pathlib import Path
import os
import subprocess
import sys

work=Path('build/m564/shore')
work.mkdir(parents=True,exist_ok=True)
prior=Path('docs/verification/map-554')
out=Path('docs/verification/map-564')
for file in ('water.tif','probes.tsv','water-checks.tsv','panels.txt'):
    if not (work/file).exists():
        (work/file).symlink_to((prior/file).resolve())
with (prior/'assets.tsv').open() as f:
    header,*rows=csv.reader(f,delimiter='\t')
updates=[header]
for row in rows:
    season,panel=row[:2]
    if panel not in ('world','expanded'):
        continue
    for p in (panel,'eqc-6-5') if panel=='world' else (panel,):
        file=Path('game/assets/map-426')/('' if season=='autumn' else season)/(p+'.webp')
        current=file.read_bytes()
        old=sha256(subprocess.check_output(['git','show','6e28299c99c322741d82c4edc806790c200cc09e:'+str(file)])).hexdigest()
        record=[season,p,old,sha256(current).hexdigest(),'',len(current)]
        if p==panel:
            assert row[3]==old
            row[:]=record
        updates.append(record)
with (work/'assets.tsv').open('w') as f:
    csv.writer(f,delimiter='\t',lineterminator='\n').writerows([header,*rows])
subprocess.run([sys.executable,'tools/map-554/verify.py','--installed'],check=True,
               env={**os.environ,'MAP_554_OUT':str(work)})
with (out/'assets.tsv').open('w') as f:
    csv.writer(f,delimiter='\t',lineterminator='\n').writerows(updates)
