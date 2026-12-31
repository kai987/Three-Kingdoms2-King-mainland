"""Recheck unchanged exterior probes with the latest packaged overviews."""
import csv
from pathlib import Path
import sys

sys.path.insert(0, 'tools/punjab')
import check

check.WORK=Path('build/river64')
updates=[[]]
for edition in ('map-564','punjab','estuary','river64'):
    with (Path('docs/verification')/edition/'assets.tsv').open() as stream:
        updates.extend(list(csv.reader(stream,delimiter='\t'))[1:])
check.previous_windows(updates)
