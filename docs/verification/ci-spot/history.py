"""Compare frozen coverage with red jobs. This is selection analysis, not a rerun."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'tools/ci'))
import spot

RUNS = [50712140482, 50709111789, 50689163180, 50687316552, 50686902558]
REPO = 'kai987/Three-Kingdoms2-King-mainland'


def extract(log_dir):
    result = []
    cases = json.loads((ROOT / 'tools/browser-tests/cases.json').read_text())['cases']
    for run in RUNS:
        head, *jobs = json.loads((log_dir / f'failed-{run}.json').read_text())
        for job, ident, steps in jobs:
            log = (log_dir / 'history' / f'{ident}.log').read_bytes()
            body = log.decode()
            item = dict(run=run, commit_prefix=head, name=job, job=ident, failed_steps=steps,
                        log_sha256=hashlib.sha256(log).hexdigest())
            if '/ campaign-rules' in job:
                errors = re.findall(r' (?:FAIL|ERROR): (\w+) \((test_remake_\w+)\.', body)
                assert errors
                item['methods'] = sorted({f'{module}.{name}' for name, module in errors})
            elif '/ browser-ui' in job:
                titles = re.findall(r' \d+\) \[.*?\] › tests/.*? › (.+)', body)
                title, = titles
                case, = [r['id'] for r in cases if r['title'] == title.strip()]
                item['browser'] = case
                if case.startswith('opening-catalog'):
                    matches = re.findall(r"if\(scenario==='(mainland[\w-]+)'\)", body)
                    assert set(matches) == {'mainland225-07'}
                    item['scenario'] = matches[0]
            else:
                item['diagnostic'] = re.findall(r' (?:ValueError|FAIL): (.+)', body)[0].split(': /home/')[0]
            result.append(item)
    return result


def refresh(directory):
    # Keep raw runner output outside the archive. Only bounded identifiers and
    # failure categories go into the public verification records.
    (directory / 'history').mkdir(parents=True, exist_ok=True)
    for run in RUNS:
        command = ['gh', 'run', 'view', str(run), '-R', REPO, '--json', 'headSha,jobs']
        data = json.loads(subprocess.check_output(command))
        rows = [data['headSha'][:8]]
        for j in data['jobs']:
            if j['conclusion'] != 'failure' or 'gate' in j['name']:
                continue
            ident = j['databaseId']
            rows.append([j['name'], ident, [s['name'] for s in j['steps'] if s['conclusion'] == 'failure']])
            with (directory / 'history' / f'{ident}.log').open('wb') as stream:
                subprocess.run(['gh', 'api', f'repos/{REPO}/actions/jobs/{ident}/logs'], stdout=stream, check=True)
        (directory / f'failed-{run}.json').write_text(json.dumps(rows))


def coverage(rows):
    plan = spot.selection(929)
    modules, ui, shared, joins = set(), set(), set(), set()
    for r in rows:
        if 'methods' in r:
            modules.update('tests/' + m.split('.')[0] + '.py' for m in r['methods'])
        elif 'browser' in r:
            ui.add((r['browser'], r.get('scenario')))
        elif r['name'] == 'verify / campaign-soak':
            joins.add(r['run'])
        elif r['name'] in ('verify / source-and-browser', 'verify / scope'):
            shared.add(r['run'])
        else:
            raise ValueError(r['name'])
    return dict(failing_modules=len(modules), selected_modules=sorted(modules.intersection(plan['modules'])),
                omitted_modules=sorted(modules.difference(plan['modules'])), failing_ui=len(ui),
                omitted_ui=sorted((case, scenario) for case, scenario in ui
                                  if case not in plan['browser'] or scenario and scenario not in plan['openings']),
                shared_failed_runs=sorted(shared), full_only_join_failures=sorted(joins),
                no_shared_failure=sorted(set(RUNS)-shared))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--extract', type=Path)
    parser.add_argument('--refresh', action='store_true')
    args = parser.parse_args()
    archive = HERE / 'history.json'
    if args.extract:
        if args.refresh:
            refresh(args.extract)
        archive.write_text(json.dumps(extract(args.extract), indent=2) + '\n')
    print(json.dumps(coverage(json.loads(archive.read_text())), indent=2))
