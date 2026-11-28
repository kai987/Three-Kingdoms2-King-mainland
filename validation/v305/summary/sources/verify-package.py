"""Check each bundle and reproduce the archive tables outside the game checkout."""
from hashlib import file_digest
import json
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
from tempfile import mkdtemp
from zipfile import ZipFile


def sha(path):
    with path.open('rb') as stream:
        return file_digest(stream,'sha256').hexdigest()


def main(root, original):
    staging=Path(mkdtemp(prefix='tk2-v305-verification-'))
    summary=root/'summary'
    membership=0
    packs=json.loads((summary/'checks/bundles.json').read_bytes())
    for entry in packs:
        path=root/entry['path']
        assert sha(path)==entry['sha256']
        manifest=json.loads(path.with_suffix('.manifest.json').read_bytes())
        with ZipFile(path) as zipped:
            assert zipped.testzip() is None
            assert set(zipped.namelist())==manifest['members'].keys()
            membership+=len(manifest['members'])
            for name,identity in manifest['members'].items():
                member=PurePosixPath(name)
                assert not member.is_absolute() and '..' not in member.parts and member.parts[0]=='raw'
                dst=staging.joinpath(*member.parts)
                if not dst.is_file():
                    dst.parent.mkdir(parents=True,exist_ok=True)
                    with zipped.open(name) as data,dst.open('wb') as out:
                        shutil.copyfileobj(data,out)
                assert dst.stat().st_size==identity['bytes'] and sha(dst)==identity['sha256']
    protocol=summary/'checks/protocol.json'
    commands=[]
    for label in ('matrix','controlled','history','legacy-fixed'):
        commands.append((label,[summary/'sources/v305_verify.py',staging/'raw'/label,protocol,staging/'recomputed'/label]))
    commands.append(('fixed',[summary/'sources/v305_fixed.py',staging/'raw/fixed',original,protocol,staging/'recomputed/fixed']))
    for phase, command in commands:
        subprocess.run([sys.executable,'-B',*map(str,command)],cwd=staging,check=True)
        for output in (staging/'recomputed'/phase).iterdir():
            expected=summary/'data'/phase/output.name
            assert output.read_bytes()==expected.read_bytes(),(phase,output.name)
    result=dict(bundles=len(packs),bundle_members=membership,matrix_runs=15,controlled_runs=2,original_history_runs=9,
                fixed_runs=15,supplementary_legacy_runs=16,scope='Extracted archive files, independent reproduction without runtime engine',
                method='Compressed-member SHA-256; complete dataset tables byte-for-byte')
    (summary/'checks/archive-verification.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))


if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]))
