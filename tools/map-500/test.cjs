const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
(async()=>{
 const b=await chromium.launch({channel:'chromium'});
 try{
 for(const [width,height] of [[1440,900],[390,844],[844,390]]){
  const p=await b.newPage({viewport:{width,height},hasTouch:width<1000,isMobile:width<1000});
  const errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  p.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
  await p.goto('http://127.0.0.1:8985/');
  for(const key of ['jiangling','mobei','ganges']){
   await p.locator('[data-region='+key+']').click();
   await p.waitForSelector('[data-loaded='+key+']');
   const status=await p.evaluate(()=>[document.body.scrollWidth,document.body.scrollHeight,document.querySelector('canvas').width,document.querySelector('canvas').height]);
   assert(status[0]<=width&&status[2]===1536&&status[3]===1024);
   console.log(width,key,status,errors);
   assert.deepEqual(errors,[]);
   const shot=async name=>p.screenshot({path:'build/m500/'+name+'.png'});
   if(width===1440||key==='jiangling')await shot(width+'-'+key);
   if(width===1440){
    const [download]=await Promise.all([p.waitForEvent('download'),p.click('#save')]);
    await download.saveAs('build/m500/site/'+key+'-500.png');
   }
   const fingerprint=()=>p.evaluate(()=>document.querySelector('canvas').toDataURL().slice(0,30000));
   const original=await fingerprint();
   await p.click('#native');
   const bounds=await p.locator('#terrain').boundingBox();
   assert(Math.abs(bounds.width-1536)<.1);
   const field=await p.locator('#field').boundingBox();
   const x=field.x+field.width/2,y=field.y+field.height/2;
   await p.mouse.move(x,y);await p.mouse.down();
   await p.mouse.move(x-36,y+10,{steps:3});await p.mouse.up();
   assert((await p.locator('#terrain').boundingBox()).x<bounds.x);
   await p.click('#reset');
   await p.click('#in');assert.notEqual(await p.locator('#level').innerText(),'100%');
   await p.click('#compare');
   assert.notEqual(original,await fingerprint());
   await p.click('#compare');
   assert.equal(original,await fingerprint());
   await p.click('#reset');
   assert.equal(await p.locator('#level').innerText(),'100%');
   for(const control of await p.locator('input:enabled').all()){
    const checked=await control.isChecked();
    await control.click();assert.notEqual(await control.isChecked(),checked);
    await control.click();assert.equal(await control.isChecked(),checked);
   }
  }
  assert.deepEqual(errors,[]);await p.close();
 }
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exit(1)});
