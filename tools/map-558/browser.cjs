'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('../browser-tests/node_modules/playwright');
const {execFileSync}=require('node:child_process');
const base='8ef491d523d68cc5df9b33ac012b1e552cf432ec';
const out='build/m558/';
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
 const page=await browser.newPage({viewport:{width:1280,height:940},locale:'zh-TW',reducedMotion:'reduce'});
 const url=process.argv[2],gis=process.argv[3]||'http://127.0.0.1:8604/map558/';
 const el=q=>page.locator(q),errors=[];
 page.on('pageerror',e=>{errors.push(e.message);console.error(e.message);});
 page.on('response',r=>{if(r.status()>=400)errors.push([r.url(),r.status()]);});
 const picture=async(name)=>page.screenshot({path:out+name+'.jpg',quality:92});
 async function focus(x,y,z){
  await page.evaluate(p=>mapNavigation.focus(...p),[x,y,z]);
  await page.waitForTimeout(550);
  await page.waitForFunction(()=>[...document.querySelectorAll('#map-detail image')].every(i=>i.dataset.ready),null,{timeout:17000});
 }
 async function preview(label){
  await page.goto(url);
  await el('#game-loading-start:enabled').click({timeout:90000});
  await el('#world-map[data-full-world]').waitFor({timeout:14000});
  if(await el('#map-fullscreen').isVisible())await el('#map-fullscreen').click({timeout:5000});
  await focus(775,867,19);
  const info=await page.evaluate(()=>{
   const svg=document.querySelector('#world-map'),d=svg.querySelector('#realm-border').getAttribute('d');
   const area=svg.querySelector('[data-territory="xinggu"]');
   return [svg.viewBox.baseVal.width,svg.getScreenCTM().a,area.dataset.faction,d.includes('C'),svg.querySelectorAll('[data-realm-hit]').length];
  });
  console.log(label,info);
  await picture(label);
  assert.equal(info[3],label==='after');
  return info;
 }
 async function checkPick(district){
  const found=await page.evaluate(district=>{
   const svg=document.querySelector('#world-map');
   const raw=svg.querySelector(district?'[data-district-hit="xinggu"]':'[data-realm-hit="xinggu"]');
   const ink=svg.querySelector(district?'[data-district="xinggu"]':'[data-territory="xinggu"]');
   if(!raw||!ink||!raw.getAttribute('d').includes('L')||!ink.getAttribute('d').includes('C'))throw Error('missing paths');
   const matrix=svg.getScreenCTM(),inv=matrix.inverse();
   for(let x=740;x<798;x+=.25){
    for(let y=833;y<850;y+=.25){
     const point=new DOMPoint(x,y);
     if(raw.isPointInFill(point)&&!ink.isPointInFill(point)){
      const p=point.matrixTransform(matrix),sx=Math.floor(p.x),sy=Math.floor(p.y);
      if([0,.5,1].every(v=>{
       const q=new DOMPoint(sx+v,sy+v).matrixTransform(inv);
       return raw.isPointInFill(q)&&!ink.isPointInFill(q)&&document.elementFromPoint(sx+v,sy+v)===raw;
      }))return [sx,sy,x,y];
     }
    }
   }
  },district);
  console.log(district?'district pick':'realm pick',found);
  assert(found);
  await page.mouse.click(found[0]+.5,found[1]+.5);
  await page.waitForTimeout(350);
  assert.equal(await page.evaluate(d=>d?setupPreview.district:setupPreview.focus,district),'xinggu');
 }
 try{
  // Only replace geometry for the paired frame. Keep the camera, month and base tiles identical.
  await page.route('**/map-survey-view.js*',r=>r.fulfill({contentType:'text/javascript',
    body:execFileSync('git',['show',base+':game/map-survey-view.js'])}));
  const raw=await preview('before');
  await page.unroute('**/map-survey-view.js*');
  await page.goto('about:blank');
  const current=await preview('after');
  assert.deepEqual(current.slice(0,3),raw.slice(0,3));
  assert.equal(current[4],211);
  const colour=el('#map-realm-colour');
  const prior=await colour.getAttribute('aria-pressed');
  await colour.click({timeout:5000});
  assert.notEqual(await colour.getAttribute('aria-pressed'),prior);
  await colour.click({timeout:5000});
  assert.equal(await colour.getAttribute('aria-pressed'),prior);
  await checkPick(false);
  await el('#map-districts').click({timeout:4000});
  await focus(775,867,19);
  await checkPick(true);
  await picture('district');
  await el('#map-districts').click({timeout:5000});
  await page.keyboard.press('Escape');
  await page.waitForTimeout(300);
  await page.evaluate(()=>{document.querySelector('#seed').value='2026';document.querySelector('#begin').click();});
  await page.waitForFunction(()=>!!view.game&&!busy,null,{timeout:50000});
  await page.waitForTimeout(550);
  if(await el('[data-event-skip]').isVisible())await el('[data-event-skip]').click();
  if(await el('#map-fullscreen').isVisible())await el('#map-fullscreen').click({timeout:5000});
  for(const [name,x,y,z] of [['border',775,867,19],['close',765,838,24],['luoyang',1050,470,19],
      ['liaokou',1316,261,20],['peninsula',1280,380,15],['atlas',900,740,1],['phone',775,867,19]]){
   if(name==='phone')await page.setViewportSize({width:390,height:844});
   await focus(x,y,z);
   const info=await page.evaluate(()=>{
    const root=document.querySelector('#realm-areas'),nodes=[...root.querySelectorAll('[data-territory]')];
    const ids=nodes.map(p=>p.dataset.territory),owners=nodes.map(p=>p.dataset.faction);
    const mesh=GameSurveyView.districts(GameMapSurvey,GameMapRegistration.epoch,ids);
    const expected=GameMapRealms.borders(mesh.edges,owners,mesh.outer);
    const actual=root.querySelector('#realm-border').getAttribute('d');
    const arcs=d=>d.split('M').slice(1).sort().join('M');
    if(!actual.includes('C')||arcs(actual)!==arcs(expected.internal+expected.frontier))throw Error('perimeter');
    if(nodes.some((p,i)=>p.getAttribute('d')!==mesh.paths[i]))throw Error('tints');
    if(root.querySelector('[data-realm-hit]'))throw Error('extra pick layer outside preview');
    return [ids.length,document.querySelector('#map-zoom').textContent,actual.length,getComputedStyle(root.querySelector('.realm-rim')).display];
   });
   assert.notEqual(info[3],'none');
   console.log(name,info);
   await picture(name);
  }
  await page.setViewportSize({width:1240,height:860});
  await page.goto(gis+'#border');
  await page.waitForFunction(()=>document.querySelector('#readout').textContent.includes('°E')&&images.expanded?.naturalWidth);
  assert.equal(await el('#epoch option').count(),30);
  for(const [place,date,n] of [['border',20810,211],['luoyang',18402,199],['liaokou',20810,211],['peninsula',27911,228]]){
   await el('#epoch').selectOption(String(date));
   await page.goto(gis+'#'+place);
   await page.waitForTimeout(350);
   const record=await page.evaluate(()=>[snapshot.fills.length,document.querySelector('#place').value]);
   console.log('GIS',date,record);
   assert.equal(record[0],n);
   if(place==='border'){
    await picture('gis');
    const a=await el('canvas').screenshot();
    await el('#smooth').uncheck();
    await page.waitForTimeout(300);
    const b=await el('canvas').screenshot();
    assert(!a.equals(b));
    await el('#smooth').check();
    await page.waitForTimeout(300);
    assert(a.equals(await el('canvas').screenshot()));
   }
  }
  await page.goto(gis+'compare.html');
  await page.waitForFunction(()=>[...document.images].length===2&&[...document.images].every(i=>i.naturalWidth===1280));
  for(const split of [100,0]){
   await el('button[data-split="'+split+'"]').click({timeout:4000});
   assert.equal(await el('figure').evaluate(f=>f.style.getPropertyValue('--split')),split+'%');
  }
  console.log('comparison and colour toggles passed');
  assert.deepEqual(errors,[]);
 }catch(e){console.error(errors.slice(0,5));await picture('failure');throw e;}
 finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
