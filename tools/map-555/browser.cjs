'use strict';
const assert=require('node:assert/strict'),{chromium}=require('../browser-tests/node_modules/playwright');
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
 const page=await browser.newPage({viewport:{width:1280,height:820},locale:'zh-TW',reducedMotion:'reduce'});
 const get=s=>page.locator(s),errors=[];
 page.on('pageerror',err=>errors.push(err.message));
 page.on('response',r=>{if(r.status()>=400)errors.push([r.url(),r.status()]);});
 try{
  await page.goto(process.argv[2]||'http://127.0.0.1:8606/#map5=liaobay');
  await get('#game-loading-start:enabled').click({timeout:90000});
  await get('#world-map[data-map-month="2"][data-full-world]').waitFor();
  await page.evaluate(()=>{document.querySelector('#seed').value='2026';document.querySelector('#begin').click();});
  await page.waitForFunction(()=>!!view.game&&!busy,null,{timeout:50000});
  await page.waitForTimeout(450);
  console.log('start',await page.evaluate(()=>[view.game.year,view.game.month,view.game.player,
    view.catalog.weather?.ice?.['coast:liao']?.state,document.querySelectorAll('#map-ice-field [data-grade]').length]));
  const details=await page.evaluate(()=>{
   const city=cityWeatherHtml('liaodong');
   return [view.game.year,view.game.month,view.catalog.weather.ice['coast:liao'].state,
      city.includes('data-road-time'),city.includes('data-city-river-ice="coast:liao"'),city.includes('50%')];
  });
  console.log('city',JSON.stringify(details));
  assert.deepEqual(details,[184,2,2,true,true,true]);
  if(await get('[data-event-skip]').isVisible())await get('[data-event-skip]').click();
  await page.waitForTimeout(450);
  console.log('modal',await page.evaluate(()=>document.querySelector('dialog[open]')?.innerText.slice(-65)));
  await get('#map-fullscreen').click({timeout:6000});
  for(const [name,x,y,z] of [['bay',1302,283,22],['river',1321,253,24],['south',1066,586,24],['phone',1302,283,24]]){
   if(name==='phone')await page.setViewportSize({width:390,height:844});
   await page.evaluate(p=>mapNavigation.focus(...p),[x,y,z]);
   await page.waitForTimeout(600);
   await page.waitForFunction(()=>[...document.querySelectorAll('#map-detail image')].every(i=>i.dataset.ready));
   const stats=await page.evaluate(()=>{
    const svg=document.querySelector('#world-map'),closed=new Set(),counts=[0,0,0,0];
    for(const lane of svg.querySelectorAll('[data-water-section]')){
     const key=lane.dataset.waterSection,grade=view.catalog.weather.ice[GameIceSurfaces[key]?.[0]]?.state||0;
     if(grade!==Number(lane.dataset.iceState||0))throw Error(key);
     if(grade===3)closed.add(key);
     counts[grade]++;
    }
    const vessels=Array.from(svg.querySelectorAll('[data-shipping-section]'));
    return {counts,fields:svg.querySelectorAll('[data-ice-reach]').length,ships:vessels.length,
      blocked:vessels.filter(v=>closed.has(v.dataset.shippingSection)).length};
   });
   console.log(name,JSON.stringify(stats));
   assert(stats.fields>0&&stats.counts[3]>0&&stats.counts[2]>0&&stats.counts[1]>0);
   assert.equal(stats.blocked,0);
   assert.equal(stats.counts.slice(1).reduce((a,b)=>a+b),stats.fields);
   await page.screenshot({path:'build/m555/'+name+'.jpg',quality:91});
  }
  assert(await page.evaluate(()=>{
   const svg=document.querySelector('#world-map'),layer=svg.querySelector('#map-ice-field');
   const original=layer.lastElementChild;
   document.querySelector('#map-weather').click();
   document.querySelector('#map-weather').click();
   if(!original||original!==layer.lastElementChild)return false;
   GameMapIce.draw(svg,{ice:{}});
   if(layer.childElementCount||svg.querySelector('[data-ice-state]'))return false;
   GameMapIce.draw(svg,view.catalog.weather);
   return layer.childElementCount>1;
  }));
  assert.deepEqual(errors,[]);
 }catch(e){console.error(errors.slice(0,6));await page.screenshot({path:'build/m555/failure.jpg'});throw e;}
 finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
