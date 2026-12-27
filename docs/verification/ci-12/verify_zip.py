"""Use the normal Pages verification code on a locally stored artifact."""
import hashlib,sys,zipfile,json,tempfile
from pathlib import Path
sys.path.insert(0, 'tools/ci')
from verified_web import verify_archive
folder=Path(sys.argv[1])
build=json.loads((folder/'runtime/build.json').read_bytes())
with tempfile.TemporaryDirectory() as temp:
    path=Path(temp)/'stored.zip'
    with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_STORED) as z:
        for f in sorted(folder.rglob('*')):
            if f.is_file(): z.write(f,f.relative_to(folder))
    with path.open('rb') as f:
        digest=hashlib.file_digest(f,'sha256').hexdigest()
    record=dict(commit=build['commit'],content_sha256=build['content_sha256'],archive_sha256=digest)
    verified=verify_archive(record,path,Path(temp)/'unpacked')
    assert verified==build
    print(json.dumps(dict(files=len(build['files']),stored_bytes=path.stat().st_size,**record)))
