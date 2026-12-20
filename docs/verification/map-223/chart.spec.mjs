import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';

test('Gulf ports, two projections and old and new campaign itineraries',async({page},info)=>{
 const errors=[],mode=process.env.MAP223_STATIC==='1'?'static':'local';
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400&&/map-|campaign/.test(r.url()))errors.push(r.status()+' '+r.url());});
 const map=page.locator('#world-map');
 await page.goto('./');
 await expect(page.locator('#begin')).toBeEnabled({timeout:120000});
 await page.locator('#game-loading-start').click();
 await page.locator('#scenario').selectOption('mainland227-02');
 await page.locator('input[name=faction][value=wu]').check();
 await page.locator('#begin').click();
 const modal=page.locator('#event-dialog');
 await expect(modal).toBeVisible({timeout:60000});
 for(let i=0;i<15&&!await modal.locator('[data-embassy-map]').count();i++)await modal.locator('[data-event-next]').click({timeout:3000});
 await expect(modal.locator('[data-event-kind]')).toHaveAttribute('data-event-kind','historical_wu_southern_mission');
 await expect(modal).toContainText('呂岱');
 await expect(modal).toContainText('康泰');
 const shot=async name=>page.screenshot({path:'build/m223/'+mode+'-'+info.project.name+'-'+name+'.jpg',type:'jpeg',quality:90,scale:'css'});
 await modal.locator('img.event-scene').evaluate(img=>img.decode());
 await modal.evaluate(node=>Promise.all(node.getAnimations({subtree:true}).filter(a=>a.effect.getTiming().iterations===1).map(a=>a.finished.catch(()=>{}))));
 await shot('departure');
 await modal.locator('[data-embassy-map]').click();
 const chart=page.locator('#history-svg');
 await expect(chart).toBeVisible();
 await expect(page.locator('#history-region')).toHaveValue('embassy');
 await expect(chart.locator('.embassy-lines path')).toHaveCount(27);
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
 for(const site of ['linyi','oceo','funan','jinlin','dunxun','panpan','langyaxiu','sidiao','yediao','ksetra','pyu','halin','shan']){
  await page.locator('#history-site').selectOption(site);
  await expect(chart.locator('.embassy-lines .current')).not.toHaveCount(0);
 }
 await expect(page.locator('#history-site option[value="jinlin"]')).toContainText('金陳');
 await expect(page.locator('#history-site option[value="langyaxiu"]')).toContainText('狼牙修');
 for(const [site,word] of [['jinlin','太子代征'],['dunxun','五王'],['panpan','婆羅門'],['langyaxiu','傳說']]){
  await page.locator('#history-site').selectOption(site);
  await expect(page.locator('#history-info')).toContainText(word);
  await expect(chart.locator('[data-embassy-leg="'+site+'"].current')).toHaveCount(2);
  if(site==='jinlin'||site==='langyaxiu')await shot(site);
 }
 await page.locator('#history-site').selectOption('funan');
 await expect(page.locator('#history-info')).toContainText('《梁書》');
 await page.locator('#history-projection').click();
 await expect(chart).toHaveAttribute('data-projection','laea',{timeout:30000});
 await expect(chart.locator('.embassy-lines path')).toHaveCount(27);
 await expect(page.locator('#history-site')).toHaveValue('funan');
 for(const site of ['jinlin','langyaxiu']){
  await page.locator('#history-site').selectOption(site);
  await expect(chart.locator('[data-embassy-leg="'+site+'"].current')).toHaveCount(2);
 }
 await page.locator('#history-close').click();
 await expect(modal).toBeVisible();
 await modal.locator('[data-event-next]').click();
 await expect(map.locator('.embassy-lines path')).toHaveCount(21);
 await expect(page.locator('#map-embassy')).toContainText('0/10');
 expect(crossings).toEqual([]);
 if(!info.project.name.startsWith('touch')){
  for(const [file,progress,title,site,count] of [
   ['previous-3-1','3/8',/頓遜的東西市舶/,'dunxun',23],
   ['jinlin','3/10',/金鄰問銀/,'jinlin',27],
   ['langyaxiu','6/10',/狼牙脩的香舟/,'langyaxiu',27]
  ]){
   await page.reload();
   await expect(page.locator('#begin')).toBeEnabled({timeout:120000});
   await page.locator('#game-loading-start').click();
   await page.locator('#load').click();
   await page.locator('#save-file').setInputFiles('build/m223/'+file+'.json');
   await expect(page.locator('#map-embassy')).toContainText(progress,{timeout:30000});
   await expect(modal).not.toBeVisible();
   await expect(map.locator('.embassy-lines path')).toHaveCount(count-6);
   await page.locator('#utility-menu summary').click();
   await page.locator('#event-history').click();
   await modal.getByRole('button',{name:title}).click({timeout:5000});
   await modal.locator('[data-embassy-map]').click();
   await expect(page.locator('#history-site')).toHaveValue(site);
   await expect(chart.locator('.embassy-lines path')).toHaveCount(count);
   await expect(chart.locator('[data-embassy-leg="'+site+'"].current')).toHaveCount(2);
   await page.locator('#history-close').click();
   await expect(modal.locator('[data-event-history-back]')).toBeVisible();
   console.log(file,progress,site,'OK');
  }
 }
 expect(errors).toEqual([]);
});
