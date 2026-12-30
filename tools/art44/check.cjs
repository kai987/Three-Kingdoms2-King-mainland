'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const {pathToFileURL}=require('node:url');
const fs=require('node:fs');
const path=require('node:path');
const sharp=require('sharp');
const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const {boards}=require('../art40/regalia.cjs');
const {mount,mounts}=require('../art40/mounts.cjs');
const {base,read,chosen}=require('./reference.cjs');
const thumbs=require('../../docs/verification/art44/thumbs.json');
const hash=b=>createHash('sha256').update(b).digest('hex');
const stock=process.env.ART40_INPUT||'build/art40/input';
const data=process.env.ART44_INPUT||'build/art44/input';
const proof='docs/verification/art44/';
const dir='build/art31/local/covers40/joins/';
async function plates(){
 const rows=['id,contact_x,contact_y,foot_x,foot_y,height'];
 const input=JSON.parse(fs.readFileSync(path.join(stock,'mounts.json')));
 assert.equal(input.referenceHashes[0],hash(fs.readFileSync(path.join(data,'oc.jpg'))));
 const ref=JSON.parse(fs.readFileSync(path.join(data,'supports.json')));
 for(const [i,name] of ref.paths.entries())assert.equal(ref.referenceHashes[i],hash(fs.readFileSync(path.join(data,path.basename(name)))));
 for(const b of Object.values(boards)){
   const [x,y]=b.c,[,,,[bx,by]]=mounts[b.tile];
   const alpha=await sharp(await mount(stock,b,512)).extractChannel('alpha').raw().toBuffer();
   // Continuous opaque painted material on the centreline of the support.
   for(let j=2;j<by-y-2;j++){
    const col=x+Math.round((bx-x)*j/(by-y));
    assert(alpha[512*(y+j)+col]>248,'broken join '+b.tile);
   }
   const id=Object.keys(boards).find(id=>boards[id]===b);
   rows.push([id,x,y,bx,by,by-y].join(','));
 }
 fs.writeFileSync(proof+'contacts.csv',rows.join('\n')+'\n');
}
async function portraits(){
 const results=['id,side,face_mae'];
 const check=p=>assert(fs.readFileSync(p).equals(fs.readFileSync('build/art40/site/'+p.slice(5))),p);
 for(const [file,meta] of Object.entries(thumbs)){
  assert(!fs.existsSync('build/art40/site/'+file.slice(5)),'legacy thumb unexpectedly bundled');
  const bytes=fs.readFileSync(file);
  assert.equal(hash(bytes),meta.sha);
  const {width,height}=await sharp(bytes).metadata();
  assert.equal(width,176);assert.equal(height,176);
 }
 for(const [i,b] of Object.entries(base)){
   if(!b.look.includes('冕服'))continue;
   const file='game/'+b.path;
   check(file);
   const old=read(i),now=fs.readFileSync(file);
   const w=(await sharp(now).metadata()).width;
   assert.equal(!now.equals(old),chosen.includes(+i));
   const face=f=>sharp(f).extract({left:Math.round(.26*w),top:Math.round(.35*w),width:Math.round(.48*w),height:Math.round(.38*w)}).removeAlpha().raw().toBuffer();
   const [a,z]=await Promise.all([face(old),face(now)]);
   let sum=0;
   for(let j=0;j<a.length;j++)sum+=Math.abs(a[j]-z[j]);
   assert(sum/a.length<3.5,'face changed '+i);
   results.push([i,w,(sum/a.length).toFixed(4)].join(','));
 }
 assert.equal(results.length,20);
 fs.writeFileSync(proof+'faces.csv',results.join('\n')+'\n');
}
async function gallery(){
 const browser=await chromium.launch();
 try{
  const page=await browser.newPage();
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
  for(const [width,url] of [[1240,pathToFileURL(dir+'index.html').href],[390,process.argv[2]||pathToFileURL(dir+'index.html').href]]){
   await page.setViewportSize({width,height:844});
   await page.goto(url);
   for(const [key,count] of [['covers',11],['portraits',5],['others',15]]){
    await page.locator('nav a[href="#'+key+'"]').click();
    await page.locator('nav a[href="#'+key+'"][aria-current="true"]').waitFor();
    assert.equal(await page.locator('article').count(),count);
    await page.evaluate(async()=>{
      if(document.documentElement.scrollWidth>innerWidth)throw Error('overflow');
      await Promise.all([...document.querySelectorAll('article img')].map(im=>im.decode()));
      for(const link of document.querySelectorAll('article a')){
       const img=new Image();img.src=link.href;await img.decode();
      }
    });
    const open=page.locator('article footer button');
    for(let i=0;i<await open.count();i++){
     await open.nth(i).click();
     const opts=page.locator('dialog footer button');
     assert.equal(await opts.count(),3);
     for(let j=2;j>=0;j--){
      await opts.nth(j).click();
      await page.locator('dialog img').evaluate(im=>im.decode());
     }
     await page.locator('dialog header button').click();
    }
    await page.locator('article figure button').last().click();
    await page.locator('dialog img').evaluate(im=>im.decode());
    await page.keyboard.press('Escape');
   }
   console.log('Gallery',width,'31 records, 15 original motif comparisons');
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close()}
}
(async()=>{await plates();await portraits();await gallery()})().catch(e=>{console.error(e);process.exitCode=1});
