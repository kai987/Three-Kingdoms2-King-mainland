"""Expand the original connected-trip source, with the original stdlib-only extractor."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ARCHIVE = 'a0f61424781a282bacded6b5f4318c3e4ded133b'
ROOT = Path(__file__).resolve().parents[3]
INPUTS = ('game/trip_kernel.pyx', 'game/prepare_trip_kernel.py',
          'source/remake/winter_forecast.py', 'docs/benchmarks/observer-cython-pilot/pyproject.toml')


def generate():
    with TemporaryDirectory() as temporary:
        tree = Path(temporary)
        hashes = {}
        for name in INPUTS:
            data = subprocess.check_output(['git','show',f'{ARCHIVE}:{name}'],cwd=ROOT)
            path = tree/name
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(data)
            hashes[name] = hashlib.sha256(data).hexdigest()
        stage = tree/'stage'
        subprocess.run([sys.executable,'-B',str(tree/INPUTS[1]),str(stage)],check=True)
        header, source = (stage/'remake/_trip_kernel.pyx').read_bytes().split(b'\n',1)
        marker = b'include "trip_physics.pxi"\n'
        if not header.startswith(b'# cython:') or source.count(marker)!=1:
            raise ValueError('Unexpected archived module layout')
        physics = (stage/'remake/trip_physics.pxi').read_bytes()
        module = source.replace(marker,physics)
        compile(module,'trip_layout.py','exec')
        return module,dict(reference=ARCHIVE,inputs=hashes,expanded_include_sha256=hashlib.sha256(physics).hexdigest(),
                           module_sha256=hashlib.sha256(module).hexdigest())


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    data,record=generate()
    args.output.write_bytes(data)
    print(json.dumps(record,indent=2))
