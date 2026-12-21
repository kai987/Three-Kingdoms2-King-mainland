"""Download only Actions metadata and the small JSON reports for attempt one."""
import argparse
import gzip
import json
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
REPO = 'kai987/Three-Kingdoms2-King-mainland'
HEAD = '004ac7b30d2840a04fc93e5c87da0fd380858b85'
BRANCH = 'codex/ci-spot-independent'


def capture(run_id, sample):
    fields = 'number,databaseId,status,event,headBranch,headSha,attempt,createdAt,updatedAt,conclusion,jobs'
    cmd = ['gh', 'run', 'view', str(run_id), '-R', REPO, '--attempt', '1', '--json', fields]
    run = json.loads(subprocess.check_output(cmd))
    if (run['databaseId'], run['headSha'], run['headBranch'], run['attempt'], run['event'],
        run['status']) != (run_id, HEAD, BRANCH, 1, 'workflow_dispatch', 'completed'):
        raise ValueError('Unpaired or unfinished run')
    data = dict(run=run)
    if run['conclusion'] == 'success':
        patterns = ['campaign-soak-parity', 'independent-sample' if sample else 'verified-candidate']
        if sample:
            patterns.append('sample-lane-*')
        with tempfile.TemporaryDirectory() as tmp:
            args = ['gh', 'run', 'download', str(run_id), '-R', REPO, '-D', tmp]
            for pattern in patterns:
                args.extend(['-p', f'{pattern}-{HEAD}-attempt-1'])
            if not sample:
                args.extend(['-p', f'browser-timing-summary-{HEAD}'])
            subprocess.run(args, check=True)
            for path in sorted(Path(tmp).rglob('*.json')):
                if path.name in ('suggested-case-durations.json', 'summary.json'):
                    continue  # Keep the original case-level records.
                if path.stem in data:
                    raise ValueError('Duplicate report ' + path.name)
                data[path.stem] = json.loads(path.read_bytes())
    return gzip.compress(json.dumps(data, sort_keys=True, separators=(',', ':')).encode(), mtime=0)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['sample', 'full'])
    parser.add_argument('run_id', type=int)
    parser.add_argument('--output', type=Path, default=HERE)
    args = parser.parse_args()
    (args.output / f'{args.run_id}.json.gz').write_bytes(capture(args.run_id, args.mode == 'sample'))
