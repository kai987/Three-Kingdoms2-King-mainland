"""Reproduce the successful and rejected input checks from tracked route sources."""
import json,subprocess,sys,tempfile,time
from pathlib import Path

ROOT=next(p for p in Path(__file__).resolve().parents if (p/'game/route_render_source.py').exists())
def show(sha,path):
    return subprocess.check_output(['git','show',sha+':'+path],cwd=ROOT)

def run(sha, stale):
    with tempfile.TemporaryDirectory() as directory:
        tree=Path(directory)
        names={'game/route_render_source.py'}
        for manifest in ['game/config/route-geometry.json','game/config/route-passages.json']:
            names.add(manifest)
            names.update(json.loads(show(sha,manifest))['sources'])
        for name in sorted(names):
            if not name.startswith('game/') or '..' in Path(name).parts:
                raise ValueError(name)
            dest=tree/name
            dest.parent.mkdir(exist_ok=True,parents=True)
            dest.write_bytes(show(sha,name))
        test='tests/test_remake_route_render_source.py'
        (tree/'tests').mkdir()
        (tree/test).write_bytes((ROOT/test).read_bytes())
        before=time.perf_counter()
        proc=subprocess.run([sys.executable,'-B','-m','unittest',
             'test_remake_route_render_source.RouteRenderSourceTests.test_current_projection_matches_exact_frozen_compiler_selection',
             'test_remake_route_render_source.RouteRenderSourceTests.test_current_passage_sources_match'],
             cwd=tree/'tests',capture_output=True,text=True)
        failure='Rendered timing geometry source differs: game/map-realms.js'
        if stale:
            assert proc.returncode == 1 and failure in proc.stderr and 'errors=1' in proc.stderr,proc.stderr
        else:
            assert proc.returncode == 0,proc.stderr
        return dict(commit=sha, files=len(names), exit=proc.returncode, error=failure if stale else None,
                    local_check_seconds=round(time.perf_counter()-before,3))

print(json.dumps([run('3ed4206ef54522dbb6400c36e742983555fed857',False),
                  run('28f0af5d42aeedb773cec1df9fcb92247520fc0b',True)],indent=2))
