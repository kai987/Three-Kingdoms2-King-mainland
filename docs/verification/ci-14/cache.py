"""Measure command-line fixture imports and check byte-for-byte save generation."""
import json, os, subprocess, sys, tempfile, time, hashlib
from pathlib import Path
def call(args, env):
    t=time.perf_counter()
    out=subprocess.check_output([sys.executable,*args],env=env)
    return round(time.perf_counter()-t,4), out
with tempfile.TemporaryDirectory() as tmp:
    plain=dict(os.environ,PYTHONPATH='source')
    plain.pop('PYTHONPYCACHEPREFIX',None)
    local=dict(plain,PYTHONPYCACHEPREFIX=tmp)
    prep,_=call(['-m','compileall','-q','--invalidation-mode','checked-hash','source/remake'],local)
    meta={'compile_s':prep,'import_s':[]}
    args=['-B','-c','from remake.campaign import verified_save_content, digest']
    for i in range(3):
        row={}
        for group,env in [('plain',plain),('job',local)][::(-1 if i%2 else 1)]:
            row[group]=call(args,env)[0]
        meta['import_s'].append(row)
    test=['-B','tests/browser_deployment_fixture.py']
    a,control=call(test,plain)
    b,compiled=call(test,local)
    assert control==compiled
    assert len(json.loads(control))==2
    meta.update(fixture_s=[a,b],fixture_sha256=hashlib.sha256(control).hexdigest())
    # Equal size and modification time must still reject stale bytecode.
    f=Path(tmp)/'fixture.py'
    f.write_text('print(0)')
    stamp=f.stat()
    call(['-m','compileall','-q','--invalidation-mode','checked-hash',str(f)],local)
    f.write_text('print(1)')
    os.utime(f,ns=(stamp.st_atime_ns,stamp.st_mtime_ns))
    assert call(['-B','-c',f'import sys;sys.path.insert(0,{tmp!r});import fixture'],local)[1]==b'1\n'
    print(json.dumps(meta,indent=2))
