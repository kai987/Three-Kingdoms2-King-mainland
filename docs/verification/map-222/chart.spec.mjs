import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';
import {readFileSync} from 'node:fs';

test('Northern Luzon berth in both playable projections',async({page},info)=>{
 const errors=[],mode=process.env.MAP222_STATIC==='1'?'static':'local';
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400&&/map-|campaign/.test(r.url()))errors.push(r.status()+' '+r.url());});
 const map=page.locator('#world-map');
 const route=JSON.parse(readFileSync('game/config/route-geometry.json','utf8')).routes['yizhou:luzon:sea'];
 await page.goto('./');
 await expect(page.locator('#begin')).toBeEnabled({timeout:120000});
 await page.locator('#game-loading-start').click();
 await page.locator('#scenario').selectOption('mainland227-02');
 await page.locator('input[name=faction][value=wu]').check();
 for(const projection of ['eqc','laea']){
  if(projection==='laea')await page.locator('#map-projection').click();
  await expect(map).toHaveAttribute('data-projection',projection,{timeout:15000});
  for(let i=0;i<6 && await page.locator('#map-zoom-in').isEnabled();i++)await page.locator('#map-zoom-in').click();
  await page.locator('#city-jump').selectOption('luzon');
  await page.locator('#dialog').getByRole('button',{name:'關閉資料'}).click({timeout:5000});
  const metrics=await map.evaluate((el,parts)=>{
   const reg=GameMapRegistration;
   const sea=el.querySelector('[data-coastal-route="yizhou-luzon"]');
   const access=el.querySelector('[data-access-road="yizhou-luzon-2"] .road-line');
   const xy=(path,distance)=>{
    const {x,y}=path.getPointAtLength(distance);
    return [x,y];
   };
   const city=reg.position({id:'luzon'}),quay=xy(access,0);
   const dist=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
   const d=parts.map(p=>reg.path(p.d,'luzon'));
   return {city,quay,road:access.getTotalLength(),gap:dist(xy(sea,sea.getTotalLength()),quay),
           error:dist(city,xy(access,access.getTotalLength())),match:d[2]===access.getAttribute('d'),
           visible:getComputedStyle(sea).display!=='none'};
  },route.parts);
  console.log(projection,JSON.stringify(metrics));
  expect(metrics.gap).toBeLessThan(.01);
  expect(metrics.error).toBeLessThan(.01);
  expect(metrics.quay[1]).toBeLessThan(metrics.city[1]);
  expect(metrics.road).toBeLessThan(6);
  expect(metrics.match&&metrics.visible).toBe(true);
  await page.screenshot({path:'build/m222/'+mode+'-'+info.project.name+'-'+projection+'.jpg',type:'jpeg',quality:90,scale:'css'});
 }
 await page.locator('#map-projection').click();
 await expect(map).toHaveAttribute('data-projection','eqc');
 await page.locator('#begin').click();
 const modal=page.locator('#event-dialog');
 await expect(modal).toBeVisible({timeout:60000});
 for(let i=0;i<15&&!await modal.locator('[data-embassy-map]').count();i++)await modal.locator('[data-event-next]').click({timeout:3000});
 await expect(modal.locator('[data-event-kind]')).toHaveAttribute('data-event-kind','historical_wu_southern_mission');
 await expect(modal).toContainText('呂岱');
 await expect(modal).toContainText('康泰');
 const shot=async name=>page.screenshot({path:'build/m222/'+mode+'-'+info.project.name+'-'+name+'.jpg',type:'jpeg',quality:90,scale:'css'});
 await modal.locator('img.event-scene').evaluate(img=>img.decode());
 await modal.evaluate(node=>Promise.all(node.getAnimations({subtree:true}).filter(a=>a.effect.getTiming().iterations===1).map(a=>a.finished.catch(()=>{}))));
 await shot('departure');
 await modal.locator('[data-embassy-map]').click();
 const chart=page.locator('#history-svg');
 await expect(chart).toBeVisible();
 await expect(page.locator('#history-region')).toHaveValue('embassy');
 await expect(chart.locator('.embassy-lines path')).toHaveCount(23);
 await shot('embassy');
 const crossings=await chart.evaluate(async svg=>{
  const img=new Image();img.src=GameMapExtent.asset('land.png');await img.decode();
  const canvas=document.createElement('canvas');canvas.width=img.width;canvas.height=img.height;
  const ctx=canvas.getContext('2d');ctx.drawImage(img,0,0);
  const pixels=ctx.getImageData(0,0,img.width,img.height).data,errors=[];
  for(const line of svg.querySelectorAll('.embassy-lines path.sea')){
   if(line.dataset.embassyLeg==='luzon')continue;
   for(let i=0;i<=line.getTotalLength();i+=.04){
    const p=line.getPointAtLength(i),x=Math.floor(p.x*img.width/1872),y=Math.floor(p.y*img.height/1800);
    if(pixels[4*(y*img.width+x)+3]>128)errors.push([line.dataset.embassyLeg,...GameMapExtent.inverse([p.x,p.y]).map(n=>+n.toFixed(2))]);
   }
  }
  return errors;
 });
 console.log('land crossings',crossings.length,JSON.stringify(crossings.filter((_,i)=>!(i%5)).slice(0,22)));
 for(const site of ['linyi','oceo','funan','dunxun','panpan','sidiao','yediao','ksetra','pyu','halin','shan']){
  await page.locator('#history-site').selectOption(site);
  await expect(chart.locator('.embassy-lines .current')).not.toHaveCount(0);
 }
 await page.locator('#history-site').selectOption('funan');
 await expect(page.locator('#history-info')).toContainText('《梁書》');
 await page.locator('#history-projection').click();
 await expect(chart).toHaveAttribute('data-projection','laea',{timeout:30000});
 await expect(chart.locator('.embassy-lines path')).toHaveCount(23);
 await expect(page.locator('#history-site')).toHaveValue('funan');
 await shot('funan');
 await page.locator('#history-close').click();
 await expect(modal).toBeVisible();
 await modal.locator('[data-event-next]').click();
 await expect(map.locator('.embassy-lines path')).toHaveCount(17);
 await expect(page.locator('#map-embassy')).toContainText('0/8');
 expect(crossings).toEqual([]);
 if(!info.project.name.startsWith('touch')){
  await page.reload();
  await expect(page.locator('#begin')).toBeEnabled({timeout:120000});
  await page.locator('#game-loading-start').click();
  await page.locator('#load').click();
  await page.locator('#save-file').setInputFiles('build/m222/funan.json');
  await expect(page.locator('#map-embassy')).toContainText('2/8',{timeout:30000});
  await expect(modal).not.toBeVisible();
  await page.locator('#utility-menu summary').click();
  await page.locator('#event-history').click();
  await modal.getByRole('button',{name:/舟入扶南/}).click({timeout:5000});
  await expect(modal).toContainText('王廷');
  await modal.locator('[data-embassy-map]').click();
  await expect(page.locator('#history-site')).toHaveValue('funan');
  await expect(chart.locator('[data-embassy-leg="funan"].current')).toHaveCount(2);
  await page.locator('#history-close').click();
  await expect(modal.locator('[data-event-history-back]')).toBeVisible();
 }

 expect(errors).toEqual([]);
});
