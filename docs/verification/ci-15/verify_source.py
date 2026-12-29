"""Verify changes and quantify logical checkout bytes, using Git with sparse-checkout check-rules."""
from collections import Counter
import ast
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

git = os.environ.get('GIT_EXE','git')
here = Path(__file__).resolve().parent

def command(*args, **kwargs):
    return subprocess.check_output([git,*args],**kwargs)

def read(sha,name):
    return command('show',f'{sha}:{name}').decode()

def methods(source):
    return Counter((c.name, f.name) for c in ast.parse(source).body if isinstance(c,ast.ClassDef)
                   for f in c.body if isinstance(f,ast.FunctionDef) and f.name.startswith('test_'))

def sparse(files,patterns):
    with tempfile.NamedTemporaryFile('w') as file:
        file.write('\n'.join(patterns)+'\n')
        file.flush()
        paths = command('sparse-checkout','check-rules','-z','--no-cone','--rules-file',file.name,
                        input=b'\0'.join(files)+b'\0')
        return set(paths.rstrip(b'\0').split(b'\0'))

def measure(sha, workflow):
    files = {}
    for row in command('ls-tree','--full-tree','-rlz',sha).split(b'\0'):
        if not row:
            continue
        header,name=row.split(b'\t',1)
        if header.split()[1]==b'blob':
            files[name]=int(header.split()[-1])
    rules=workflow.split('RULE_PATHS: |',1)[1].split('    steps:',1)[0].split()
    lean=sparse(files,rules)
    scopes = {'lean': lean}
    for job in ('web-build','resupply-ui'):
        selected=workflow.split('\n  '+job+':\n',1)[1].split('sparse-checkout: |\n',1)[1].split('      - uses:',1)[0]
        scopes[job]=sparse(files,selected.split())
    with tempfile.TemporaryDirectory() as base:
        for name in ('tools/ci/test-groups.json','tools/ci/campaign-durations.json','tools/ci/run_campaign_tests.py'):
            dest=Path(base)/name
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_text(read(sha,name))
        (Path(base)/'tests').mkdir()
        for name in files:
            if name.startswith(b'tests/test_remake_') and name.endswith(b'.py'):
                (Path(base)/name.decode()).touch()
        code='import json,run_campaign_tests as r; print(json.dumps(r.lean_rule_shards()))'
        lanes=json.loads(subprocess.check_output([sys.executable,'-B','-c',code],cwd=Path(base)/'tools/ci'))
    sizes={k:sum(files[n] for n in group) for k,group in scopes.items()}
    sizes['full']=sum(files.values())
    total=sizes['lean']*len(lanes)+sizes['full']*(12-len(lanes))+sizes['web-build']+sizes['resupply-ui']
    return dict(logical_bytes=sizes,lean=lanes,total=total),scopes

def check(a,b):
    assert a=='d44d38f352e169ed5a101d9f1b31143ff014e1dd'
    assert command('rev-parse',b+'^^').decode().strip()==a
    assert command('rev-parse',b+'^').decode().strip()=='ae0d57a4a1deaf4309a4760ec2f6fdafe6e1346d'
    workflow='.github/workflows/web-checks.yml'
    tests='tests/test_remake_ci_shards.py'
    diff=set(command('diff','--name-only',a,b).decode().splitlines())
    assert diff=={workflow,tests,'docs/testing.md','tools/browser-tests/full-case-durations.json',
                  'tools/ci/run_campaign_tests.py','tools/ci/campaign-durations.json'},diff
    before,after=[methods(read(rev,tests)) for rev in (a,b)]
    assert not before-after and (after-before).total()==2
    old,new=[read(sha,workflow) for sha in (a,b)]
    additions=['        !/game/assets/map-detail/*.webp','        !/game/assets/event-scenes/*.webp',
               '        !/art/portraits/**/*.png','        !/art/map-*/**/*.png',
               '          # Archived white portraits are checked by the full campaign and source jobs.',
               '            !/game/assets/portraits/white/']
    assert old.splitlines()==[line for line in new.splitlines() if line not in additions]
    base,oldpaths=measure(a,old)
    dev,newpaths=measure(b,new)
    assert len(base['lean'])==7 and len(dev['lean'])==10
    removed={}
    for scope,files in oldpaths.items():
        assert newpaths[scope]<files
        lost=files-newpaths[scope]
        assert all(name.endswith((b'.png',b'.webp')) for name in lost)
        if scope!='lean':
            assert all(name.startswith(b'game/assets/portraits/white/') for name in lost)
        removed[scope]=len(lost)
    print(json.dumps(dict(base=base,candidate=dev,logical_bytes_saved=base['total']-dev['total'],
                          fewer_paths=removed),indent=2))

if __name__=='__main__':
    assert __debug__
    check(*sys.argv[1:])
