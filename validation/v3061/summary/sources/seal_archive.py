"""Index the V3.0.6.1 supplement and validate SHA-256 on disk and in Git's index."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import subprocess


def safe_members(root):
    return sorted(p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file())


def digest(data):
    return sha256(data).hexdigest()


def git_member(root, key):
    path = root.relative_to(Path.cwd())/key
    return subprocess.check_output(['git','show',':'+path.as_posix()])


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('action',choices=('seal','verify','git-index'))
    args=p.parse_args()
    root=args.root.resolve()
    index='summary/checks/file-index.json'
    manifest='SHA256SUMS.txt'
    members=safe_members(root)
    assert all(not {'__pycache__', '.DS_Store'} & set(Path(f).parts) and not f.endswith('.pyc') for f in members)
    payload=[k for k in members if k not in (manifest,index)]
    rows={f:dict(sha256=digest((root/f).read_bytes()),bytes=(root/f).stat().st_size) for f in payload}
    if args.action=='seal':
        (root/index).write_text(json.dumps(dict(member_count=len(rows),members=rows),indent=2)+'\n',encoding='utf8')
        checks={f:r['sha256'] for f,r in rows.items()}|{index:digest((root/index).read_bytes())}
        (root/manifest).write_text(''.join(f'{h}  {f}\n' for f,h in sorted(checks.items())),encoding='utf8')
    recorded=json.loads((root/index).read_bytes())
    assert recorded['members']==rows and recorded['member_count']==len(payload)
    indexed={}
    for line in (root/manifest).read_text().splitlines():
        want, name = line.split('  ',1)
        assert name not in indexed and name!=manifest
        indexed[name]=want
    assert sorted(indexed)==sorted([*payload,index])
    for name, want in indexed.items():
        assert digest((root/name).read_bytes())==want,name
        if args.action=='git-index':
            assert digest(git_member(root,name))==want,name
    if args.action=='git-index':
        assert git_member(root,manifest)==(root/manifest).read_bytes()
    print(f'{len(indexed)} SHA-256 entries verified ({args.action})')


if __name__=='__main__':
    main()
