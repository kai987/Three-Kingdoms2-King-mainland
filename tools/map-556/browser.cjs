'use strict';
const assert=require('node:assert/strict'),{chromium}=require('../browser-tests/node_modules/playwright');
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
 const page=await browser.newPage({viewport:{width:1280,height:820},locale:'zh-TW',reducedMotion:'reduce'});
 const get=s=>page.locator(s),errors=[];
 page.on('pageerror',err=>errors.push(err.message));
 page.on('response',r=>{if(r.status()>=400)errors.push([r.url(),r.status()]);});
 try{
  await page.goto(process.argv[2]||'http://127.0.0.1:8607/#map5=liaokou');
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
  await get('#map-fullscreen').click({timeout:6000});
  for(const [name,x,y,z] of [['liao',1314,261,24],['henan',1051,470,19],['peninsula',1280,380,15],['shore',1305,281,24],['atlas',1100,410,4],['phone',1050,469,19]]){
   if(name==='phone')await page.setViewportSize({width:390,height:844});
   await page.evaluate(p=>mapNavigation.focus(...p),[x,y,z]);
   await page.waitForTimeout(650);
   await page.waitForFunction(()=>[...document.querySelectorAll('#map-detail image')].every(i=>i.dataset.ready));
   const stats=await page.evaluate(()=>{
    const svg=document.querySelector('#world-map'),areas=svg.querySelector('#realm-areas');
    const el=Array.from(areas.querySelectorAll('[data-territory]'));
    const ids=el.map(p=>p.dataset.territory),epoch=GameMapRegistration.epoch;
    const mesh=GameSurveyView.districts(GameMapSurvey,epoch,ids);
    const owners=el.map(p=>p.dataset.faction);
    const expected=GameMapRealms.borders(mesh.edges,owners,mesh.outer);
    const parts=d=>d.split('M').slice(1).sort().join('M');
    if(parts(areas.querySelector('#realm-border').getAttribute('d'))!==parts(expected.frontier+expected.internal))throw Error('perimeter');
    const rims=getComputedStyle(areas.querySelector('.realm-rim'));
    const river='1147,101:1175,82',mixed='1111,131:1147,101';
    const lanes=key=>[...svg.querySelectorAll('[data-water-section="'+key+'"]')].map(l=>{
     const dash=getComputedStyle(l).strokeDasharray;
     if((parseFloat(dash)<3)!==l.classList.contains('river-lane'))throw Error(key+' '+dash);
     return l.classList[0];
    });
    const frozen=new Set();
    for(const l of svg.querySelectorAll('[data-water-section]')){
     const key=l.dataset.waterSection;
     const grade=view.catalog.weather.ice[GameIceSurfaces[key]?.[0]]?.state||0;
     if(grade!==Number(l.dataset.iceState||0))throw Error(key);
     if(grade)frozen.add(key);
    }
    if(frozen.size!==svg.querySelectorAll('#map-ice-field path[data-ice-reach]').length)throw Error('duplicate ice');
    for(const vessel of svg.querySelectorAll('[data-shipping-section]')){
     const key=GameIceSurfaces[vessel.dataset.shippingSection]?.[0];
     if(view.catalog.weather.ice[key]?.state===3)throw Error('closed '+key);
    }
    return [svg.dataset.range,el.length,mesh&&el.filter((p,i)=>p.getAttribute('d')!==mesh.paths[i]).length,
     mesh&&areas.querySelector('#realm-border').getAttribute('d').length,rims.strokeDasharray,rims.display,lanes(river),lanes(mixed),
     svg.querySelectorAll('#map-ice-field path[data-ice-reach]').length];
   });
   console.log(name,JSON.stringify(stats));
   await page.screenshot({path:'build/m556/'+name+'.jpg',quality:90});
   assert.equal(stats[2],0);
   assert(stats[3]>0&&stats[4]==='none'&&stats[5]!=='none');
   assert.deepEqual(stats[6],['river-lane']);
   assert.deepEqual(stats[7].sort(),['coastal-lane','river-lane']);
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
 }catch(e){console.error(errors.slice(0,6));await page.screenshot({path:'build/m556/failure.jpg'});throw e;}
 finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
