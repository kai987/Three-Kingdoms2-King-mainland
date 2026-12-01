"""Verify file inventory and independently rebuild the tables with the fixed development checkout."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

def verify(root,dev):
    files={p.relative_to(root).as_posix():p for p in root.rglob('*') if p.is_file()}
    checksum=files.pop('SHA256SUMS')
    pairs=[line.split('  ',1) for line in checksum.read_text().splitlines()]
    assert len(pairs)==len(files)==len({p for _,p in pairs})
    for digest,name in pairs:
        assert hashlib.sha256(files[name].read_bytes()).hexdigest()==digest,name
    index=files.pop('file-index.csv')
    rows=list(csv.DictReader(index.open()))
    assert len(rows)==len(files)==len({r['path'] for r in rows})
    assert all(files[r['path']].stat().st_size==int(r['bytes']) for r in rows)
    info=json.loads(files['summary/checks/source-identity.json'].read_bytes())
    current=subprocess.check_output(['git','-C',str(dev),'rev-parse','HEAD'],text=True).strip()
    assert current==info['development'],(current,info['development'])
    sys.path[:0]=[str(dev/'tools/economy-balance'),str(dev/'tests'),str(dev/'source')]
    from v3074_report import report
    from v3074_protocol import get
    from v3074_boundaries import evaluate
    from test_remake_personnel_competition import fixture_catalog
    raw=root/'raw'
    with TemporaryDirectory() as tmp:
        out=Path(tmp);report(raw,out)
        for rebuilt in out.iterdir():
            assert rebuilt.read_bytes()==files['summary/data/'+rebuilt.name].read_bytes(),rebuilt.name
    from join_receipts import join
    assert join(raw,None)==get(files['summary/data/call-and-custody-links.json'])
    buy4=get(next((raw/'controlled').glob('*-buy4.json.gz')))
    assert evaluate(buy4['snapshots'][0],fixture_catalog(4))==get(files['summary/data/static-boundaries.json'])
    from guard_probes import probes
    assert probes(fixture_catalog(4),buy4['snapshots'][0]['world'])==get(files['summary/data/guard-negative-results.json'])
    print('Verified',len(pairs),'member checksums and recomputed decision tables.')
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dev',type=Path,required=True)
    args=parser.parse_args();verify(Path(__file__).resolve().parents[2],args.dev.resolve())
