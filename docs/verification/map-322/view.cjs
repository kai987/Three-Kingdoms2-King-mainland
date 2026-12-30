'use strict';
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const dir='build/m315/public/map320/';
fs.mkdirSync(dir,{recursive:true});
const names=new Map(require('../../../game/data/campaigns/208-10.json').cities.map(c=>[c.id,c.name]));
for(const [id,name] of Object.entries({shule:'疏勒',jinlin:'金邻',okjeo:'沃沮',baekje:'百济',wusun:'乌孙',mathura:'秣菟罗',kausambi:'憍赏弥',madurai:'马杜赖',pataliputra:'华氏城',zhangzhung:'象雄',funan:'扶南',ksetra:'室利差呾罗'}))names.set(id,name);
const audit=fs.readFileSync(__dirname+'/audit.tsv','utf8').trim().split('\n').slice(1).map(line=>{
 const [no,id,x,y,length,,action,,type]=line.split('\t');
 assert(names.has(id));
 return [no,names.get(id),length,action,type,x+' · '+y];
});
const angles=fs.readFileSync(__dirname+'/wide-forks.tsv','utf8').trim().split('\n').filter(r=>r.startsWith('mainland208-10-1\t')).map(r=>{
 const [,xy,degrees,id,n,d,type]=r.split('\t');
 assert(names.has(id));
 return [names.get(id),degrees+'°',n,d,type,xy.replace(',',' · ')];
});
assert.equal(angles.length,36);
fs.writeFileSync(dir+'index.html',fs.readFileSync(__dirname+'/view.html','utf8').replace('/*ANGLES*/[]',()=>JSON.stringify(angles)).replace('/*REVIEW*/[]',()=>JSON.stringify(audit)));
const regions=[...fs.readFileSync(__dirname+'/view.html','utf8').matchAll(/^ \['(\w+)',/gm)].map(row=>row[1]);
assert.equal(regions.length,12);
for(const region of regions){
 for(const side of ['before','after']){
  const file=region+'-'+side+'.png';
  fs.copyFileSync((side==='after'?'build/m322/':'build/m320/')+file,dir+file);
  if(side==='before')fs.copyFileSync('build/m322/'+file,dir+region+'prior-before.png');
 }
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  for(const width of [1360,390]){
   const page=await browser.newPage({viewport:{width,height:940}});
   const errors=[];
   page.on('pageerror',e=>errors.push(e.message));
   await page.goto('http://127.0.0.1:8956/map320/');
   assert.equal(await page.locator('nav button').count(),regions.length);
   for(const button of await page.locator('nav button').all()){
    await button.click();
    await page.evaluate(async()=>{
     await Promise.all([...document.images].map(img=>img.decode()));
     if(document.documentElement.scrollWidth>innerWidth)throw Error('overflow');
     if(before.naturalWidth!==after.naturalWidth||before.naturalHeight!==after.naturalHeight)throw Error('unpaired');
    });
    for(const value of ['319','321']){
     await page.locator('#edition').selectOption(value);
     await page.evaluate(()=>document.getElementById('before').decode());
     assert.equal((await page.locator('#before').getAttribute('src')).includes('prior'),value==='321');
    }
    const zoom=page.locator('#zoom');
    await zoom.click();
    assert.equal(await page.locator('figure.zoom').count(),0);
    await zoom.click();
    assert.equal(await page.locator('figure.zoom').count(),1);
    const range=page.getByRole('slider');
    await range.press('End');assert.equal(await range.inputValue(),'100');
    await range.press('Home');assert.equal(await range.inputValue(),'0');
    await range.dblclick();assert.equal(await range.inputValue(),'50');
   }
   await page.locator('nav button').first().click();
   await page.screenshot({path:'build/m322/gallery-'+width+'.png',fullPage:true});
   await page.locator('a[href="#audit"]').click();
   for(const [value,n] of [['',44],['共用',15],['保留',11],['清除岔尾',9],['相邻分支调整',9]]){
    await page.locator('#filter').selectOption(value);
    assert.equal(await page.locator('#audit tbody tr').count(),n);
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   }
   assert.deepEqual(errors,[]);
   console.log(width,regions.length,'pairs, keyboard, reset, layout, zoom verified');
   await page.close();
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
