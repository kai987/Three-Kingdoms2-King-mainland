const {chromium}=require('node:module').createRequire(process.cwd()+'/tools/browser-tests/package.json')('playwright');
const assert=require('node:assert/strict');
(async()=>{
const browser=await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
try{
const page=await browser.newPage({viewport:{width:1160,height:780}});
const errors=[];page.on('pageerror',err=>errors.push(String(err)));
await page.goto(require('node:url').pathToFileURL('build/m551/index.html').href);
for(const width of [1160,390]){
 await page.setViewportSize({width,height:width===390?844:780});
 for(let i=0;i<4;i++){
  await page.locator('#rivers button').nth(i).click();
  const buttons=page.locator('#versions button');
  assert.equal(await buttons.count(),i?2:4);
  for(let j=0;j<await buttons.count();j++){
   await buttons.nth(j).click();
   assert.equal((await page.locator('#status').textContent()).includes('相通'),i===0&&(j===0||j===3));
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  }
  if(!i){
   await buttons.nth(2).click();
   await page.locator('#lines').check();
   assert.equal(await page.locator('ellipse').count(),1);
   await page.screenshot({path:'build/m551/report-'+width+'.jpg',quality:77});
  }
 }
 console.log(width,'4 sites, 10 states, city and channel overlays OK');
}
assert.deepEqual(errors,[]);
}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
const season=require('../../game/map-landscape.js');
const months=Array.from({length:12},(_,i)=>i+1);
const names=months.map(m=>season.seasonName(m)).join('');
assert.equal(names,'冬冬春春春夏夏夏秋秋秋冬');
const calm=months.map(m=>season.paint(m,[],x=>x).replace(/data-season="[^"]+"/,''));
assert.equal(new Set(calm).size,1);
assert(!calm[0].includes('<image'));
console.log(names,'same calm landscape layer without month-specific images');
