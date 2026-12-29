'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const {pathToFileURL}=require('node:url');
const fs=require('node:fs');
const assert=require('node:assert/strict');
const {hash}=require('./assemble.cjs');
const installed=require('../../docs/verification/art45/installed.json');
const thumbs=require('../../docs/verification/art45/thumbs.json');
const dir='build/art31/local/covers40/oil45/';
async function test(){
 for(const [p,r] of Object.entries(installed)){
   assert.equal(hash(fs.readFileSync('build/art39/site'+p)),r.sha,p);
   assert.equal(hash(fs.readFileSync(dir+r.id+'.webp')),r.sha);
   assert.equal(hash(fs.readFileSync(dir+r.id+'-old.webp')),r.old);
 }
 for(const [file,row] of Object.entries(thumbs)){
   assert(!fs.existsSync('build/art39/site/'+file.slice(5)),file);
   assert.equal(hash(fs.readFileSync(file)),row.sha);
 }
 const browser=await chromium.launch();
 const errors=[];
 try{
  for(const [width,url] of [[1120,pathToFileURL(dir+'index.html').href],[390,process.argv[2]||pathToFileURL(dir+'index.html').href]]){
   const page=await browser.newPage({viewport:{width,height:844},hasTouch:width===390});
   page.on('pageerror',e=>errors.push(e.message));
   page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
   await page.goto(url);
   for(const key of ['cao','liu','sun']){
    await page.locator('nav a[href="#'+key+'"]').click();
    await page.locator('nav a[href="#'+key+'"][aria-current="true"]').waitFor();
    const count=key==='sun'?6:3;
    assert.equal(await page.locator('article').count(),count);
    await page.evaluate(async()=>{
      await Promise.all([...document.querySelectorAll('main img')].map(im=>im.decode()));
      if(document.documentElement.scrollWidth>innerWidth)throw Error('overflow');
    });
    if(key==='cao')await page.screenshot({path:'build/art45/compare-'+width+'.png'});
    for(let i=0;i<count;i++){
      await page.locator('figure button').nth(i*2).click();
      for(const variant of ['old','new']){
        await page.locator('#'+variant).click();
        const src=await page.locator('#big').evaluate(async im=>{
          await im.decode();
          const r=im.getBoundingClientRect();
          if(r.left<0||r.right>innerWidth||Math.abs(r.width-r.height)>.1)throw Error('dialog bounds');
          return im.src;
        });
        assert.equal(src,await page.locator('article').nth(i).locator('img').nth(+(variant==='new')).evaluate(im=>im.src));
      }
      await page.locator('#close').click();
    }
   }
   await page.close();
   console.log(width,'all 12 old/new pairs, reference covers, full-size toggles and bounds OK');
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close()}
}
test().catch(e=>{console.error(e);process.exitCode=1});
