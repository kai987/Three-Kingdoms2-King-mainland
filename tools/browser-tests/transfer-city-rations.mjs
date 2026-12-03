// Load real campaign files, advance the observer, then download and reimport each saved turn.
import assert from 'node:assert/strict';
import {mkdir,readFile,writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {gunzipSync} from 'node:zlib';
import {chromium} from 'playwright';

const [url,commit,suite,out]=process.argv.slice(2);
assert.match(commit,/^[0-9a-f]{40}$/);
const samples=JSON.parse(await readFile(join(suite,'samples.json'),'utf8'));
const checks=[];
await mkdir(out,{recursive:true});
const browser=await chromium.launch({channel:'chromium'});
try {
  for (const [index,sample] of samples.entries()) {
    const mobile=index%2===1;
    const context=await browser.newContext({locale:mobile?'ja-JP':'zh-TW',isMobile:mobile,hasTouch:mobile,
      viewport:mobile?{width:390,height:844}:{width:1440,height:900}});
    try {
      const page=await context.newPage(),errors=[];
      page.on('pageerror',err=>errors.push(err.message));
      page.on('console',msg=>{if(msg.type()==='error')errors.push(msg.text());});
      const build=await page.request.get(new URL('runtime/build.json?verify='+commit,url).href);
      assert.equal((await build.json()).commit,commit);
      await page.goto(url,{waitUntil:'domcontentloaded'});
      const popup=page.locator('#event-dialog[open]');
      await page.addLocatorHandler(popup,async()=>{
        const skip=popup.locator('[data-event-skip]');
        await (await skip.count()?skip:popup.locator('[data-event-next]')).click();
      });
      await page.locator('#game-loading-start').click({timeout:180000});
      await page.waitForFunction(()=>typeof view!=='undefined' && view && !busy);
      let defaults=null;
      if(index<2){
        await page.locator('#setup-experiments > summary').click();
        assert.equal(await page.locator('#monsoon-cargo-option').isChecked(),false);
        assert.equal(await page.locator('#monsoon-followup-option').isChecked(),false);
        assert.equal(await page.locator('#ai-logistics-212-option').isChecked(),true);
        assert.equal(await page.locator('#transport-double-dispatch-option').isChecked(),true);
        assert.equal(await page.locator('#transport-coordination-option').inputValue(),'30412');
        await page.locator('#begin').click();
        await page.waitForFunction(()=>!busy && view.game?.extension?.transport_coordination_rules_version===30412,null,{timeout:120000});
        defaults=await page.evaluate(async()=>{
          const ext=(await request('/api/save')).state.extension;
          return {ai:ext.ai_logistics_strategy_version,scheduler:ext.transport_coordination_rules_version,
            monsoon:ext.monsoon_cargo_rules_version||0,followup:ext.monsoon_followup_rules_version||0};
        });
        assert.deepEqual(defaults,{ai:212,scheduler:30412,monsoon:0,followup:0});
      }
      async function load(bytes,turn) {
        const previous=await page.evaluate(()=>view.revision);
        await page.locator('#load').click();
        await page.locator('#save-file').setInputFiles({name:'campaign.tk2.json',mimeType:'application/json',buffer:bytes});
        await page.waitForFunction(([rev,t])=>!busy && !dialog.open && view.revision>rev && view.game.turn===t,
          [previous,turn],{timeout:120000});
      }
      const state=()=>page.evaluate(async ({id,cities,returning,populationCity})=>{
        const save=await request('/api/save'),s=save.state,c=s.cities,ext=s.extension;
        const march=ext.travel.marches.find(r=>r.id===id);
        if (populationCity) {
          const city = c[populationCity];
          return {turn:s.turn, rng:s.rng, owner:city.owner, grain:city.grain, gold:city.gold,
            population:ext.city_development.cities[populationCity].population, market:ext.grain_market[populationCity].stock};
        }
        if (returning) {
          const home = c[returning.home];
          return {turn:s.turn, rng:s.rng,
            stores:Object.fromEntries(cities.map(key=>[key,[c[key].owner,c[key].grain]])),
            crew:returning.people.map(i=>[i,s.officers[i].troops,home.roster.officer_ids.includes(i)]),
            march:march ? {status:march.status, path:march.quote.path, eta:march.arrival_turn,
              remaining:march.supply.remaining, lost:march.supply.lost, life:march.history.length} : null};
        }
        const warehouses=cities ? Object.fromEntries(cities.map(city=>[city,{
          grain:c[city].grain,gold:c[city].gold,market:ext.grain_market[city].stock
        }])) : null;
        return {...(cities?{warehouses}:{}),turn:s.turn,rng:s.rng,stock:c.wuling.grain,
          received:c.lingling.roster.officer_ids.includes(517),troops:s.officers['517'].troops,
          old_rules:[ext.monsoon_cargo_rules_version||0,ext.monsoon_followup_rules_version||0],
          unit:march?{people:march.officers,source:march.source,target:march.target,
            eta:march.arrival_turn,remaining:march.supply.remaining}:null};
      },{id:sample.march,cities:sample.cities,returning:sample.returning,populationCity:sample.populationCity});
      const before=gunzipSync(await readFile(join(suite,sample.name,'before.json.gz')));
      await load(before,sample.expected[0].turn);
      await page.locator('#observer-speed').selectOption('instant');
      const steps=[];
      for (const [step,expectation] of sample.expected.entries()) {
        const {world,...expected}=expectation;
        if(step){
          await page.locator('#observer-step').click({timeout:120000});
          await page.waitForFunction(t=>!busy && !observerYearSaving && view.game.turn===t,expected.turn,{timeout:120000});
        }
        assert.deepEqual(await state(),expected);
        if(step){
          const download=page.waitForEvent('download');
          await page.locator('#save').click();
          const bytes=await readFile(await (await download).path());
          await load(bytes,expected.turn);
          assert.deepEqual(await state(),expected);
          await writeFile(join(out,sample.name+'-'+expected.turn+'.json'),bytes);
        }
        steps.push(expected);
      }
      assert.deepEqual(errors,[]);
      if(index<2)await page.screenshot({path:join(out,sample.name+'.png')});
      checks.push({name:sample.name,commit,locale:await page.locator('html').getAttribute('lang'),mobile,defaults,steps,errors});
      await writeFile(join(out,'checks.json'),JSON.stringify(checks,null,2)+'\n');
    } finally {await context.close();}
  }
} finally {await browser.close();}
