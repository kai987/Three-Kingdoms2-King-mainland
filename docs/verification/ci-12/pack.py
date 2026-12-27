from pathlib import Path
from time import perf_counter, process_time
import hashlib,zipfile,json,sys,tempfile
root=Path(sys.argv[1]); assert (root/'runtime/build.json').is_file()
paths=sorted(f for f in root.rglob('*') if f.is_file())
expected={f.relative_to(root).as_posix():hashlib.file_digest(f.open('rb'),'sha256').hexdigest() for f in paths}
def bench(level):
    archive=Path(tmp)/'compression.zip'
    start,cpu=perf_counter(),process_time()
    method=zipfile.ZIP_DEFLATED if level else zipfile.ZIP_STORED
    with zipfile.ZipFile(archive,'w',compression=method,compresslevel=level) as writer:
        for f in paths: writer.write(f,f.relative_to(root))
    write,c=perf_counter()-start,process_time()-cpu
    start,cpu=perf_counter(),process_time()
    with zipfile.ZipFile(archive) as reader:
        assert reader.namelist()==list(expected)
        for key,value in expected.items():
            with reader.open(key) as stream:assert hashlib.file_digest(stream,'sha256').hexdigest()==value
    print(json.dumps(dict(level=level,files=len(paths),size=archive.stat().st_size,write_s=write,write_cpu=c,read_verify_s=perf_counter()-start,read_verify_cpu=process_time()-cpu)),flush=True)
with tempfile.TemporaryDirectory() as tmp:
    for level in [6,0,0,6]:bench(level)
