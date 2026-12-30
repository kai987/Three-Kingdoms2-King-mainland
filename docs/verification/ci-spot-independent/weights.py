"""Recreate pilot browser weights from the four passing Playwright logs."""
import argparse
from decimal import Decimal
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[3]
JOBS = {'touch-1': 156515913629, 'touch-2': 156515913663,
        'desktop-1': 156515913698, 'desktop-2': 156515913729}


def measure(folder, refresh=False):
    cases = json.loads((ROOT / 'tools/browser-tests/cases.json').read_text())['cases']
    weights = {'desktop-chromium': {}, 'touch-chromium': {}}
    for lane, job in JOBS.items():
        log = folder / f'{lane}.log'
        if refresh:
            folder.mkdir(exist_ok=True, parents=True)
            with log.open('wb') as stream:
                subprocess.run(['gh', 'api', f'repos/kai987/Three-Kingdoms2-King-mainland/actions/jobs/{job}/logs'],
                               check=True, stdout=stream)
        project = lane.split('-')[0] + '-chromium'
        for line in log.read_text().splitlines():
            if '✓' not in line:
                continue
            title, number, unit = re.fullmatch(r'.*? › tests/[^ ]+ › (.+) \(([0-9.]+)([ms])\)', line).groups()
            case, = [row['id'] for row in cases if title.endswith(row['title'])]
            if case in weights[project] or f'[{project}]' not in line:
                raise ValueError('Duplicate or mismatched browser timing')
            weights[project][case] = int(Decimal(number) * (60000 if unit == 'm' else 1000))
    if len(weights['desktop-chromium']) != 33 or weights['desktop-chromium'].keys() != weights['touch-chromium'].keys():
        raise ValueError('Unpaired timing evidence')
    return {'run': 50721590630, 'jobs': JOBS, 'projects': weights}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--refresh', action='store_true')
    args = parser.parse_args()
    print(json.dumps(measure(args.folder, args.refresh), sort_keys=True, indent=2))
