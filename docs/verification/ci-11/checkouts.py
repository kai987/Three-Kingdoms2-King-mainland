"""Reproduce sparse path sets with Git and empty blobs. No host files are changed."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ref = sys.argv[1] if len(sys.argv)>1 else 'abd236204cec4eaca9eaef3703a5064c20e54a48'
git = lambda *args: subprocess.check_output(['git', *args])
workflow = git('show', ref+':.github/workflows/web-checks.yml').decode()
files = {}
for record in git('ls-tree','--full-tree','-rlz',ref).split(b'\0'):
    if not record:
        continue
    metadata, path = record.split(b'\t',1)
    files[path.decode()] = int(metadata.split()[-1])
results={'full': dict(files=len(files),bytes=sum(files.values()))}
with tempfile.TemporaryDirectory() as temp:
    def fixture(*args, data=None):
        return subprocess.check_output(['git','-C',temp,*args],input=data)
    fixture('init','-q')
    sha=fixture('hash-object','-w','--stdin',data=b'').strip()
    index=b''.join(b'100644 '+sha+b'\t'+name.encode()+b'\0' for name in files)
    fixture('update-index','-z','--index-info',data=index)
    fixture('checkout-index','--all')
    fixture('-c','user.name=CI','-c','user.email=ci@example.invalid','-c','commit.gpgSign=false','commit','-qm','path inventory')
    for job in ('campaign-rules','web-build','resupply-ui'):
        config=workflow.split('\n  '+job+':\n',1)[1]
        marker='RULE_PATHS: |' if job=='campaign-rules' else 'sparse-checkout: |'
        lines=config.split(marker+'\n',1)[1].splitlines()
        indent=len(lines[0])-len(lines[0].lstrip())
        patterns=[]
        for line in lines:
            if not line.startswith(' '*indent):
                break
            patterns.append(line.strip())
        fixture('sparse-checkout','set','--no-cone','--stdin',data=('\n'.join(patterns)+'\n').encode())
        keep={s[2:] for s in fixture('ls-files','-t','-z').decode().split('\0') if s.startswith('H ')}
        missing=set(files)-keep
        if job=='campaign-rules':
            assert missing and all(p.startswith(('game/assets/map-426/','game/assets/loading/history/')) or
                (p.startswith('docs/verification/') and Path(p).suffix in {'.jpg','.png','.webp','.gpkg'}) for p in missing)
        else:
            assert not any(p.startswith(('game/','source/')) for p in missing)
        results[job]=dict(files=len(keep),bytes=sum(files[k] for k in keep),patterns=patterns)
print(json.dumps(results,indent=2))
