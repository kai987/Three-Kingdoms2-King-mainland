// Exercise the shipped UI and download/re-import its saves on two fresh browser profiles.
import assert from 'node:assert/strict';
import {readFile, writeFile, mkdir} from 'node:fs/promises';
import {join} from 'node:path';
import {chromium} from 'playwright';

const [url, commit, suite, output] = process.argv.slice(2);
const read = file => readFile(join(suite, file));
const cases = JSON.parse(await read('samples.json'));
await mkdir(output, {recursive:true});
const browser = await chromium.launch({channel:'chromium'});
const checks = [];
try {
  for (const touch of [false, true]) {
    const language = touch ? 'ja' : 'zh-Hant';
    const context = await browser.newContext({locale:touch?'ja-JP':'zh-TW', isMobile:touch, hasTouch:touch,
      viewport:touch?{width:390,height:844}:{width:1440,height:900}});
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    page.on('console', message => {if(message.type()==='error') errors.push(message.text());});
    page.setDefaultTimeout(30000);
    const state = () => page.evaluate(async()=>(await request('/api/save')).state);
    const revision = () => page.evaluate(()=>view.revision);
    const idle = () => page.waitForFunction(()=>!busy && !document.body.classList.contains('busy'));
    async function button(id) {
      const el=page.locator('#'+id);
      if(!await el.isVisible() && await page.locator('#inspector-toggle').isVisible())
        await page.locator('#inspector-toggle').click();
      await el.click();
    }
    async function load(bytes) {
      const previous=await revision();
      await page.locator('#load').click();
      await page.locator('#save-file').setInputFiles({name:'field.tk2.json',mimeType:'application/json',buffer:bytes});
      await page.waitForFunction(r=>view.revision>r && !busy && !dialog.open,previous,{timeout:90000});
    }
    try {
      const build=await page.request.get(new URL('runtime/build.json?verify='+commit,url).href);
      assert.equal((await build.json()).commit,commit);
      await page.goto(url,{waitUntil:'domcontentloaded'});
      assert.match(await page.title(),/三國|三国/);
      await page.locator('#game-loading-start').click({timeout:180000});
      await page.waitForFunction(()=>typeof view!=='undefined' && view && !busy);
      const popup=page.locator('#event-dialog[open]');
      await page.addLocatorHandler(popup,async()=>{
        const skip=popup.locator('[data-event-skip]');
        await (await skip.count()?skip:popup.locator('[data-event-next]')).click();
      });
      await page.locator('#setup-experiments > summary').click();
      const toggle=page.locator('#field-ambush-option');
      assert.equal(await toggle.isChecked(),false);
      if(touch) await toggle.check();
      await page.locator('#begin').click();
      await page.waitForFunction(()=>!busy && !!view.game?.extension);
      assert.equal((await state()).extension.field_ambush_rules_version,touch?310:undefined);
      for(const sample of cases) {
        const legacy=sample.name.startsWith('legacy');
        const input=sample.name==='legacy'?'original-legacy':sample.name==='legacy-wait'?'original-legacy-active':sample.name;
        await load(await read(input+'.json'));
        const before=await state();
        const rev=await revision();
        if(!sample.command) {
          await page.locator('[data-actor="'+sample.actor+'"]').click();
          await page.locator('[data-target="'+sample.target+'"]').click();
          for(const cancel of [true,false]) {
            await button('tactic');
            await page.locator('#tactic-choice').selectOption('11');
            if(!legacy) assert.match(await page.locator('#tactic-description').innerText(),touch?/兵100/:/100兵/);
            assert.deepEqual(await state(),before);
            await page.locator(cancel?'#dialog [data-cancel]':'#confirm-tactic').click();
          }
        } else if(sample.command==='battle_wait') {
          await button('battle-wait');
        } else {
          await page.locator('[data-actor="'+sample.actor+'"]').click();
          const canvas=page.locator('[data-battle-canvas]');
          await canvas.scrollIntoViewIfNeeded();
          const box=await canvas.boundingBox(), {x,y}=sample.payload;
          const position={x:(x*16+8)*box.width/496,y:(y*16+8)*box.height/384};
          if(touch) await canvas.tap({position}); else await canvas.click({position});
          await button('battle-move');
        }
        await page.waitForFunction(r=>view.revision>r,rev);
        const skip=page.locator('[data-battle-skip]');
        if(await skip.isVisible()) await skip.click().catch(()=>{});
        await idle();
        const next=await state();
        const log=page.locator('.battle-log');
        if(sample.name==='experimental'){
          assert.equal(next.battle.extended.field_ambushes.attackers.remaining,5);
          assert.match(await log.innerText(),touch?/兵100を消費/:/支出100兵/);
        }else if(sample.name==='expiry'){
          assert.deepEqual(next.battle.extended.field_ambushes,{});
          assert.match(await log.innerText(),touch?/期限/:/到期/);
        }else if(sample.name==='trigger'){
          assert.deepEqual(next.battle.extended.field_ambushes,{});
          assert.match(await log.innerText(),touch?/伏兵が発動/:/伏兵觸發/);
        }else{
          assert.equal(next.battle.extended.field_ambushes,undefined);
          assert.equal(next.extension.field_ambush_rules_version,undefined);
        }
        const label=language+'-'+sample.name;
        if(['experimental','expiry','trigger'].includes(sample.name)){
          await log.scrollIntoViewIfNeeded();
          await page.screenshot({path:join(output,label+'.png')});
        }
        const got=page.waitForEvent('download');
        await page.locator('#save').click();
        const bytes=await readFile(await (await got).path());
        await writeFile(join(output,label+'.json'),bytes);
        await load(bytes);
        assert.deepEqual(await state(),next);
        assert.deepEqual(errors,[]);
        assert.equal(await page.locator('html').getAttribute('lang'),language);
        checks.push({label,commit,url:page.url(),name:sample.name,language,touch,round:next.battle.round,
          slot:next.battle.extended.field_ambushes??next.battle.extended.ambush,
          rng:next.rng,expectedNative:sample.cast,errors:[...errors]});
        await writeFile(join(output,'checks.json'),JSON.stringify(checks,null,2)+'\n');
      }
    }catch(error){
      await page.screenshot({path:join(output,language+'-failure.png')}).catch(()=>{});
      throw error;
    }finally{await context.close();}
  }
}finally{await browser.close();}
console.log('Verified',checks.length,'rendered actions, downloaded saves and reimports');
