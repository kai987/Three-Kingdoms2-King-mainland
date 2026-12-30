"""Use the prior per-person receipt probe on the final game, comparing every observation."""
import gzip
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, 'tools/population-balance')
spec=importlib.util.spec_from_file_location('probe','tools/population-balance/trace.py')
probe=importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)
probe.run.PLAN['override']['realm_support']=True


def replay(raw, dest, case, seed):
    dest.mkdir(parents=True,exist_ok=True)
    target = dest/f'{case}-{seed}-23.json.gz'
    path = Path(str(seed))/'23'/(case+'.json.gz')
    doc = json.loads(gzip.decompress((raw/'3'/path).read_bytes()))
    assert doc['status']=='complete'
    for row in doc['rows']:
        del row['support']
    blob=json.dumps(doc, sort_keys=True, separators=(',',':')).encode()
    if target.exists():
        assert json.loads(gzip.decompress(target.read_bytes()))['verified']==sha256(blob).hexdigest()
        return
    with tempfile.TemporaryDirectory() as folder:
        root=Path(folder)
        expected=root/'observe'/path
        expected.parent.mkdir(parents=True)
        expected.write_bytes(gzip.compress(blob,mtime=0))
        probe.replay(root,case,seed,23)
        target.write_bytes((root/'traces'/target.name).read_bytes())


if __name__=='__main__':
    raw, dest = map(Path, sys.argv[1:3])
    cases = [('210-11',20810)]
    if '--all' in sys.argv or '--available' in sys.argv:
        import report
        rows=[]
        for case in report.CASES:
            for seed in report.PLAN['seeds']:
                doc,error=report.read(raw/'3'/str(seed)/'23'/(case+'.json.gz'),case,seed,23,180)
                if error and '--available' in sys.argv:
                    continue
                assert not error
                rate=report.payroll_rate(doc['rows'])
                for stage in (22,23):
                    old,reason=report.read(report.ARCHIVE/'raw/observe'/str(seed)/str(stage)/(case+'.json.gz'),
                                           case,seed,stage,180)
                    assert not reason
                    if rate-report.payroll_rate(old['rows'])>report.PLAN['economic']['arrearsPoints']:
                        cases.append((case,seed))
                        break
                rows.append(dict(case=case,seed=seed,unpaidPct=report.payroll_rate(doc['rows']),
                                 peak=max(r['peak'][0] for r in doc['rows'])))
        if '--all' in sys.argv:
            assert len(rows)==60
        for field in (('unpaidPct','peak') if len(rows)==60 else ()):
            worst=max(rows,key=lambda r:float(r[field]))
            cases.append((worst['case'],int(worst['seed'])))
    for case, seed in dict.fromkeys(cases):
        replay(raw, dest, case, seed)
