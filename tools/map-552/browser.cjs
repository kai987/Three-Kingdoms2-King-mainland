'use strict';
const {chromium} = require('../browser-tests/node_modules/playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {spawn} = require('node:child_process');
const prefix = 'build/m552/';
const ink = 'rgb(97, 153, 158)';

function sample() {
  const svg = document.querySelector('#world-map'), box = svg.getBoundingClientRect();
  const view = svg.viewBox.baseVal;
  function check(selector) {
    const lanes = [...svg.querySelectorAll(selector)];
    const paints = new Set(lanes.map(el => {
      const s = getComputedStyle(el);
      return [s.stroke, s.opacity, s.strokeOpacity, s.strokeWidth, s.strokeDasharray, s.display].join('|');
    }));
    return [lanes.length, ...paints];
  }
  return {
    zoom: Number(svg.dataset.zoom), label: document.querySelector('#map-zoom').textContent,
    viewport: [box.width, box.height], view: [view.width, view.height], scale: box.width / view.width,
    range: svg.dataset.range, ink: svg.dataset.ink, tiles: svg.querySelectorAll('#map-detail image').length,
    river: check('.river-lane:not([data-ice-state])'), sea: check('.coastal-lane')
  };
}
function validate(row) {
  assert.equal(row.label, Math.round(row.zoom * 100) + '%');
  assert.ok(Math.abs(row.scale - Math.min(row.viewport[0]/2184, row.viewport[1]/2100) * row.zoom) < .001);
  assert.equal(row.tiles > 0, row.scale >= 5 || row.zoom >= 24);
  for (const type of ['river', 'sea']) {
    const [count, paint, ...others] = row[type];
    assert.ok(count > 0, type);
    assert.deepEqual(others, []);
    const [stroke, alpha, opacity, width, pattern, display] = paint.split('|');
    assert.deepEqual([stroke, alpha, opacity], [ink, '1', '1']);
    assert.ok(parseFloat(width) >= 1.25);
    assert.equal(pattern, type === 'river' ? '1.2px, 3.4px' : '6px, 5px');
    assert.notEqual(display, 'none');
  }
}
(async()=>{
  fs.mkdirSync(prefix,{recursive:true});
  const errors = [], rows = [];
  const browser = await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
  const page = await browser.newPage({viewport:{width:1350,height:880},locale:'ja-JP',reducedMotion:'reduce'});
  const get = s => page.locator(s);
  page.on('pageerror', err=>errors.push(err.message));
  page.on('response', res=>{if(res.status() >= 400) errors.push([res.status(),res.url()]);});
  const server = spawn('python3',['-I','-S','-Bu','game/serve.py','--port','0'],{stdio:['ignore','pipe','inherit']});
  async function shot(name) {
    await page.waitForTimeout(450);
    await page.screenshot({path:prefix+name+'.jpg',quality:92});
  }
  try {
    const url = await new Promise((resolve,reject)=>{
      server.once('error',reject);
      server.once('exit',code=>reject(Error('server exited '+code)));
      server.stdout.on('data',chunk=>{
        const match = String(chunk).match(/http:\/\/127\.0\.0\.1:\d+\//);
        if(match)resolve(match[0]);
      });
    });
    await page.goto(url);
    await get('#game-loading-start:enabled').click({timeout:120000});
    await get('[data-chapter="mainland188-06"]').click();
    const detail = get('.court-scenes img[src*="record-106."]');
    const inspect = el => el.evaluate(async img=>{
      await img.decode();
      return [img.naturalWidth, img.naturalHeight, new URL(img.src).pathname];
    });
    assert.deepEqual(await inspect(detail),[1672,941,'/assets/loading/history/record-106.webp']);
    await detail.click();
    const art = get('#dialog .scenario-art-full');
    assert.deepEqual(await inspect(art),[3840,2160,'/assets/loading/history/4k/record-106.webp']);
    await shot('court');
    await get('#dialog [data-cancel]').click();
    console.log('188-06 record-106 preview and UHD decoded');
    await get('#scenario').selectOption('mainland208-10');
    await page.waitForFunction(()=>document.querySelector('input[name=faction][value=shu]')&&!document.querySelector('#begin').disabled);
    await get('#full-world').setChecked(true);
    await get('#world-map[data-full-world] .coastal-lane').first().waitFor({state:'attached'});
    if(await get('#map-districts').getAttribute('aria-pressed') === 'true') await get('#map-districts').click();
    await get('#map-fullscreen').click();
    await page.waitForTimeout(450);
    const openTools = async () => {
      if(!await get('#all-map').isVisible()) await get('#map-tray [data-map-panel=tools]').click();
    };
    await openTools();
    await get('#all-map').click();
    await openTools();
    for(let i = 0; i < 20; i++) {
      const row = await page.evaluate(sample);
      rows.push(row);
      console.log(row.label,row.ink,row.range,row.scale.toFixed(3),row.tiles);
      if(i === 0) console.log(row);
      validate(row);
      if([0,6,10,13,15].includes(i)) await shot('zoom-'+i);
      if(await get('#map-zoom-in').isDisabled()) break;
      await get('#map-zoom-in').click();
    }
    assert.equal(rows[0].zoom,1);
    assert.equal(rows.at(-1).zoom,24);
    assert.equal(rows.length,16);
    await get('#region').click();
    const region = await page.evaluate(sample);
    validate(region);
    assert.equal(region.zoom,3);
    await openTools();
    await get('#map-closeup').click();
    const close = await page.evaluate(sample);
    validate(close);
    assert.equal(close.zoom, Math.min(24, Math.max(1, Math.round(8 / rows[0].scale))));
    console.log('region',region.label,'close',close.label);
    await get('#map-tray [data-map-panel=tools]').click();
    await page.evaluate(()=>mapNavigation.focus((121.6-72)*26,(50-29)*30,13));
    await shot('coast');
    for (const z of [3, 6, 24]) {
      await page.evaluate(z=>mapNavigation.focus((121.6-72)*26,(50-29)*30,z), z);
      if(z===24) await page.waitForFunction(()=>{
        const tiles = [...document.querySelectorAll('#map-detail image')];
        return tiles.length && tiles.every(t=>t.dataset.ready);
      });
      await shot('coast-'+z);
    }
    const probes = await page.evaluate(()=>{
      const stage = document.querySelector('#stage');
      const river = stage.querySelector('.river-lane:not([data-ice-state])'), sea = stage.querySelector('.coastal-lane');
      const original = stage.dataset.topic;
      const paints = ['grain','people','realm','army'].map(t=>{
        stage.dataset.topic = t;
        return [river,sea].map(n=>getComputedStyle(n).stroke);
      });
      const ice = [1,2,3].map(i=>{
        river.dataset.iceState = i;
        return getComputedStyle(river).stroke;
      });
      delete river.dataset.iceState;
      if(original === undefined)delete stage.dataset.topic;
      else stage.dataset.topic = original;
      document.querySelector('#map-roads').click();
      const frame = river.closest('[data-layers-off]') || stage.querySelector('#world-map');
      const old = frame.getAttribute('data-layers-off');
      const hidden = ['river','sea'].map(key=>{
        frame.dataset.layersOff = key;
        return [river,sea].map(n=>getComputedStyle(n).display === 'none');
      });
      if(old === null) delete frame.dataset.layersOff;
      else frame.dataset.layersOff = old;
      document.querySelector('#map-roads').click();
      return {paints, ice, hidden};
    });
    assert.deepEqual(probes.paints,Array(4).fill([ink,ink]));
    assert.deepEqual(probes.ice,['rgb(229, 250, 255)','rgb(146, 197, 230)','rgb(34, 89, 124)']);
    assert.deepEqual(probes.hidden,[[true,false],[false,true]]);
    await page.setViewportSize({width:390,height:844});
    await page.waitForTimeout(300);
    const mobile = [];
    for(const level of [1,3,12,24]) {
      await page.evaluate(z=>mapNavigation.focus(1289.6,630,z), level);
      const measurement = await page.evaluate(sample);
      validate(measurement);
      mobile.push(measurement);
    }
    console.log('390px viewport', mobile.map(m=>[m.label,m.scale.toFixed(3),m.tiles]));
    await page.setViewportSize({width:1350,height:880});
    await get('#map-tray [data-map-panel=exit]').click();
    await get('input[name=faction][value=wei]').check();
    await get('#begin').click();
    await page.waitForFunction(()=>!document.body.classList.contains('busy')&&!document.querySelector('.setup-menu'));
    await get('#event-dialog[open]').waitFor();
    for(let i=0;i<15&&await get('#event-dialog').isVisible();i++)
      await get('#event-dialog '+(await get('#event-dialog [data-event-skip]').count()?'[data-event-skip]':'[data-event-next]')).click();
    await get('#world-map[data-full-world] .coastal-lane').first().waitFor({state:'attached'});
    const play = [];
    for(const level of [1,3,12,24]) {
      await page.evaluate(z=>mapNavigation.focus(1289.6,630,z),level);
      const m = await page.evaluate(sample);
      validate(m);
      play.push(m);
    }
    console.log('in campaign', play.map(m=>[m.label,m.scale.toFixed(3),m.tiles]));
    assert.deepEqual(errors,[]);
    fs.writeFileSync(prefix+'zoom.json', JSON.stringify({rows,region,close,probes,mobile,play,errors},null,2)+'\n');
    console.log('4 topics, 3 ice states, separate river and sea switches OK');
  } finally {
    await browser.close();
    server.kill();
  }
})().catch(e=>{console.error(e);process.exitCode=1});
