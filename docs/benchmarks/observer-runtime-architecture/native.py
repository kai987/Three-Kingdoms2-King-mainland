"""Native counterpart to the worker UTF-8 bridge. No socket or persistent service."""
import argparse
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
from time import perf_counter
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'source'))
from remake import ai_core, march_core, browser_runtime as br
from phases import Phases
from integrity import integrity


def runtime(export):
    manifest=json.loads((export/'runtime/engine-manifest.json').read_bytes())
    previews=manifest['previews']
    raw=gzip.decompress((export/previews['url']).read_bytes())
    assert sha256(raw).hexdigest()==previews['sha256']
    catalogs={r['id']: ROOT/r['path'].removeprefix('/tk2/') for r in manifest['catalogs']}
    return br.BrowserRuntime(catalogs,json.loads(raw),manifest['initial_scenario'])


def run(args):
    mode='python' if args.config=='C' else 'rust'
    os.environ['MARCH_CORE_BACKEND']=mode
    assert ai_core._web_call is None
    data=args.save.read_bytes()
    save=json.loads(data)
    before=perf_counter()
    # BrowserRuntime normally pins only march_core to Python. Select the native
    # mode for its two context entries without altering dispatch or game rules.
    with patch.object(br,'using_backend',lambda _:march_core.using_backend(mode)):
        rt=runtime(args.export)
        startup=(perf_counter()-before)*1000
        status=march_core.backend_status()
        assert status['engine']==mode and ai_core.enabled()==(mode=='rust')
        lib=ROOT/'build/march-core/libmarch_core.dylib'
        result=dict(config=args.config,mode=args.mode,input=sha256(data).hexdigest(),python=sys.version,
                    march=status,web_callback=False,rust_sha256=sha256(lib.read_bytes()).hexdigest() if mode=='rust' else None,
                    init_ms=startup,samples=[])
        if args.mode=='receipts':
            import runpy
            os.chdir(ROOT)
            p=ROOT/'tools/campaign-checkpoints'
            sys.path.insert(0,str(p))
            with march_core.using_backend(mode):
                result['receipts']=runpy.run_path(str(p/'verify-recovery-planning.py'))['page_receipts'](args.save.resolve(),1)
            return result
        if args.mode=='integrity':
            body=json.dumps(dict(save=save,revision=rt.session.revision),ensure_ascii=False,separators=(',',':'))
            assert rt.dispatch_shared_bytes('/api/load','POST',body,'')['status']==200
            result['integrity']=integrity(rt)
            result['peak_rss_bytes']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            return result
        prof=Phases() if args.mode=='phases' else None
        if prof:prof.active=False
        with subprocess.Popen(['node',str(HERE/'hydrate.cjs')],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as node:
            def accept(response):
                if response['status']!=200:raise RuntimeError(response['body'][:140])
                node.stdin.write(response['body']+b'\n')
                node.stdin.flush()
                return json.loads(node.stdout.readline())
            last=accept(rt.dispatch_shared_bytes('/api/state',known='scenarios-v1||'))
            for _ in range(3):
                body=json.dumps(dict(save=save,revision=rt.session.revision),ensure_ascii=False,separators=(',',':'))
                last=accept(rt.dispatch_shared_bytes('/api/load','POST',body,last['known']))
                turn=rt.session.game.state.turn
                body=json.dumps(dict(kind='observe_turn',payload={},revision=last['revision']),separators=(',',':'))
                start_calls=march_core.backend_status()['calls']
                if prof:prof.reset()
                start=perf_counter()
                response=rt.dispatch_shared_bytes('/api/command','POST',body,last['known'])
                ms=(perf_counter()-start)*1000
                timings=prof.stop() if prof else None
                calls=march_core.backend_status()['calls']-start_calls
                if mode=='python':assert calls==0
                last=accept(response)
                saved=rt.session.export_save()
                assert rt.session.game.state.turn==turn+1
                row=dict(turn=turn,engine_utf8_ms=ms,byte_count=len(response['body']),save=saved['checksum'],
                         view=last['view'],rng=saved['state']['rng'],native_calls=calls,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
                if timings:row['phases']=timings
                result['samples'].append(row)
            node.stdin.close()
            assert node.wait()==0
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('config',choices=['C','D'])
    parser.add_argument('save',type=Path)
    parser.add_argument('mode',choices=['timing','phases','receipts','integrity'])
    parser.add_argument('output',type=Path)
    parser.add_argument('--export',type=Path,default=ROOT/'build/runtime-architecture/control')
    args=parser.parse_args()
    args.output.write_text(json.dumps(run(args),separators=(',',':'))+'\n')
