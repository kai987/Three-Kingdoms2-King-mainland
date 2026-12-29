'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict'),fs=require('node:fs');
const {pathToFileURL}=require('node:url');
const sharp=require('sharp'),crypto=require('node:crypto');
const installed=process.argv.includes('--installed-53');
const out='build/art31/local/covers40/oil'+(installed?'53':'52')+'/';
const url=process.argv.slice(2).find(arg=>!arg.startsWith('--'))||pathToFileURL(out+'index.html').href;
const {items,assets}=JSON.parse(fs.readFileSync(out+'edition.json'));
const poses=JSON.parse(fs.readFileSync(out+'poses.json'));
const sha=f=>crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex');
async function check(){
  assert.equal(items.length,31);
  assert.equal(Object.keys(poses).length,19);
  for(const row of items.filter(r=>!r.cover)){
    const v=poses[row.id];
    assert(v.pose_ok && Math.abs(v.yaw)<=25 && v.pitch<=16 && v.pitch> -10,row.id);
    if(row.front)assert(Math.abs(v.yaw)<10 && v.pitch<=0 && row.ratio<row.oldRatio,row.id);
  }
  for(const [dest,v] of Object.entries(assets)){
    assert.equal(sha(dest),installed?v.sha:v.base,dest);
    assert.equal(sha(out+v.file),v.sha);
    const {width,height}=await sharp(out+v.file).metadata();
    const dim=v.file.startsWith('large/')?[3840,2160]:v.file.startsWith('thumb/')?[176,176]:
      v.file.includes('royal-')?[1080,1080]:[1672,941];
    assert.deepEqual([width,height],dim,v.file);
  }
  const browser=await chromium.launch();
  try{
    const results=[];
    for(const width of [390,1440]){
      const page=await browser.newPage({viewport:{width,height:width===390?844:900}});
      const errors=[];
      page.on('pageerror',err=>errors.push(err.message));
      page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
      await page.goto(url+'#royal-1170');
      await page.evaluate(()=>window.ready);
      assert.equal(await page.locator('article').count(),31);
      assert.equal(await page.locator('.detail').count(),12);
      const count=await page.locator('figure img').evaluateAll(list=>list.filter(i=>i.naturalWidth>0).length);
      assert.equal(count,86);
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      const top=await page.locator('#royal-1170').evaluate(n=>n.getBoundingClientRect().top);
      assert(Math.abs(top-10)<=1,top);
      for(const {id,mirror,cover,front,strands,ratio} of items){
        if(!cover) {
          const label=await page.locator('#'+id+' p').innerText();
          assert(label.includes(front?ratio.toFixed(2)+' 倍':strands+' 串'),id);
          assert.equal(label.includes('待修'),strands!==12,id);
        }
        const pair=page.locator('#'+id+(cover?' .detail':' .pair'));
        await pair.locator('img').last().click();
        await page.evaluate(()=>document.querySelector('dialog img').decode());
        const zoom=page.locator('dialog img');
        assert.equal(await zoom.getAttribute('src'),(cover?'after-detail/':'after/')+id+'.webp');
        assert.equal(await zoom.evaluate(e=>e.classList.contains('flip')),!!mirror,id);
        await page.keyboard.press('ArrowLeft');
        await page.evaluate(()=>document.querySelector('dialog img').decode());
        assert.equal(await zoom.getAttribute('src'),(cover?'before-detail/':'before/')+id+'.webp');
        await page.keyboard.press('Escape');
      }
      assert.equal(await page.locator('a[download]').getAttribute('href'),'images.zip');
      assert.equal(await page.locator('header a[href="game/"]').count(),1);
      await page.locator('select').selectOption('royal-7');
      await page.locator('#royal-7').screenshot({path:out+'review-'+width+'.jpg',quality:92});
      assert.deepEqual(errors,[]);
      results.push({width,images:count,comparisons:items.length,errors});
      await page.close();
    }
    fs.writeFileSync(out+'checked.json',JSON.stringify(results,null,2)+'\n');
    console.log(results);
  }finally{await browser.close()}
}
check().catch(e=>{console.error(e);process.exitCode=1});
