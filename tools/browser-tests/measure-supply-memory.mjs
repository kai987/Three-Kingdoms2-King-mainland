// Desktop/touch diagnostic run, separate from uninstrumented turn timings.
import {execFile} from 'node:child_process';
import {readFile} from 'node:fs/promises';
import {promisify} from 'node:util';
import {chromium} from 'playwright';
import {heapReader} from './observer-heap-reader.mjs';
import {roleSample} from './observer-rss.mjs';

const [url,largeFile,otherFile,device='desktop',count='100',option]=process.argv.slice(2);
const processSamples=option==='--process-detail' ? [] : undefined;
if (option && !processSamples) throw Error('Unknown memory probe option');
if (!otherFile || !['localhost','127.0.0.1'].includes(new URL(url).hostname) ||
    !['desktop','touch'].includes(device) || !Number.isSafeInteger(Number(count)) || Number(count)<1)
  throw Error('Expected local URL, two saves, device and number of turns');
const [large,other]=await Promise.all([largeFile,otherFile].map(file=>readFile(file,'utf8')));
if(JSON.parse(large).scenario===JSON.parse(other).scenario) throw Error('Scenario switch required');
const exec=promisify(execFile);
const browser=await chromium.launch({channel:'chromium'});
try {
  const cdp=await browser.newBrowserCDPSession();
  const page=await browser.newPage(device==='touch'?{hasTouch:true,isMobile:true,viewport:{width:412,height:915}}:{});
  const gc=`import gc, time
from remake import winter_forecast as _winter
def _memory_counts():
    sections = getattr(_winter, '_whole_sections', None)
    return dict(tracked=len(gc.get_objects()), forecast_caches=_winter.cache_stats(),
                whole_sections=sections.cache_info()._asdict() if sections else None)
_probe_gc = [0, 0., 0.]
def _watch_gc(phase, info):
    if phase == 'start':
        _probe_gc[2] = time.perf_counter()
    else:
        _probe_gc[0] += 1
        _probe_gc[1] += (time.perf_counter() - _probe_gc[2]) * 1000
gc.callbacks.append(_watch_gc)`;
  await page.route('**/browser-engine-worker.js*', async route=>{
    const response=await route.fetch(),source=await response.text();
    const marker="booting=false;self.postMessage({type:'ready'";
    const transfer="self.postMessage({type:'response',id:message.id,status:value.status,body:buffer},[buffer]);";
    if(!source.includes(marker)||!source.includes(transfer))throw Error('Worker probe boundary changed');
    const hooks='self.replyBuffers=[0,0,0];py.runPython('+JSON.stringify(gc)+');'+
      'self.probeMemory=()=>({python:JSON.parse(py.runPython("json.dumps(_memory_counts())")),heap:py._module.HEAPU8.buffer.byteLength,gc:JSON.parse(py.runPython("json.dumps(_probe_gc[:2])")),buffers:[...self.replyBuffers]});';
    await route.fulfill({response,body:source.replace(marker,hooks+marker)
      .replace(transfer,'self.replyBuffers[0]++;self.replyBuffers[1]+=buffer.byteLength;'+transfer+
                        'if(buffer.byteLength)self.replyBuffers[2]++;')});
  });
  async function rss(label){
    const {processInfo}=await cdp.send('SystemInfo.getProcessInfo');
    const ids=processInfo.map(proc=>proc.id).filter(id=>id>0);
    if (processSamples) {
      const {stdout}=await exec('ps',['-o','pid=,rss=','-p',ids.join(',')]);
      const sample=roleSample(processInfo,stdout);
      processSamples.push({label,ms:Math.round(performance.now()),...sample});
      return sample.bytes;
    }
    const {stdout}=await exec('ps',['-o','rss=','-p',ids.join(',')]);
    return stdout.trim().split(/\s+/).reduce((sum,kib)=>sum+1024*Number(kib),0);
  }
  const coldRss=await rss('cold'),start=performance.now();
  await page.goto(url);
  await page.locator('#game-loading-start').click({timeout:180000});
  await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
  const startupMs=performance.now()-start;
  const worker=page.workers().find(w=>w.url().includes('browser-engine-worker'));
  const readHeap = await heapReader(page, cdp, worker);
  const snapshots=[];
  async function record(label){
    const {jsMainUsed,jsWorkerUsed}=await readHeap();
    snapshots.push({label,rss:await rss(label),jsMainUsed,jsWorkerUsed,...await worker.evaluate(()=>self.probeMemory()),
      turn:await page.evaluate(()=>view.game?.turn??null)});
  }
  async function restore(bytes){
    if(!await page.evaluate(data=>loadSave(data),bytes))throw Error('Save rejected');
  }
  await record('ready');await restore(large);
  await page.locator('#observer-speed').selectOption('instant');
  await record('restored');
  const peaks=[];
  for(let i=1;i<=Number(count);i++){
    const label='command-'+i;
    let peak=await rss(label),finished=false;
    const polling=(async()=>{
      while(!finished){
        peak=Math.max(peak,await rss(label));
        await new Promise(resolve=>setTimeout(resolve,200));
      }
    })();
    try{
      const advanced=await page.evaluate(async()=>{
        const before=view.game.turn;
        return await command('observe_turn')&&view.game.turn===before+1;
      });
      if(!advanced)throw Error('Observer did not advance at sample '+i);
    }finally{finished=true;await polling;}
    peaks.push(peak);await record('turn-'+i);
  }
  const expected=await page.evaluate(async()=>(await request('/api/save')).checksum);
  const saved=await page.evaluate(async()=>JSON.stringify(await request('/api/save?compact=1')));
  for(let i=1;i<=3;i++){await restore(saved);await record('reload-'+i);}
  await restore(other);await record('other-scenario');
  await restore(saved);await record('restored-original');
  const checksum=await page.evaluate(async()=>(await request('/api/save')).checksum);
  if(checksum!==expected)throw Error('Round trip diverged');
  console.log(JSON.stringify({browser:browser.version(),device,coldRss,startupMs,snapshots,peaks,checksum,processSamples}));
}finally{await browser.close();}
