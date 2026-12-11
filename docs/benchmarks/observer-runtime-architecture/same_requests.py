"""Replay an ordered WASM request stream in a fresh native Rust ABI instance."""
import ctypes
import json
from pathlib import Path
import sys
from time import perf_counter
from remake import march_core

trace=json.loads(Path(sys.argv[1]).read_bytes())
lib=march_core._load()
ops={}
for request,expected,active in trace:
    name=json.loads(request)['op']
    t=perf_counter()
    raw=request.encode()
    ptr=lib.march_alloc(len(raw))
    if not ptr:raise MemoryError
    output=0
    size=0
    try:
        ctypes.memmove(ptr,raw,len(raw))
        start=perf_counter()
        output=lib.march_call(ptr,len(raw))
        core=perf_counter()-start
        size=lib.march_result_len()
        result=ctypes.string_at(output,size).decode()
    finally:
        if output and size:lib.march_free(output,size)
        lib.march_free(ptr,len(raw))
    total=perf_counter()-t
    if expected!=result:raise ValueError('Native replay disagreed on '+name)
    if active:
        row=ops.setdefault(name,[0,0.,0.])
        row[0]+=1;row[1]+=core*1000;row[2]+=total*1000
print(json.dumps(ops))
