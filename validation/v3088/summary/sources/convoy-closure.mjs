// Drive released controls against locally generated, public-safe campaign checkpoints.
import assert from 'node:assert/strict';
import {mkdir, readFile, writeFile} from 'node:fs/promises';
import {resolve, join} from 'node:path';
import {gunzipSync} from 'node:zlib';
import {chromium} from 'playwright';

const [url, commit, suite, destination, manifest] = process.argv.slice(2);
if (!/^[0-9a-f]{40}$/.test(commit) || !destination) throw Error('Expected URL COMMIT FIXED_SUITE OUTPUT');
const samples=manifest ? JSON.parse(await readFile(manifest,'utf8')) : [['188-167',188],['402-338',402],['402-353',402],['160-180',160],['1638-713',1638]];
await mkdir(destination,{recursive:true});
const browser=await chromium.launch({channel:'chromium'});
const results=[];
try {
  for (const [index,[name,id,turns=2]] of samples.entries()) {
    const mobile=index%2===1;
    const dir=join(suite,name);
    const [before, expect, first]=await Promise.all([
      readFile(join(dir,'before.json.gz')).then(gunzipSync),
      readFile(join(dir,'result.json'),'utf8').then(JSON.parse),
      readFile(join(dir,'browser.json'),'utf8').then(JSON.parse)]);
    const context=await browser.newContext({locale:mobile?'ja-JP':'zh-TW',hasTouch:mobile,isMobile:mobile,
      viewport:mobile?{width:390,height:844}:{width:1440,height:900}});
    try {
      const page=await context.newPage(), errors=[];
      page.on('pageerror',e=>errors.push(e.message));
      page.on('console',m=>{if(m.type()==='error')errors.push(m.text());});
      const manifest=await page.request.get(new URL('runtime/build.json?verify='+commit,url).href);
      assert.equal((await manifest.json()).commit,commit);
      await page.goto(url,{waitUntil:'domcontentloaded'});
      const events=page.locator('#event-dialog');
      await page.addLocatorHandler(events,async()=>{
        const skip=events.locator('[data-event-skip]');
        await (await skip.count()?skip:events.locator('[data-event-next]')).click();
      });
      await page.locator('#game-loading-start').click({timeout:180000});
      await page.waitForFunction(()=>typeof view!=='undefined' && view && !busy);
      const load=async(bytes,turn)=>{
        await page.locator('#load').click();
        const rev=await page.evaluate(()=>view.revision);
        await page.locator('#save-file').setInputFiles({name:'campaign.tk2.json',mimeType:'application/json',buffer:bytes});
        await page.waitForFunction(([r,t])=>!busy && !dialog.open && view.revision>r && view.game.turn===t,
          [rev,turn],{timeout:120000});
      };
      const snapshot=()=>page.evaluate(async id=>{
        const save=await request('/api/save'); const state=save.state, ext=state.extension;
        const c=ext.logistics.convoys.find(r=>r.id===id);
        return {checksum:save.checksum,turn:state.turn,locale:GameI18n.locale,
          movement:c?{target:c.target,owner:state.cities[c.target].owner,route:c.journeys.at(-1).quote.path,
              status:c.status,progress:c.journeys.at(-1).supply.route_days}:null,
          active:c?{officers:c.officers,cargo:c.cargo,bag:c.journeys.at(-1).supply.remaining}:null,
          orders:ext.strategic_granary.history.filter(r=>r.convoy_id===id && r.reason==='empty_closed')
            .map(o=>({status:o.status,city:o.reception,delivered:o.delivered_grain})),rng:state.rng};
      },id);
      await load(before,JSON.parse(before).state.turn);
      await page.locator('#observer-speed').selectOption('instant');
      const initial=await snapshot();
      assert(initial.active);
      const steps=[];
      for(let i=0;i<turns;i++){
        const turn=initial.turn+i;
        await page.locator('#observer-step').click({timeout:120000});
        await page.waitForFunction(t=>!busy && !observerYearSaving && view.game.turn===t+1,turn,{timeout:120000});
        const after=await snapshot(), wanted=expect.after[i];
        if(i===0) assert.equal(after.checksum,first.checksum);
        if(expect.checksums) assert.equal(after.checksum,expect.checksums[i]);
        if(expect.movement) assert.deepEqual(after.movement,expect.movement[i]);
        assert.deepEqual(after.rng,expect.rng[i]);
        assert.deepEqual(after.active,wanted?{officers:wanted.officers,cargo:wanted.cargo,bag:wanted.bag}:null);
        if(expect.posted.length) assert.deepEqual(after.orders,[{status:'settled',city:null,delivered:expect.initial.delivered.grain}]);
        const download=page.waitForEvent('download');
        await page.locator('#save').click({timeout:120000});
        const bytes=await readFile(await (await download).path());
        await load(bytes,after.turn);
        assert.deepEqual(await snapshot(),after);
        await writeFile(join(destination,name+'-step-'+(i+1)+'.json'),bytes);
        steps.push(after);
      }
      await page.locator('#observer-status').waitFor();
      assert((await page.title()).length>0);
      assert.equal(await page.locator('vite-error-overlay,nextjs-portal').count(),0);
      assert.deepEqual(errors,[]);
      if(index<2)await page.screenshot({path:resolve(destination,name+'.png')});
      results.push({name,id,commit,mobile,initial,steps,errors,title:await page.title()});
      await writeFile(join(destination,'checks.json'),JSON.stringify(results,null,2)+'\n');
    } finally { await context.close(); }
  }
} finally { await browser.close(); }
