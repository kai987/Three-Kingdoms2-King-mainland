"""Diagnose the turn-181 projection-count difference with separate native processes."""
from pathlib import Path
import json
import sys

from remake import ai_core, march_core, winter_forecast
from scout import measure

if __name__=='__main__':
    root = Path(sys.argv[1])
    mode = sys.argv[2]
    assert mode in ('fresh','clear','warm')
    lib = march_core._load()
    ai_core.install_web(lambda raw:march_core._call_bytes(lib,raw.encode()).decode())
    with march_core.using_backend('python'):
        if mode!='fresh':
            for t in (736,721):
                measure(root,t)
        if mode=='clear':
            winter_forecast._route.cache_clear()
        cache = winter_forecast._route.cache_info
        before = cache()._asdict()
        result = measure(root,181)
        after = cache()._asdict()
        print(json.dumps(dict(mode=mode,before=before,after=after,result=result),separators=(',',':')))
