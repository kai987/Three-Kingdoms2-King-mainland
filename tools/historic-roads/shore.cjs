'use strict';
const fs=require('node:fs');
const path=require('node:path');
const {pathToFileURL}=require('node:url');
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const root='docs/verification/historic-roads';
const list=JSON.parse(fs.readFileSync(root+'/opening.json')).rows;
const geo=JSON.parse(fs.readFileSync(root+'/corridors.geojson'));
const raw=fs.readFileSync('game/map-road-survey.js','utf8').split('HistoricSurvey=')[1].trim().slice(0,-1);
const {roads,ruxu}=JSON.parse(raw);
const sha=require('node:crypto').createHash('sha256').update(raw).digest('hex');
const points=[...Object.values(roads).flatMap(r=>r[2].map(p=>p[1])),ruxu.access[0][1],ruxu.pier,ruxu.line];
assert.equal(geo.features.length,points.length+1);
geo.features.forEach(({geometry,properties},i)=>{
 assert.equal(properties.source_sha256,sha);
 if(!points[i])return;
 assert.equal(geometry.coordinates.length,points[i].length);
 geometry.coordinates.forEach(([lon,lat],j)=>{
  const [x,y]=points[i][j];
  assert.ok(Math.abs(x/26+72-lon)<1e-8&&Math.abs(50-y/30-lat)<1e-8);
 });
});
(async()=>{
 const browser=await chromium.launch();
 try{
  const page=await browser.newPage({viewport:{width:1440,height:900}});
  const errors=[],result=[];
  page.on('pageerror',e=>{errors.push(e.message);console.error(e.message)});
  await page.goto(pathToFileURL(path.resolve('tools/shore/index.html')).href);
  await page.locator('#historic').check();
  await page.locator('#place').selectOption({label:'秦嶺與米倉'});
  for(const {file,comparisons} of list){
   const date=path.basename(file).slice(0,6).replace('-','');
   await page.locator('#epoch').selectOption(date);
   const keys=await page.locator('[data-survey-road]').evaluateAll(els=>[...new Set(els.map(e=>e.dataset.surveyRoad))].sort());
   assert.deepEqual(keys,[...comparisons[1].added,'baxi:hanzhong:land','hanzhong:jingzhao:ziwu'].sort(),date);
   assert.equal(await page.locator('[data-ruxu]').count(),1);
   result.push({date,keys});
  }
  await page.locator('#historic').uncheck();
  assert.equal(await page.locator('[data-survey-road],[data-ruxu]').count(),0);
  assert.deepEqual(errors,[]);
  fs.writeFileSync(root+'/shore.json',JSON.stringify({sha,result,errors},null,2)+'\n');
  console.log(result.length,'opening overlays match campaign upgrades');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
