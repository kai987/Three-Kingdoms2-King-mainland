// Use the two local Pages builds and the same historical start for both cameras.
'use strict';
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const hash=v=>require('node:crypto').createHash('sha256').update(JSON.stringify(v)).digest('hex');
const root='build/m39/',base=process.argv.includes('--base'),version=base?'old':'new';
const views=[['xin',1195,307],['bian',1081,455],['confluence',1104,508],['pogang',1241,550]];
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const page=await browser.newPage({viewport:{width:1620,height:1020},reducedMotion:'reduce'});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('response',r=>{if(!r.ok()&&r.url().includes('map-detail/'))errors.push(r.url())});
  await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
  await page.goto('http://127.0.0.1:'+(base?8951:8947)+'/Three-Kingdoms2-King-mainland/#red-fleet');
  await page.locator('#game-loading-start').click({timeout:165000});
  await page.locator('#scenario').selectOption('mainland249-01');
  await page.waitForFunction(()=>document.querySelectorAll('#world-map [data-work-channel]').length===14,null,{timeout:10000});
  await page.locator('input[name=faction][value=wei]').check();
  const map=page.locator('#world-map'),rows={};
  async function capture(id,x,y,z){
   await page.mouse.move(2,2);
   await page.evaluate(([x,y,z])=>{document.activeElement.blur();mapNavigation.focus(x,y,z)},[x,y,z]);
   await page.waitForTimeout(500);
   const data=await map.evaluate(async svg=>{
    const values=(sel,attrs)=>Array.from(svg.querySelectorAll(sel),el=>attrs.map(a=>el.getAttribute(a)));
    const tiles=values('#map-detail image',['data-tile','href']);
    for(const [,href] of [...tiles,...values("[data-canal]",["data-canal","href"])]){const pic=new Image();pic.src=href;await pic.decode()}
    return {box:svg.getAttribute('viewBox'),tiles:tiles.map(t=>t[0]),
      cities:values('.city-hit-area',['x','y','width','height','transform']),
      roads:values('#map-land-geometry,path.road-underlay',['d']),
      bridges:values('[data-river-bridge]>path:first-child',['d']),
      water:values('.river-lane,.coastal-lane,[data-work-channel]',['data-river-route','data-river-reach','data-coastal-route','data-work-channel']).sort(),
      endpoints:values('.river-lane,.coastal-lane',['d']).map(([d])=>{
        const p=d.match(/[-.0-9]+ [-.0-9]+/g);return [p[0],p.at(-1)];
      }).sort()};
   });
   const {box,tiles,...layers}=data;
   assert.equal(tiles.length>0,z>7);
   assert.ok(layers.cities.length>0&&layers.water.length>0);
   rows[id]={box,tiles,geometry:Object.fromEntries(Object.entries(layers).map(([k,v])=>[k,[v.length,hash(v)]]))};
   if(!base)assert.equal(await map.locator('[data-canal]').count(),10);
   await map.screenshot({path:root+id+'-'+version+'.png'});
   console.log(id,box,tiles.join(' '));
  }
  const check=async projection=>{
   await page.waitForFunction(p=>document.querySelector('#world-map').dataset.projection===p,projection);
   if(!base){
    assert.equal(await map.locator('image[href*="-'+projection+'.webp"][data-canal]').count(),10);
    const count=await map.evaluate(svg=>{
     const layer=svg.querySelector('.canal-water');
     svg.setAttribute('data-layers-off','river');
     const disabled=getComputedStyle(layer).display==='none';
     svg.removeAttribute('data-layers-off');
     if(!disabled||getComputedStyle(layer).display==='none')throw Error('river visibility');
     return Array.from(svg.querySelectorAll('image[data-canal]'),node=>{
      const key=node.dataset.canal,w=GameCanalData[key];
      const art=GameCanalArt[w.route];
      const path='M'+art.line.map(p=>p.join(' ')).join('L');
      const d=svg.querySelector('[data-work-channel="'+key+'"]').getAttribute('d');
      const expected=GameMapExtent.active?GameMapExtent.convert(path):path;
      if(d!==expected)throw Error(key+' survey mismatch');
      return key;
     }).length;
    });
    assert.equal(count,10);
   }
  };
  await check('eqc');
  await page.locator('#map-projection').click({timeout:6000});
  await check('laea');
  const [u,v]=await page.evaluate(()=>cityPoint(setupPreview.map_cities.find(c=>c.id==='yuyang')));
  await capture('regional',u,v,16);
  await page.locator('#map-projection').click();
  await check('eqc');
  await page.locator('#scenario').selectOption('mainland184-02');
  await page.waitForFunction(()=>!document.querySelector('#world-map [data-work-channel]')&&!!document.querySelector('#world-map'));
  assert.equal(await map.locator('[data-canal]').count(),0);
  await page.locator('#scenario').selectOption('mainland249-01');
  await page.waitForFunction(()=>document.querySelectorAll('#world-map [data-work-channel]').length===14);
  await page.locator('input[name=faction][value=wei]').check();
  await check('eqc');
  await page.locator('#full-world').check();
  await page.locator('#begin').click();
  await page.waitForFunction(()=>!!document.querySelector('#end-turn')&&!document.body.classList.contains('busy'));
  await page.waitForTimeout(1800);
  for(let i=0;i<20&&await page.locator('#event-dialog').isVisible();i++)
   await page.locator('#event-dialog :is([data-event-skip],[data-event-next])').first().click();
  const button=page.locator('#map-realm-colour');
  if(await button.getAttribute('aria-pressed')==='true')await button.click();
  await capture('overview',1120,555,4);
  for(const [id,x,y] of views){
   await capture(id,x,y,16);
  }
  fs.writeFileSync(root+version+'.json',JSON.stringify(rows,null,2)+'\n');
  assert.deepEqual(errors,[]);
  if(!base)assert.deepEqual(rows,JSON.parse(fs.readFileSync(root+'old.json')));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
