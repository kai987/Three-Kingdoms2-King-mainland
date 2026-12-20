import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';

test('Map 2.21 northern districts from setup to population',async({page},info)=>{
 const touch=info.project.name.startsWith('touch'),errors=[];
 const mode=process.env.MAP221_STATIC==='1'?'static':'local';
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400&&/map-|campaign/.test(r.url()))errors.push(r.status()+' '+r.url());});
 const map=page.locator('#world-map'),jump=page.locator('#city-jump');
 const shot=async id=>page.screenshot({path:'build/m221/'+mode+'-'+(touch?'touch-':'')+id+'.jpg',type:'jpeg',quality:88,scale:'css'});
 const checkNames=async()=>{
  for(const [id,label] of Object.entries({shangjun:'上郡',dingxiang:'定襄',shuofang:'朔方',wuyuan:'五原',taiyuan:'太原',henan:'洛陽',jingzhao:'長安',qi:'齊郡'})){
   await expect(jump.locator('option[value="'+id+'"]')).toContainText(label);
   await expect(map.locator('.city-hit[data-city="'+id+'"]')).toHaveAttribute('aria-label',new RegExp('^'+label));
  }
 };
 const toggle=async target=>{
  await page.locator('#map-projection').click();
  await expect(map).toHaveAttribute('data-projection',target,{timeout:15000});
 };
 await page.goto('./');
 await expect(page.locator('#begin')).toBeEnabled({timeout:120000});
 await page.locator('#game-loading-start').click();
 await page.locator('#scenario').selectOption('mainland217-07');
 await page.locator('input[name=faction][value=wei]').check();
 await expect(map).toHaveAttribute('data-projection','eqc');
 await checkNames();
 await page.locator('#map-districts').click();
 for(const p of ['eqc','laea']){
  if(p==='laea')await toggle(p);
  const misses=await map.locator('[data-district]').evaluateAll(rows=>rows.filter(path=>
    !path.isPointInFill(new DOMPoint(...GameMapRegistration.position({id:path.dataset.district})))).map(p=>p.dataset.district));
  expect(misses).toEqual([]);
  for(const key of ['shangjun','dingxiang']){
   await jump.selectOption(key);
   await expect(page.locator('#district-name')).toContainText(key==='shangjun'?'上郡':'定襄');
   expect(Number((await map.locator('[data-district="'+key+'"]').getAttribute('data-area')))).toBeGreaterThan(0);
  }
  await checkNames();
  await shot(p);
 }
 await page.locator('#map-history').click();
 for(const [id,seat] of [['dingxiang','善無'],['shangjun','膚施'],['shuofang','臨戎']]){
  await page.locator('#history-site').selectOption(id);
  await expect(page.locator('#history-info')).toContainText(seat);
 }
 await page.locator('#history-close').click();
 await page.locator('#map-districts').click();
 await toggle('eqc');
 await page.locator('#begin').click();
 await expect(page.locator('body')).not.toHaveClass(/\bbusy\b/);
 const modal=page.locator('#event-dialog');
 for(let n=0;n<15&&await modal.isVisible();n++){
  const skip=modal.locator('[data-event-skip]');
  await (await skip.count()?skip:modal.locator('[data-event-next]')).click();
 }
 await checkNames();
 await page.locator('#map-find').click();
 for(const [query,name] of [['善無','定襄'],['膚施','上郡'],['臨戎','朔方']]){
  await page.locator('#map-query').fill(query);
  await expect(page.locator('#map-matches button')).toHaveCount(1);
  await expect(page.locator('#map-matches button')).toContainText(name);
 }
 await page.locator('#map-matches button').click();
 await expect(jump).toHaveValue('shuofang');
 for(let i=0;i<3;i++)await page.locator('#map-labels').click();
 for(const [id,label] of [['shuofang','朔方'],['shangjun','上郡'],['dingxiang','定襄']]){
  await expect(map.locator('[data-city-label="'+id+'"]')).toHaveText(label);
 }
 await jump.selectOption('shangjun');
 await shot('campaign');
 await page.locator('#map-topics [data-topic=people]').click();
 await page.locator('#topic-index').click();
 await page.locator('[data-people-metric=density]').click();
 await page.keyboard.press('Escape');
 const densities=()=>map.locator('.people-column').evaluateAll(rows=>rows.map(n=>[n.dataset.site,n.dataset.density]));
 const base=await densities();
 expect(base).toHaveLength(145);
 for(const key of ['shangjun','dingxiang'])expect(Number(new Map(base).get(key))).toBeGreaterThan(0);
 await toggle('laea');
 expect(await densities()).toEqual(base);
 await shot('population');
 expect(errors).toEqual([]);
});
