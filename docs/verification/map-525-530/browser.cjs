// Run from the repository root with the browser-tests dependencies installed.
const assert = require('node:assert/strict');
const {spawn} = require('node:child_process');
const webRoot = process.argv[2];
const {chromium} = require(process.cwd() + '/tools/browser-tests/node_modules/playwright');

async function sample(browser, touch) {
  const server = webRoot ? spawn('node',['tests/browser_static_server.mjs',webRoot],{
    env:{...process.env,TK2_STATIC_TEST_PORT:'18936'},stdio:['ignore','pipe','inherit']
  }) : spawn('python3', ['-I','-S','-B','game/serve.py','--port','0'], {stdio:['ignore','pipe','inherit']});
  const viewport = touch ? {width:390, height:844} : {width:1420, height:920};
  const errors = [];
  let page;
  try {
    const url = await new Promise((resolve,reject)=>{
      server.once('error',reject);
      server.once('exit',code=>reject(Error('server closed '+code)));
      server.stdout.on('data',bytes=>{
        const match=String(bytes).match(/http:\/\/127\.0\.0\.1:\d+\//);
        if(match) resolve(match[0]+(webRoot?'Three-Kingdoms2-King-mainland/':''));
      });
    });
    page = await browser.newPage({viewport,locale:'zh-TW',hasTouch:touch,isMobile:touch});
    page.on('pageerror', e=>errors.push(e.message));
    const click = selector => touch ? page.locator(selector).tap() : page.locator(selector).click();
    if(webRoot) page.setDefaultTimeout(90000);
    await page.goto(url);
    await click('#game-loading-start');
    await page.locator('#scenario').selectOption('mainland208-10');
    await page.waitForFunction(()=>document.querySelector('#scenario')?.value==='mainland208-10' &&
      document.querySelector('input[name=faction][value=shu]') && !document.querySelector('#begin').disabled);
    await page.locator('input[name=faction][value=shu]').check({force:true});
    await click('#begin');
    await page.locator('#strategy-open').waitFor({state:'attached'});
    await page.waitForFunction(()=>!busy);
    const modal=page.locator('#event-dialog');
    await modal.waitFor({state:'visible'});
    for(let i=0; i<8 && await modal.isVisible(); i++) {
      await click(await modal.locator('[data-event-skip]').count()?'#event-dialog [data-event-skip]':'#event-dialog [data-event-next]');
    }
    if (await page.locator('#dialog').isVisible()) await page.keyboard.press('Escape');
    await click('#strategy-open');
    await page.locator('#strategy nav').waitFor();
    const tabs = await page.locator('#strategy [data-tab]').evaluateAll(ns=>ns.map(n=>n.dataset.tab));
    assert.deepEqual(tabs,['front','navy','district','allies','stories','ties','market']);
    const widths = {};
    for (const key of tabs) {
      await click('#strategy [data-tab='+key+']');
      const content = await page.locator('#strategy section').innerText();
      assert.ok(content.length>4 && !content.includes('undefined'),key+' '+content.slice(0,40));
      widths[key] = await page.locator('#dialog').evaluate(n=>n.scrollWidth-n.clientWidth);
    }
    console.error(JSON.stringify({touch,widths}));
    assert.ok(Object.values(widths).every(w=>w<=1));
    await click('#strategy [data-tab=navy]');
    await page.locator('#strategy [name=hull]').selectOption('tower');
    await click('#strategy [data-order=build]');
    await click('#order-confirm-accept');
    await page.waitForFunction(()=>!busy);
    assert.doesNotMatch(await page.locator('#notice').textContent(),/參數無效|参数无效/);
    await page.waitForFunction(()=>!busy && view.game.extension.strategy_council?.fleets?.jiangxia);
    await click('#strategy [data-tab=market]');
    await click('#strategy [data-order=workshop]');
    await click('#order-confirm-accept');
    await page.waitForFunction(()=>!busy);
    assert.doesNotMatch(await page.locator('#notice').textContent(),/參數無效|参数无效/);
    await page.waitForFunction(()=>!busy && view.game.extension.strategy_council?.works?.jiangxia);
    await page.locator('#strategy [data-order=workshop]').waitFor();
    const result = await page.evaluate(()=>{
      const pool=view.game.extension.strategy_council;
      return [view.game.player,selectedCity,pool.fleets.jiangxia.hull,pool.works.jiangxia.level];
    });
    assert.deepEqual(result,['shu','jiangxia','tower',1]);
    assert.deepEqual(errors,[]);
    console.log(JSON.stringify({viewport,touch,widths,result,errors}));
  } catch (e) {
    if(page) {
      console.error(errors,await page.evaluate(()=>[document.querySelector('#dialog')?.innerText.slice(0,120),document.querySelector('#strategy-open')?.getBoundingClientRect().toJSON()]));
      console.error(await page.locator('#notice').textContent({timeout:1000}).catch(()=>''));
    }
    throw e;
  } finally {
    await page?.close();
    if (server.exitCode===null) {
      const closed=new Promise(resolve=>server.once('exit',resolve));
      server.kill('SIGTERM');
      await closed;
    }
  }
}

(async()=>{
  const browser = await chromium.launch({channel:'chromium',headless:true});
  try {
    for (const touch of [false,true]) await sample(browser,touch);
  } finally {
    await browser.close();
  }
})().catch(e=>{console.error(e);process.exitCode=1});
