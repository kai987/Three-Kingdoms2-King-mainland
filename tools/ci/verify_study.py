"""Verify a registered study from the two immutable archives selected by CI."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from studies import STUDIES


def verify(study, archive, parent):
    for directory in (archive, parent):
        subprocess.run(['shasum', '-a', '256', '-c', '--quiet', 'SHA256SUMS'], cwd=directory, check=True)
    if Path(study.protocol).read_bytes() != (archive / 'summary/docs/protocol.json').read_bytes():
        raise ValueError('Study protocol differs from the archived protocol')
    env = dict(os.environ, PYTHONHASHSEED='0', PYTHONPATH='source:tools/economy-balance')
    python = [sys.executable, '-B']
    tools = Path('tools/economy-balance')
    modules = [Path(name).stem for name in study.checked_tests]
    subprocess.run([*python, tools / 'run_v3055_evidence_tests.py', *modules], env=env, check=True)
    with tempfile.TemporaryDirectory() as output:
        inputs = [archive / 'raw']
        if study.results_use_parent:
            inputs.append(parent)
        subprocess.run([*python, tools / study.results, *inputs, output], env=env, check=True)
        subprocess.run(['diff', '-ru', archive / 'summary/data', output], check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('study', choices=STUDIES)
    parser.add_argument('archive', type=Path)
    parser.add_argument('parent', type=Path)
    args = parser.parse_args()
    verify(STUDIES[args.study], args.archive, args.parent)
