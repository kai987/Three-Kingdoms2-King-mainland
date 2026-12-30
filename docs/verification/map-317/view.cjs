'use strict';
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const dir='build/m315/public/map317/';
fs.mkdirSync(dir,{recursive:true});
fs.copyFileSync(__dirname+'/view.html',dir+'index.html');
const table=name=>fs.readFileSync(__dirname+'/'+name+'.tsv','utf8').trim().split('\n').slice(1).map(r=>r.split('\t'));
const aliases=new Map(require('../../../game/data/campaigns/208-10.json').cities.map(c=>[c.id,c.name]));
const audit=new Map(table('audit').map(row=>[row[0],row]));
const entries=table('places').map(p=>({p,a:audit.get(p[0])||[],alias:aliases.get(p[0])||''}));
const focus=['lean','jiangxia','badong','beihai','zhangwu','yiyang_runan','zangke','anding','zhuya','lujiang'];
require('../../../game/map-chronology.js');
const dates=[...require('../../../game/data/campaigns/index.json').catalogs,'supplements/279-11.json'].map(file=>{
 const scene=require('../../../game/data/'+file),date=GameMapChronology.opening(scene);
 return {date,label:Math.floor(date/100)+' 年 '+date%100+' 月',active:scene.active_cities,seats:GameMapChronology.seats(date)};
});
const rank=row=>focus.indexOf(row.p[0])===-1?100:focus.indexOf(row.p[0]);
entries.sort((a,b)=>rank(a)-rank(b));
const html=fs.readFileSync(__dirname+'/places.html','utf8').replace('/*DATES*/[]',()=>JSON.stringify(dates))
 .replace('/*BRIDGES*/[]',()=>JSON.stringify(table('confluences')));
fs.writeFileSync(dir+'places.html',html.replace('/*ROWS*/[]',()=>JSON.stringify(entries).replaceAll('<','\\u003c')));
const regions=[...fs.readFileSync(__dirname+'/view.html','utf8').matchAll(/^ \['(\w+)',/gm)].map(row=>row[1]);
assert.equal(regions.length,8);
for(const region of regions){
 for(const side of ['before','after']){
  const file=region+'-'+side+'.png';
  fs.copyFileSync('build/m317/'+file,dir+file);
 }
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  for(const width of [1360,390]){
   const page=await browser.newPage({viewport:{width,height:940}});
   const errors=[];
   page.on('pageerror',e=>errors.push(e.message));
   await page.goto('http://127.0.0.1:8956/map317/');
   assert.equal(await page.locator('nav button').count(),regions.length);
   for(const button of await page.locator('nav button').all()){
    await button.click();
    await page.evaluate(async()=>{
     await Promise.all([...document.images].map(img=>img.decode()));
     if(document.documentElement.scrollWidth>innerWidth)throw Error('overflow');
     if(before.naturalWidth!==after.naturalWidth||before.naturalHeight!==after.naturalHeight)throw Error('unpaired');
    });
    const range=page.getByRole('slider');
    await range.press('End');assert.equal(await range.inputValue(),'100');
    await range.press('Home');assert.equal(await range.inputValue(),'0');
    await range.dblclick();assert.equal(await range.inputValue(),'50');
   }
   await page.locator('nav button').first().click();
   await page.screenshot({path:'build/m317/gallery-'+width+'.png',fullPage:true});
   await page.goto('http://127.0.0.1:8956/map317/places.html');
   assert.equal(await page.locator('#crossings tr').count(),9);
   const rows=page.locator('#locations tr');
   assert.equal(await rows.count(),214);
   await page.getByRole('searchbox').fill('乐安');
   assert.equal(await rows.count(),1);
   assert((await rows.first().textContent()).includes('臨濟'));
   await page.getByRole('searchbox').clear();
   await page.getByRole('searchbox').fill('北海');
   assert.match(await rows.first().textContent(),/劇/);
   await page.locator('#date').selectOption('27911');
   assert.match(await rows.first().textContent(),/平壽/);
   await page.getByRole('searchbox').fill('lujiang');
   assert.match(await rows.first().textContent(),/皖（吳）/);
   await page.getByRole('searchbox').clear();
   await page.locator('#status').selectOption('原表存疑');
   assert.equal(await rows.count(),10);
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   assert.deepEqual(errors,[]);
   console.log(width,regions.length,'pairs, keyboard, reset, layout, 214 entries, search and 10 unresolved locations verified');
   await page.close();
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
