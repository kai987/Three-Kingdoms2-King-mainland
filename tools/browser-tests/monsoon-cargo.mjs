// Verify visible quotes with the published worker and authentic original saves.
import assert from 'node:assert/strict';
import {mkdir,readFile,writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {gunzipSync} from 'node:zlib';
import {chromium} from 'playwright';

const [url,commit,inputs,out,followupMode]=process.argv.slice(2);
await mkdir(out,{recursive:true});
const browser=await chromium.launch({channel:'chromium'});
const checks=[];
try {
  for(const mobile of [false,true]){
    const locale=mobile?'ja':'zh-Hant';
    const context=await browser.newContext({locale:mobile?'ja-JP':'zh-TW',hasTouch:mobile,isMobile:mobile,
      viewport:mobile?{width:390,height:844}:{width:1440,height:900}});
    try {
      const page=await context.newPage(),errors=[];
      page.on('pageerror',e=>errors.push(e.message));
      page.on('console',msg=>{if(msg.type()==='error')errors.push(msg.text());});
      const build=await page.request.get(new URL('runtime/build.json?verify='+commit,url).href);
      assert.equal((await build.json()).commit,commit);
      await page.goto(url,{waitUntil:'domcontentloaded'});
      const event=page.locator('#event-dialog[open]');
      await page.addLocatorHandler(event,async()=>{
        const skip=event.locator('[data-event-skip]');
        await (await skip.count()?skip:event.locator('[data-event-next]')).click();
      });
      await page.locator('#game-loading-start').click({timeout:180000});
      await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
      await page.locator('#setup-experiments > summary').click();
      assert.equal(await page.locator('#monsoon-cargo-option').isChecked(),false);
      const followup=page.locator('#monsoon-followup-option');
      if(followupMode==='followup'){
        assert.equal(await followup.isChecked(),false);
        assert.equal(await followup.isDisabled(),true);
      }
      await page.locator('#monsoon-cargo-option').check();
      if(followupMode==='followup')await followup.check();
      await page.locator('#begin').click();
      await page.waitForFunction(()=>!busy&&view.game?.extension?.monsoon_cargo_rules_version===3089,null,{timeout:90000});
      if(followupMode==='followup'){
        const enabled=await page.evaluate(async()=> (await request('/api/save')).state.extension.monsoon_followup_rules_version);
        assert.equal(enabled,30810);
      }
      const fingerprint=()=>page.evaluate(async()=>{const s=await request('/api/save');return [s.checksum,s.state.rng];});
      async function load(name){
        if(await page.locator('#dialog[open]').count())await page.keyboard.press('Escape');
        const bytes=gunzipSync(await readFile(join(inputs,name+'.json.gz')));
        const turn=JSON.parse(bytes).state.turn;
        const rev=await page.evaluate(()=>view.revision);
        await page.locator('#load').click();
        await page.locator('#save-file').setInputFiles({name:'campaign.tk2.json',mimeType:'application/json',buffer:bytes});
        await page.waitForFunction(([rev,t])=>!busy&&!dialog.open&&view.revision>rev&&view.game.turn===t,[rev,turn],{timeout:120000});
      }
      async function inspect(city){
        await page.locator('#city-jump').selectOption(city);
        const btn=page.locator('#observer-city,#city-information');
        if(await page.locator('#inspector-toggle[aria-expanded=false]').isVisible())await page.locator('#inspector-toggle').click();
        await btn.click();
        await page.locator('[data-inspected-city="'+city+'"]').waitFor();
        await page.locator('#dialog-language').selectOption(locale);
        await page.waitForFunction(x=>document.documentElement.lang===x,locale);
      }
      const outcomes=[];
      for(const sample of ['original-126','candidate-126','original-128']){
        await load(sample);
        const before=await fingerprint();
        await inspect('xuantu');
        const row=page.locator('[data-monsoon-convoy="260"]');
        const label=(await row.innerText()).replace(/\s+/g,' ');
        assert.match(label,/4,876/);assert.match(label,/487–975/);
        if(sample.endsWith('126')) assert.match(label,sample.startsWith('candidate')?/(計入上限|算入上限)\s*487(?![\d,])/:/(計入上限|算入上限)\s*4,876/);
        if(sample.endsWith('128'))assert.match(label,/536/);
        assert.deepEqual(await fingerprint(),before);
        if(sample==='original-126'){
          await row.scrollIntoViewIfNeeded();
          await page.screenshot({path:join(out,locale+'-inbound.png')});
        }
        outcomes.push({sample,label,checksum:before[0]});
      }
      await load('player');
      const before=await fingerprint();
      await inspect('donglai');
      await page.locator('#city-information-strategic-granary').click();
      await page.locator('#granary-source').selectOption('liaodong');
      await page.locator('#granary-transfer-amount').fill('1000');
      const proof=[];
      for(let n=0;n<2;n++){
        await page.locator('#granary-transfer-form button[type=submit]').click();
        const quote=page.locator('#granary-preview-quotes li').filter({hasText:'100–200'});
        await quote.waitFor({timeout:90000});
        proof.push((await quote.innerText()).replace(/\s+/g,' '));
        assert.deepEqual(await fingerprint(),before);
      }
      assert.equal(proof[0],proof[1]);
      const seaQuote=page.locator('#granary-preview-quotes li').filter({hasText:'100–200'});
      await seaQuote.scrollIntoViewIfNeeded();
      await page.screenshot({path:join(out,locale+'-quote.png')});
      assert.equal(await page.locator('vite-error-overlay,nextjs-portal').count(),0);
      assert.equal(page.url(),url);assert.deepEqual(errors,[]);
      checks.push({commit,locale,...(followupMode==='followup'?{enabledFollowup:30810}:{}),title:await page.title(),outcomes,manual:proof[0],unchanged:before,errors});
      await writeFile(join(out,'checks.json'),JSON.stringify(checks,null,2)+'\n');
    } finally { await context.close(); }
  }
} finally { await browser.close(); }
