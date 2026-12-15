// One fresh Chromium per sample or 30 uninterrupted turns. Only one final digest.
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {createRequire} from 'node:module';
const {chromium}=createRequire(new URL('../../../tools/browser-tests/package.json',import.meta.url))('playwright');
const [url,file,mode]=process.argv.slice(2);
assert.equal(new URL(url).hostname,'127.0.0.1');
assert(['cold','continuous'].includes(mode));
const bytes=await readFile(file),input=createHash('sha256').update(bytes).digest('hex');
const browser=await chromium.launch({channel:'chromium'});
try {
  const page=await browser.newPage();
  await page.goto(url);
  await page.locator('#game-loading-start').click({timeout:180000});
  await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
  assert(await page.evaluate(save=>loadSave(save),bytes.toString('utf8')));
  await page.locator('#observer-speed').selectOption('instant');
  const rows=[];
  for(let i=0;i<(mode==='cold'?1:30);i++){
    rows.push(await page.evaluate(async()=>{
      const turn=view.game.turn,start=performance.now();
      if(!await command('observe_turn')||view.game.turn!==turn+1)throw Error('Turn failed');
      return {turn,ms:performance.now()-start};
    }));
  }
  const end=await page.evaluate(async()=>{
    const canonical=JSON.stringify(view,(_,v)=>v&&typeof v==='object'&&!Array.isArray(v)
      ? Object.fromEntries(Object.keys(v).sort().map(key=>[key,v[key]])):v);
    const hash=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(canonical));
    const s=await request('/api/save');
    return {save:s.checksum,rng:s.state.rng,view:Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,'0')).join('')};
  });
  console.log(JSON.stringify({browser:browser.version(),input,rows,end}));
} finally {await browser.close();}
