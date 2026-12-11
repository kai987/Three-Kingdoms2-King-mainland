"""Native CPython recovery instrumentation at the public BrowserRuntime command boundary."""
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'observer-runtime-architecture'))
from native import runtime, march_core
from runpy import run_path

save_path, export, output, *override = sys.argv[1:]
save_bytes = Path(save_path).read_bytes()
game = runtime(Path(export))
prof = run_path(override[0] if override else HERE/'profile.py')['RecoveryProfile']()
samples = []
with march_core.using_backend('python'):
    for _ in range(3):
        def dispatch(path, data):
            body=json.dumps(dict(revision=game.session.revision,**data),ensure_ascii=False,separators=(',',':'))
            res=game.dispatch_shared_bytes('/api/'+path,'POST',body,'')
            assert res['status']==200,(res['status'],res['body'][:300])
        dispatch('load',dict(save=json.loads(save_bytes)))
        prof.reset()
        start=perf_counter()
        dispatch('command',dict(kind='observe_turn',payload={}))
        ms=(perf_counter()-start)*1000
        saved=game.session.export_save()
        samples.append(dict(ms=ms,save=saved['checksum'],rng=saved['state']['rng'],**prof.finish()))
    identity=dict(python=sys.version,march=march_core.backend_status())
Path(output).write_text(json.dumps(dict(input=hashlib.sha256(save_bytes).hexdigest(),identity=identity,samples=samples),separators=(',',':'))+'\n')
