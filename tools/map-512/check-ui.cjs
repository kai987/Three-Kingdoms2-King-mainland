'use strict';
const {run,assert,fs}=require('../../docs/verification/map-400/browser.cjs');
const dir='build/m512/',url='http://127.0.0.1:8977/';
async function test(b,mobile){
 const label=mobile?'touch':'desktop';
 const page=await b.newPage({viewport:mobile?{width:390,height:844}:{width:1440,height:900},isMobile:mobile,hasTouch:mobile});
 const errors=[];
 page.setDefaultTimeout(90000);
 page.on('pageerror',e=>errors.push(String(e)));
 page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 const shot=id=>page.screenshot({path:dir+label+'-'+id+'.jpg',quality:93});
 await page.goto(url+'map512/');
 let pairs=0;
 for(let i=0;i<3;i++){
  await page.locator('#chapters button').nth(i).click();
  for(let j=0;j<3;j++){
   await page.locator('#modes button').nth(j).click();
   await page.waitForFunction(()=>!document.querySelector('#note').innerText.includes('…'));
   const s=await page.evaluate(async()=>{
    const [old,study]=[document.querySelector('#old'),document.querySelector('#study')];
    await Promise.all([old.decode(),study.decode()]);
    const r=document.querySelector('input');
    r.value='58';r.dispatchEvent(new Event('input'));
    return [old.naturalWidth,study.naturalWidth,study.naturalHeight,document.documentElement.scrollWidth<=innerWidth,
       document.querySelector('#view').style.getPropertyValue('--split'),study.src];
   });
   assert.deepEqual(s.slice(0,5),[j?1672:3840,j?1672:3840,j?941:2160,true,'58%']);
   assert(s[5].endsWith(['record-012','red-fleet','record-152'][i]+(j?'-detail.png':'-study.webp')));
   pairs++;
   if(i===j)await shot('cover-'+i);
  }
 }
 console.log(label,pairs,'cover comparisons passed');
 await page.goto(url+'map510/#huai');
 await page.waitForFunction(()=>typeof selectedRoutes!=='undefined'&&selectedRoutes?.date==='20810'&&zoom===24);
 for(const tag of ['huai','fengyi']){
  await page.locator('[data-corridor='+tag+']').click();
  const at=await page.evaluate(()=>[centre,zoom,document.querySelectorAll('#opening option').length,document.getElementById('game').href]);
  assert.deepEqual(at.slice(0,3),[tag==='huai'?[1413.8,829.8]:[1305,758],24,30]);
  assert(at[3].includes('map5='+tag));
  assert((await page.locator('#info h2').innerText()).includes(tag==='huai'?'淮河':'馮翊'));
  assert(await page.locator('#era').isHidden());
  await shot(tag+'-gis');
 }
 await page.locator('#opening').selectOption('18402');
 await page.waitForFunction(()=>selectedRoutes?.date==='18402');
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 await page.locator('#place').selectOption('budu');
 assert(await page.locator('#era').isVisible());
 await page.locator('#roads').uncheck();
 await page.locator('#roads').check();
 console.log(label,'both GIS positions, date and layer changes passed');
 assert.deepEqual(errors,[]);
 await page.close();
}
run(async browser=>{for(const mobile of [false,true])await test(browser,mobile)}).catch(e=>{console.error(e);process.exitCode=1});
