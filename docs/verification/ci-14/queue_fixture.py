"""Exercise real spawned workers and outcomes without running any game state."""
from pathlib import Path
import tempfile,sys,json,os,subprocess,shutil
with tempfile.TemporaryDirectory() as d:
    root=Path(d)
    tests=root/'tests'
    tests.mkdir()
    tool=root/'tools/ci'
    tool.mkdir(parents=True)
    cli=tool/'run_campaign_tests.py'
    shutil.copyfile('tools/ci/run_campaign_tests.py',cli)
    files={}
    for i in range(80):
        f=tests/f'test_remake_stub_{i:03}.py'
        f.write_text('import time,unittest\ndef load_tests(loader,tests,pattern):\n    return unittest.TestSuite([unittest.FunctionTestCase(lambda: time.sleep(.025))])\n')
        files[f.relative_to(root).as_posix()]={'tier':'full'}
    (tool/'test-groups.json').write_text(json.dumps(dict(schema='tk2-ci-python-groups-v1',modules=files)))
    (tool/'campaign-durations.json').write_text(json.dumps(dict(schema='tk2-campaign-module-durations-v1',backends={b:{k:20 for k in files} for b in ('python','rust')})))
    for broken in [False,True]:
        if broken:
            (tests/'test_remake_stub_000.py').write_text("raise ImportError('fail the assigned module')")
        result=subprocess.run([sys.executable,'-B',str(cli),'--shard','1','--shards','6','--workers','2','--timings','result.json'],cwd=root,capture_output=True,env=dict(os.environ,MARCH_CORE_BACKEND='rust'))
        out=json.loads((root/'result.json').read_bytes())
        assert result.returncode==int(broken) and out['passed']==(not broken)
        assert len(out['workers'])==2 and sum(w['cases'] for w in out['workers'])==16
        actual=sorted(file for w in out['workers'] for file in w['files'])
        assert len(set(actual))==16 and actual==sorted(out['files'])==sorted(out['module_ms'])
        print(dict(import_error=broken,passed=out['passed'],cases=16,by_worker=[w['cases'] for w in out['workers']]))
