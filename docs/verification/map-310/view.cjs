'use strict';
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const b='build/m310/',out='build/road-study-5ccedb40/public/surface/';
const {repairs}=JSON.parse(fs.readFileSync(b+'audit.json'));
const rows=repairs.sort((a,b)=>b.cells.length-a.cells.length);
fs.mkdirSync(out,{recursive:true});
const tiles=new Set();
for(const row of rows){
 const width=row.cells.length===1?66:92;
 const bounds=row.cells.map(p=>[2*(p%936)+1,2*Math.floor(p/936)+1]);
 const centre=i=>(Math.min(...bounds.map(p=>p[i]))+Math.max(...bounds.map(p=>p[i])))/2;
 const x=centre(0)-width/2,y=centre(1)-width/3;
 for(let i=Math.floor(x/312);i<=Math.floor((x+width)/312);i++)for(let j=Math.floor(y/300);j<=Math.floor((y+width*2/3)/300);j++)tiles.add('eqc-'+i+'-'+j+'.webp');
}
for(const f of tiles)fs.copyFileSync('game/assets/map-detail/'+f,out+f);
fs.writeFileSync(out+'index.html',fs.readFileSync(__dirname+'/view.html','utf8').replace('/*DATA*/[]',JSON.stringify(rows)));
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  for(const width of [1360,390]){
   const page=await browser.newPage({viewport:{width,height:840}});
   const errors=[];
   page.on('pageerror',e=>errors.push(e.message));
   await page.goto('http://127.0.0.1:8956/surface/');
   for(const r of rows){
    await page.locator('[data-id="'+r.id+'"]').click();
    await page.evaluate(async()=>{
     if(document.documentElement.scrollWidth>innerWidth)throw Error('overflow');
     await Promise.all([...document.querySelectorAll('svg image')].map(n=>{
      const img=new Image();img.src=n.getAttribute('href');return img.decode();
     }));
    });
    assert.equal(await page.locator('svg rect').count(),r.cells.length);
    assert.equal(await page.locator('#area').innerText(),[r.before,r.after].map(n=>n.toLocaleString('en-US')).join(' → '));
    if(r.cells.length>1)await page.screenshot({path:b+r.id+'-'+width+'.png',fullPage:true});
   }
   await page.locator('#mask').click();assert(await page.locator('#marks').isHidden());
   assert.deepEqual(errors,[]);
   console.log(width,rows.length,'locations, overlays, tiles and areas verified');
   await page.close();
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
