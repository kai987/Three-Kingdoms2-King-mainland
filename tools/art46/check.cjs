'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const {pathToFileURL}=require('node:url');
const path=require('node:path'),fs=require('node:fs'),assert=require('node:assert/strict'),sharp=require('sharp');
const {hash,scope,base,ids,root}=require('./scope.cjs');
const installed=require('../../docs/verification/art46/installed.json');
const old=require('../../docs/verification/art45/installed.json');
const thumbs=require('../../docs/verification/art46/thumbs.json');
const dir='build/art31/local/covers40/oil46/';
const refs=require('./references.cjs');
async function test(){
 assert.equal(scope.length,195);
 assert.equal(new Set(scope.map(i=>base[i].key)).size,161);
 const unique=new Set();
 for(const i of scope){
  const b=base[i],p='/'+b.path,r=installed[p]||old[p];
  assert.equal(i,r.id);
  assert.equal(hash(fs.readFileSync('build/art39/site'+p)),r.sha,p);
  assert.equal(hash(fs.readFileSync(dir+i+'.webp')),r.sha);
  assert.equal(hash(fs.readFileSync(dir+i+'-old.webp')),r.old);
  const m=await sharp(dir+i+'.webp').metadata();
  assert.deepEqual([m.width,m.height],[1080,1080]);
  assert(!unique.has(r.sha),i+' duplicated');unique.add(r.sha);
  if(!ids.includes(i))continue;
  const record=JSON.parse(fs.readFileSync(path.join(process.env.ART46_INPUT||root+'input',r.source)+'.json'));
  if(refs[i])assert(record.refs.includes(root+'ref/c'+i+'.png'));
  if(record.refs[0].includes('/input/')){
    const parent=Object.values(installed).find(v=>v.input===record.inputs[0]);
    assert(parent&&parent.key===b.key,i+' missing selected face source');
  }
  if(b.group.toLowerCase().includes('royal')){
    assert.equal(r.material,[599,1250,1254,1258,1264].includes(i)?'coral':'jade');
    for(const side of [r.front,r.rear]){
      assert.equal(new Set(side.map(t=>t[0])).size,12);
      for(const [x,y,h] of side){
        assert(x*r.native/1024-r.left>7&&x*r.native/1024-r.left<1073);
        assert(y*r.native/1024>r.top&&(y+h)*r.native/1024-r.top<1080);
      }
    }
  }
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
   await page.locator('article').first().waitFor();
   await page.screenshot({path:root+'compare-'+width+'.png'});
   for(const [k,count] of [['定稿',12],['冕服',15],['全部',195]]){
    await page.getByRole('button',{name:k,exact:true}).click();
    assert.equal(await page.locator('article').count(),count);
   }
   await page.evaluate(async()=>{
    const images=[...document.querySelectorAll('main img')];
    for(let k=0;k<images.length;k+=8)await Promise.all(images.slice(k,k+8).map(im=>{
     im.loading='eager';
     return im.decode();
    }));
    if(document.documentElement.scrollWidth>innerWidth)throw Error('overflow');
   });
   await page.locator('input').fill('刘协');
   assert.equal(await page.locator('article').count(),6);
   await page.locator('figure button').first().click();
   for(const id of ['new','old','cover','style']){
    await page.locator('#'+id).click();
    const src=await page.locator('#big').evaluate(async im=>{
     await im.decode();
     const r=im.getBoundingClientRect();
     if(r.left<0||r.right>innerWidth||r.bottom>innerHeight)throw Error('dialog bounds');
     return im.src;
    });
    assert(src.endsWith({new:'/9.webp',old:'/9-old.webp',cover:'/9-cover.png',style:'/record-183.webp'}[id]));
   }
   await page.locator('#close').click();
   await page.close();
   console.log(width,'195 pairs, reference covers, search, zoom, bounds OK');
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close()}
}
test().catch(e=>{console.error(e);process.exitCode=1});
