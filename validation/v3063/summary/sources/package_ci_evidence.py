"""Archive the downloaded GitHub receipts and text job logs, with SHA-256 verification."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path)
    p.add_argument('zip',type=Path)
    p.add_argument('manifest',type=Path)
    a=p.parse_args()
    selected={'github-run.json','github-artifacts.json','node-test-files.txt',
              'collected-job-excerpts.log','resupply.log','expected-scope.json'}
    roots={'jobs','test-plan','verified','browser-summary','campaign-timings','soak','soak-parity'}
    files=[]
    for f in sorted(a.input.rglob('*')):
        if f.is_file():
            rel=f.relative_to(a.input)
            if rel.parts[0] in roots or rel.as_posix() in selected:
                assert f.suffix in ('.json','.txt','.log','.md'),rel
                files.append((rel.as_posix(),f))
    assert selected<={name for name,_ in files} and files
    run=json.loads((a.input/'github-run.json').read_bytes())
    assert run['conclusion']=='success'
    expected={}
    with ZipFile(a.zip,'w',compression=ZIP_DEFLATED,compresslevel=8) as z:
        for name,path in files:
            content=path.read_bytes()
            z.writestr(name,content)
            expected[name]=dict(bytes=len(content),sha256=sha256(content).hexdigest())
    with ZipFile(a.zip) as z:
        assert z.testzip() is None and set(z.namelist())==set(expected) and len(z.namelist())==len(expected)
        for name, row in expected.items():
            content=z.read(name)
            assert (len(content),sha256(content).hexdigest())==(row['bytes'],row['sha256']),name
    a.manifest.write_text(json.dumps(dict(github_run=run['databaseId'],attempt=run['attempt'],head=run['headSha'],
        archive=a.zip.name,sha256=sha256(a.zip.read_bytes()).hexdigest(),members=expected),
        ensure_ascii=False,indent=2)+'\n')
    print('Verified',len(expected),'GitHub receipt files')


if __name__=='__main__':
    main()
