"""Run within each isolated source archive against its shipped preview payload."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys

from remake.browser_runtime import BrowserRuntime
from remake.view_transport import encoding_response


def containers(value, seen):
    if not isinstance(value,(dict,list)) or id(value) in seen:
        return
    seen.add(id(value))
    for child in value.values() if isinstance(value,dict) else value:
        containers(child,seen)


def digest(rows):
    return sha256(json.dumps(rows,ensure_ascii=False,allow_nan=False).encode()).hexdigest()


def run(site):
    meta=json.loads((site/'runtime/engine-manifest.json').read_bytes())
    index=meta['previews']
    payload=gzip.decompress((site/index['url']).read_bytes())
    assert sha256(payload).hexdigest()==index['sha256']
    paths={c['id']:Path.cwd()/c['path'].removeprefix('/tk2/') for c in meta['catalogs']}
    runtime=BrowserRuntime(paths,json.loads(payload),meta['initial_scenario'])
    session=runtime.session
    with session.lock,encoding_response():
        first=session._scenario_previews()
        second=session._scenario_previews()
        a,b=set(),set()
        containers(first,a)
        containers(second,b)
        rows=digest(first)
        assert rows==digest(second)
        fields={}
        for key in sorted(first[0]):
            ids=set()
            for row in first:
                containers(row.get(key),ids)
            fields[key]=len(ids)
    outside=session._scenario_previews()
    assert outside is not first and rows==digest(outside)
    full=runtime.dispatch_json('/api/state')
    assert full['status']==200
    return dict(revision=meta['build_commit'],input=index['sha256'],scenarios=len(first),
                preview=rows,state=sha256(full['body'].encode()).hexdigest(),
                containers=len(a),fresh_on_second=len(b-a),fields=fields)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),indent=2))
