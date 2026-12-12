"""Materialize the exact browser pair from Git without modifying the current checkout."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from builds import EXPERIMENT, HERE, REFERENCE, identity


def export(out):
    out.mkdir(parents=True)
    for arm, revision in [('A', REFERENCE), ('B', EXPERIMENT)]:
        with TemporaryDirectory(dir=out) as scratch:
            root = Path(scratch)
            with subprocess.Popen(['git', 'archive', revision, 'game', 'source/remake',
                                   'tools/web-runtime', 'art/map-western-range-v1/manifest.json',
                                   'art/map-western-range-v2/manifest.json', 'art/map-western-range-v3/manifest.json',
                                   'art/map-western-range-v3/source/road-centers-before-junctions.png'],
                                  stdout=subprocess.PIPE) as git:
                subprocess.run(['tar', '-xf', '-', '-C', root], stdin=git.stdout, check=True)
                if git.wait():
                    raise RuntimeError('Cannot export ' + revision)
            # build_web checks each browser dependency against its pinned digest.
            package = Path('tools/web-runtime/node_modules/pyodide')
            shutil.copytree(package, root/package)
            env = dict(os.environ, GITHUB_SHA=revision, RUSTUP_TOOLCHAIN='1.93.0')
            subprocess.run([sys.executable, '-B', 'game/build_web.py', '--output',
                            out/('site-'+arm)], cwd=root, env=env, check=True,
                           stdout=subprocess.DEVNULL)
    result = identity(out)
    if result != json.loads((HERE/'builds.json').read_text()):
        raise RuntimeError('Static exports differ from the measured pair')
    print('Verified control and prototype in', out)


if __name__ == '__main__':
    export(Path(sys.argv[1]).resolve())
