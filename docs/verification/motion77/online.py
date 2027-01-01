"""Verify the deployed opening data and exercise menus on Pages in ephemeral contexts."""
import gzip, hashlib, json, pathlib, subprocess, sys

sha, release, out = sys.argv[1:]
base = 'https://kai987.github.io/Three-Kingdoms2-King-mainland/'
manifest = json.loads((pathlib.Path(release) / 'runtime/build.json').read_bytes())
assert manifest['commit'] == sha
for name in ('browser-engine-worker.js', 'court.css', 'strategy.js', 'realm-management.js', 'dialogue.js',
             'runtime/engine-manifest.json','runtime/opening-view.json.gz'):
    url = base + name + '?v=' + sha
    raw = subprocess.check_output(['curl','-fsS','--max-time','55','--retry','3',url])
    digest = hashlib.sha256(raw).hexdigest()
    assert digest == manifest['files'][name]['sha256'], name
    print(name, len(raw), digest, flush=True)
    if name.endswith('manifest.json'):
        engine = json.loads(raw)
        assert engine['build_commit'] == sha
    if name.endswith('gz'):
        state = gzip.decompress(raw)
        assert hashlib.sha256(state).hexdigest() == engine['opening_view']['sha256']
        view = json.loads(state)['view']
        assert view['game'] is None and view['revision'] == 0
# Run exactly the local menu suite, changing only the site and module import path.
suite = pathlib.Path('tools/motion77/menus.cjs').read_text()
assert "'http://127.0.0.1:'+port+'/#court'" in suite
suite = suite.replace("'http://127.0.0.1:'+port+'/#court'", repr(base+'?v='+sha+'#court'))
suite = suite.replace('../browser-tests/node_modules/', './tools/browser-tests/node_modules/')
pathlib.Path(out).mkdir(parents=True,exist_ok=True)
subprocess.run(['node','-',out,'0'],input=suite.encode(),check=True)
