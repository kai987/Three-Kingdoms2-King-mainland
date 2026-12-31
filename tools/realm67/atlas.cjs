'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict'),fs=require('node:fs'),{execFileSync}=require('node:child_process');
const url=new URL(process.argv[2]||'http://127.0.0.1:18966/');
assert.equal(url.hostname,'127.0.0.1');
const out=process.argv[3]||'build/realm67';
const before=execFileSync('git',['show','7d58a80a375581bfae1c51c44c87ed78dff02f95:game/map-realms.js'],{encoding:'utf8'});
const current=fs.readFileSync('game/map-realms.js','utf8');
const prev=before.slice(before.indexOf('function titleSites('),before.indexOf(' // A province is')).replace('titleSites(','oldSites(');
// Compare two independent layout calls with identical live territory, seat and locale data.
const audit=current.replace(' function titleSites(',prev+' function titleSites(').replace(
 'anchors=titleSites(shape,shape.survey??sites,owners,labels,seats);',`
 const places=shape.survey??sites;
 const then=oldSites(shape,places,owners,labels,seats);
 anchors=titleSites(shape,places,owners,labels,seats);
 const {grid,zones}=shape;
 globalThis.auditRows=anchors.map(({i,x,y,area,size,vertical},j)=>{
  const t=then[j],k=Math.floor((y-grid.oy)/grid.step)*grid.width+Math.floor((x-grid.ox)/grid.step);
  if(anchors.length!==then.length||t.i!==i||t.area!==area||owners[zones[k]-1]!==owners[i]||grid.costs[k]===3)
   throw Error('title region changed: '+owners[i]);
  if(Math.floor(8+Math.sqrt(area)*.032)<=50&&(size!==t.size||x!==t.x||y!==t.y||t.vertical!==vertical))
   throw Error('small realm moved');
  return [owners[i],labels[i],area,t.size,size,t.x,t.y,x,y];
 });
 `);
fs.mkdirSync(out,{recursive:true});
(async()=>{
 const browser=await chromium.launch(),errors=[];
 const rows=[['scenario','full','owner','name','area','old','size','oldX','oldY','x','y']];
 try{
  const page=await browser.newPage({viewport:{width:1480,height:916},reducedMotion:'reduce'});
  page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/map-realms.js*',r=>r.fulfill({contentType:'text/javascript',body:audit}));
  await page.goto(new URL('#oil',url).href);
  await page.locator('#game-loading-start:enabled').click({timeout:90000});
  const ids=await page.locator('[data-chapter]').evaluateAll(els=>els.map(el=>el.dataset.chapter));
  assert.equal(ids.length,30);
  for(const full of [false,true]){
   await page.locator('#full-world').evaluate((el,f)=>{if(el.checked!==f)el.click()},full);
   for(const id of ids){
    await page.locator('[data-chapter="'+id+'"]').evaluate(el=>el.click());
    await page.waitForFunction(([id,f])=>setupPreview?.id===id&&!!setupPreview.full_world===f,[id,full]);
    assert.deepEqual(errors,[]);
    const result=await page.evaluate(()=>[auditRows,document.querySelectorAll('.realm-title').length]);
    assert.equal(result[0].length,result[1]);
    for(const row of result[0]){
     rows.push([id,+full,...row]);
     if(row[3]!==row[4])console.log(id,+full,...row.slice(0,5));
    }
   }
  }
  fs.writeFileSync(out+'/sites.tsv',rows.map(r=>r.join('\t')).join('\n')+'\n');
  const jin=rows.slice(1).filter(([id,,owner,,area])=>id==='mainland279-11'&&owner==='wei'&&area>2e6);
  assert.equal(jin.length,2);
  assert(jin.every(r=>r[6]>=r[5]*1.2));
  assert(rows.slice(1).every(r=>r[6]>=r[5]),'other realm shrank');
  console.log('Paired labels',rows.length-1);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
