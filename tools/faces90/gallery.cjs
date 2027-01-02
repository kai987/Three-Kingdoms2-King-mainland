'use strict';
const {chromium,webkit}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const out='docs/verification/faces90/',dir=path.resolve('build/faces87/atlas/pose90');
const poses=require('../../docs/verification/faces90/angles.json');
const subjects=require('../../docs/verification/faces90/subjects.json');
const source=file=>'data:image/webp;base64,'+fs.readFileSync(file).toString('base64');
const rows=subjects.map(({key,name,mirrored,file})=>({key,name,mirrored,
 before:{...poses[key].before,src:source('build/faces90/old/'+key+'.webp')},
 after:{...poses[key].after,src:source(file)}}));
fs.mkdirSync(dir,{recursive:true});
const file=path.join(dir,'index.html');
fs.writeFileSync(file,fs.readFileSync(path.join(__dirname,'gallery.html'),'utf8').replace('/*DATA*/',JSON.stringify(rows)));
async function check(engine){
 const b=await engine.launch();
 try{
  const phone=engine===webkit;
  const p=await b.newPage({viewport:phone?{width:390,height:844}:{width:1440,height:950},isMobile:phone,hasTouch:phone});
  p.setDefaultTimeout(12000);
  const errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  await p.goto(pathToFileURL(file).href);
  const decoded=()=>p.evaluate(()=>Promise.all([...document.images].map(i=>i.decode())));
  await decoded();
  assert.equal(await p.locator('main img').count(),40);
  for(const n of [40,160,274]){
   await p.locator('#size [data-v="'+n+'"]').click();
   const sizes=await p.locator('main img').evaluateAll(a=>a.map(i=>i.clientWidth));
   assert(sizes.every(w=>w===sizes[0]&&w>0&&w<=n));
   if(!phone)assert.equal(sizes[0],n);
   assert(await p.evaluate(()=>document.body.scrollWidth<=innerWidth));
   if(!phone&&n===40)await p.screenshot({path:out+'small.png',fullPage:true});
  }
  await p.locator('#A071 button').click();
  await p.locator('#next').click();
  assert.match(await p.locator('#name').textContent(),/崔氏/);
  await p.keyboard.press('ArrowLeft');
  assert.match(await p.locator('#name').textContent(),/董白/);
  await p.locator('#exit').click();
  for(const [v,n] of [['C',10],['D',3],['AM',7],['',20]]){
   await p.locator('#kind [data-v="'+v+'"]').click();
   assert.equal(await p.locator('article').count(),n);
  }
  await decoded(); await p.evaluate(()=>scrollTo(0,0));
  if(phone)await p.screenshot({path:out+'phone.png'});
  else{
   await p.evaluate(()=>document.body.className='print');
   await p.setViewportSize({width:1650,height:800});
   await p.screenshot({path:out+'compare.png',fullPage:true});
   await p.evaluate(()=>{
    document.querySelectorAll('article:nth-child(n+3)').forEach(e=>e.remove());
    document.querySelector('main').style.gridTemplateColumns='repeat(2,1fr)';
    document.querySelector('h1').innerText='董白与崔氏 · 姿态校订';
   });
   await p.setViewportSize({width:1140,height:200});
   await p.screenshot({path:out+'focus.png',fullPage:true});
  }
  assert.deepEqual(errors,[]);
  console.log(b.version(),phone?'mobile':'desktop','verified');
 }finally{await b.close()}
}
check(chromium).then(()=>check(webkit)).catch(e=>{console.error(e);process.exitCode=1});
