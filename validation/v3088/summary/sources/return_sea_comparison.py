"""Rebuild the return-only comparison from matching passage and receipt records."""
import argparse
import csv
import json
from pathlib import Path

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('return_sea',type=Path)
parser.add_argument('output',type=Path)
args=parser.parse_args()
with args.output.open('w',newline='') as out:
    writer=csv.writer(out,lineterminator='\n')
    writer.writerow(['case','convoys','positive_progress_days','metric','control','release','difference'])
    for case in sorted((args.return_sea/'release').glob('*.json')):
        first=json.loads((args.return_sea/'control'/case.name).read_text())
        second=json.loads(case.read_text())
        assert first==second and first['checked_turns']==180
        days=len({(r['convoy'],r['tick']) for r in second['passages']})
        for metric,current in second['whole_lifecycle'].items():
            before=first['whole_lifecycle'][metric]
            writer.writerow([case.stem,len(second['ids']),days,metric,before,current,current-before])
