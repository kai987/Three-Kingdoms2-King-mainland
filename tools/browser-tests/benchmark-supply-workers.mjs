// Replay independent searches from one live observer turn on one and two workers.
import {readFile} from 'node:fs/promises';
import {chromium} from 'playwright';

const [url, file] = process.argv.slice(2);
if (!url || !file || !['localhost', '127.0.0.1'].includes(new URL(url).hostname))
  throw Error('Usage: node benchmark-supply-workers.mjs LOCAL_GAME_URL SAVE_JSON');

const browser = await chromium.launch({channel: 'chromium'});
try {
  const page = await browser.newPage();
  await page.route('**/browser-engine-worker.js*', async route => {
    const response = await route.fetch();
    const source = await response.text();
    const marker = "booting=false;self.postMessage({type:'ready'";
    if (!source.includes(marker)) throw Error('Worker startup boundary changed');
    const capture = `
from remake import ai_core
_graphs = []
_original = ai_core._web_request
def _measure_request(**payload):
    if payload['op'] == 'supply_forest':
        _graphs.append(payload)
    return _original(**payload)
ai_core._web_request = _measure_request
`;
    const install = 'py.runPython('+JSON.stringify(capture)+');self.graphs=()=>py.runPython("json.dumps(_graphs)");self.clearGraphs=()=>py.runPython("_graphs.clear()");';
    await route.fulfill({response, body: source.replace(marker, install + marker)});
  });
  await page.goto(url);
  await page.locator('#game-loading-start').click({timeout: 180000});
  await page.waitForFunction(() => typeof view !== 'undefined' && view && !busy);
  if (!await page.evaluate(save => loadSave(save), await readFile(file, 'utf8')))
    throw Error('Save rejected');
  await page.locator('#observer-speed').selectOption('instant');
  const engine = page.workers().find(w => w.url().includes('browser-engine-worker.js'));
  await engine.evaluate(() => self.clearGraphs());
  if (!await page.evaluate(() => command('observe_turn'))) throw Error('Observer command failed');
  const requests = JSON.parse(await engine.evaluate(() => self.graphs()));
  if (!requests.length) throw Error('No paired searches in this turn');
  const result = await page.evaluate(async requests => {
    const base = new URL('.', location.href);
    const source = `importScripts(${JSON.stringify(new URL('march-abi.js',base).href)});
      let solve;
      onmessage=async ({data})=>{
        if(!solve){
          const {instance}=await WebAssembly.instantiateStreaming(fetch(${JSON.stringify(new URL('wasm/march_core.wasm',base).href)}),{});
          solve=Tk2MarchABI.createRawClient(instance);postMessage(null);return;
        }
        const reply=JSON.parse(solve(JSON.stringify(data)));
        if(!reply.ok)throw Error(reply.error);
        postMessage(reply.value);
      };`;
    const start = performance.now();
    const script = URL.createObjectURL(new Blob([source], {type:'text/javascript'}));
    const pool = [new Worker(script), new Worker(script)];
    const run = (worker, data) => new Promise((resolve, reject) => {
      worker.onmessage = event => resolve(event.data);
      worker.onerror = event => reject(Error(event.message));
      worker.postMessage(data);
    });
    try {
      await Promise.all(pool.map(worker => run(worker, null)));
      const boot = performance.now() - start;
      const times = [];
      let expected;
      for (let i = 0; i < 14; i++) {
        for (const n of (i % 2 ? [1,2] : [2,1])) {
          const before = performance.now();
          const answers = [];
          for (const q of requests) {
            const width = Math.ceil(q.sources.length / n);
            const parts = await Promise.all(pool.slice(0,n).map((worker,j) =>
              run(worker, {...q,sources:q.sources.slice(j*width,(j+1)*width)})));
            answers.push(parts.flat());
          }
          times.push({n,ms:performance.now()-before});
          const value = JSON.stringify(answers);
          if (expected === undefined) expected = value;
          if (expected !== value) throw Error('Different predecessor trees');
        }
      }
      return {boot,requests:requests.length,times};
    } finally {
      pool.forEach(w => w.terminate());
      URL.revokeObjectURL(script);
    }
  }, requests);
  console.log(JSON.stringify(result));
} finally {
  await browser.close();
}
