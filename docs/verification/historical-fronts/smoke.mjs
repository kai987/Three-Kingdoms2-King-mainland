// Use the production Python packager and the locally pinned Pyodide runtime.
import {execFileSync} from 'node:child_process';
import {mkdtempSync, readFileSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join, resolve, sep} from 'node:path';
import {loadPyodide} from '../../../tools/web-runtime/node_modules/pyodide/pyodide.mjs';

const temp = mkdtempSync(join(tmpdir(), 'fronts-'));
try {
  execFileSync('python3', ['-B', '-c', [
    'from game.build_web import python_bundle, Path',
    'import sys',
    'python_bundle(Path(sys.argv[1]))',
  ].join('\n'), temp]);
  const py = await loadPyodide({indexURL: resolve('tools/web-runtime/node_modules/pyodide') + sep});
  py.unpackArchive(new Uint8Array(readFileSync(join(temp, 'runtime/python.zip'))), 'zip', {extractDir: '/tk2'});
  py.FS.writeFile('/chibi.json', new Uint8Array(readFileSync('game/data/campaigns/208-10.json')));
  console.log('Pyodide', py.version);
  console.log(py.runPython(`
import sys, os, json
sys.path.insert(0, '/tk2/source')
os.environ['MARCH_CORE_BACKEND'] = 'python'
from remake.browser_runtime import BrowserRuntime
from remake.session import CampaignSession
from remake import historical_fronts
assert historical_fronts.__file__.startswith('/tk2/source/')
key = 'mainland208-10'
paths = {key: '/chibi.json'}
runtime = BrowserRuntime(paths, CampaignSession(list(paths.values()))._scenario_previews(), key)
def request(path, data=None):
    response = (runtime.dispatch_json(path) if data is None
                else runtime.dispatch_json(path, 'POST', json.dumps(data)))
    assert response['status'] == 200, (path, response['status'], response['body'][:100])
    return json.loads(response['body'])
def command(kind, **payload):
    return request('/api/command', dict(kind=kind, payload=payload, revision=runtime.session.revision))
def armies():
    report = request('/api/map-military?revision=' + str(runtime.session.revision))
    return {city: row['active'] for city, row in report['cities'].items() if city in expected}
expected = dict(nanjun=90000, yiling=6000, xiangyang=10000, yiyang=20000,
                wuchang=8000, chaisang=9000, qichun=12000, jiangxia=14000)
for city, amount in expected.items():
    preview = request(f'/api/city-preview?scenario={key}&city={city}')['city']
    assert sum(row['troops'] for row in preview['officers']) == amount
view = command('new', scenario=key, faction='wei', seed=2026)
assert view['catalog']['faction_resources']['wei']['troops'] == 254000
assert armies() == expected
save = request('/api/save?compact=1')
request('/api/load', dict(save=save, revision=runtime.session.revision))
assert armies() == expected and request('/api/save?compact=1') == save
json.dumps(dict(preview_new_map_and_reload=armies(), compact_checksum=save['checksum']), sort_keys=True)
`));
} finally {
  rmSync(temp, {recursive:true, force:true});
}
