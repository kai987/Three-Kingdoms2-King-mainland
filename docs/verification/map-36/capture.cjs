// Run from the repository root against the locally built static site.
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const hash=value=>require('node:crypto').createHash('sha256').update(JSON.stringify(value)).digest('hex');
const target='build/m36/';
fs.mkdirSync(target,{recursive:true});
const views=[
 ['xu','yingchuan',1085,479,16],['qilian','badong',701,349,15],['dadu','badong',781,501,14],
 ['nanpan','badong',807,714,14],['yalu','badong',1458,242,15],['nu','badong',686,657,16],
 ['ye','wei',1111,411,24],['yang','nanjun',1095.5,605,19],['badong','badong',986,550,21],
 ['coast','donglai',1291,362,13],['steppe','badong',886,130,4.1],
 ['altai','badong',547,98,8],['khangai','badong',725,85,9],['khentii','badong',960,58,9],
 ['gobi','badong',843,182,9],['east','badong',1150,89,9],
 ['far','wei',1111,411,7.10],['near','wei',1111,411,7.2]
];
async function capture(browser,baseline){
 const page=await browser.newPage({viewport:{width:1800,height:1060},reducedMotion:'reduce'});
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
 await page.goto('http://127.0.0.1:'+(baseline?8951:8947)+'/Three-Kingdoms2-King-mainland/#red-fleet');
 await page.locator('#game-loading-start').click({timeout:165000});
 await page.locator('input[name=faction][value=wei]').check();
 await page.mouse.move(5,5);
 await page.evaluate(()=>document.fonts.ready);
 const rows={};
 async function save(name){
  const map=page.locator('#world-map');
  await page.mouse.move(5,5);
  await page.waitForTimeout(550);
  const data=await map.evaluate(async svg=>{
   const values=(selector,attrs)=>Array.from(svg.querySelectorAll(selector),el=>attrs.map(attr=>el.getAttribute(attr)));
   const tiles=values('#map-detail image',['data-tile','href']);
   for(const [,url] of tiles){const pic=new Image();pic.src=url;await pic.decode()}
   return {box:svg.getAttribute('viewBox'),tiles:tiles.map(t=>t[0]),shipping:svg.querySelectorAll('#merchant-shipping>use').length,
    cities:Array.from(svg.querySelectorAll('.city-hit'),c=>[c.dataset.city,c.dataset.owner,...['x','y','width','height','transform'].map(k=>c.querySelector('.city-hit-area').getAttribute(k))]),
    roads:values('#map-land-geometry,path.road-underlay',['d']),
    water:values('.river-lane,.coastal-lane,[data-work-channel]',['d']),
    bridges:values('[data-river-bridge]>path:first-child',['d'])};
  });
  if(name==='ye'||name==='coast'){
   console.log(name,await map.evaluate(svg=>{
    const {x,y,width,height}=svg.viewBox.baseVal;
    const shown=node=>{const b=node.getBBox(); return b.x+b.width>x&&b.y+b.height>y&&b.x<x+width&&b.y<y+height};
    return {x,y,width,height,canals:[...svg.querySelectorAll('[data-work-channel]')].filter(shown).map(c=>[c.dataset.workChannel,c.getAttribute('d').slice(0,82)]),
     boats:[...svg.querySelectorAll('#merchant-shipping>use')].filter(node=>{
      const {e,f}=node.transform.baseVal.consolidate().matrix;
      return e>x&&f>y&&e<x+width&&f<y+height;
     }).map(node=>[node.getAttribute('href'),node.getAttribute('transform')])};
   }));
  }
  const {box,tiles,shipping,...layers}=data;
  rows[name]={box,tiles,shipping,geometry:Object.fromEntries(Object.entries(layers).map(([k,v])=>[k,[v.length,hash(v)]]))};
  if(!['grand','far','steppe'].includes(name))assert(tiles.length>0);
  else assert.equal(tiles.length,0);
  const suffix=baseline?'before':'after';

  await map.screenshot({path:target+name+(baseline?"-old":"-map")+".png"});
  if(!baseline&&name==='near'){
   // Repeat the exact same camera and layers using just the overview.
   // The paired images isolate the texture change at the zoom threshold.
   await map.evaluate(el=>el.querySelector('#map-detail').style.visibility='hidden');
   await map.screenshot({path:target+'same-old.png'});
   await map.evaluate(el=>el.querySelector('#map-detail').style.visibility='');
   fs.copyFileSync(target+'near-map.png',target+'same-map.png');
  }
  if(name==='ye'){
   await map.evaluate(el=>el.querySelector('.canal-water').style.visibility='hidden');
   await map.screenshot({path:target+'plain-'+suffix+'.png'});
   await map.evaluate(el=>el.querySelector('.canal-water').style.visibility='');
  }
 }
 {
 await save('grand');
 const [cx,cy]=await page.evaluate(()=>cityPoint(setupPreview.map_cities.find(c=>c.id==='cangwu')));
 await page.evaluate(([x,y])=>mapNavigation.focus(x-56,y+9,16),[cx,cy]);
 await save('cangwu');
 if(!baseline){
  const button=page.locator('#map-realm-colour');
  const before=await page.getAttribute('#world-map','viewBox');
  await button.click();
  assert.equal(await button.getAttribute('aria-pressed'),'false');
  assert.equal(await page.locator('#realm-areas .realm-tints').evaluate(g=>getComputedStyle(g).opacity),'0');
  assert.equal(await page.getAttribute('#world-map','viewBox'),before);
  await page.mouse.move(5,5);
  await page.screenshot({path:target+'cangwu-off.png'});
  await page.locator('#world-map').screenshot({path:target+'cangwu-off-map.png'});
  await button.click();
 }
 }
 await page.locator('#full-world').check();
 await page.locator('#begin').click();
 await page.waitForFunction(()=>!!document.querySelector('#end-turn')&&!document.body.classList.contains('busy'));
 await page.waitForTimeout(1950);
 for(let i=0;i<20&&await page.locator('#event-dialog').isVisible();i++)await page.locator('#event-dialog :is([data-event-skip],[data-event-next])').first().click();
 for(const [name,city,x,y,z] of views){
  await page.setViewportSize({width:1800,height:name==='xu'?1250:1140});
  await page.waitForTimeout(400);
  await page.locator('#city-jump').selectOption(city);
  await page.evaluate(([x,y,z])=>{document.activeElement.blur();mapNavigation.focus(x,y,z)},[x,y,z]);
  await save(name);
 }
 if(!baseline){
  const pan=await page.evaluate(()=>{
   const before=JSON.stringify(view.game);
   const tiles=()=>[...document.querySelectorAll('#map-detail image')];
   mapNavigation.focus(936,600,16);
   const a=tiles();
   mapNavigation.focus(937,601,16);
   const same=a.every((node,i)=>node===tiles()[i]);
   mapNavigation.focus(937,601,1);
   return [a.map(el=>el.dataset.tile),same,tiles().length,JSON.stringify(view.game)===before];
  });
  assert.deepEqual(pan.slice(1),[true,0,true]);
  assert.deepEqual(pan[0].sort(),['eqc-2-1','eqc-2-2','eqc-3-1','eqc-3-2']);
  rows.pan=pan;
 }
 assert.deepEqual(errors,[]);
 await page.close();
 return rows;
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const base=target+'baseline.json';
  if(process.argv.includes('--base')){
   fs.writeFileSync(base,JSON.stringify(await capture(browser,true)));
   return;
  }
  const before=process.argv.includes('--reuse')?JSON.parse(fs.readFileSync(base)):await capture(browser,true);
  const after=await capture(browser,false);
  const names=views.map(row=>row[0]);
  names.push('grand','cangwu');
  for(const k of names){
   for(const layer of ['cities','water'])assert.deepEqual(before[k].geometry[layer],after[k].geometry[layer],k+' '+layer);
   assert.equal(before[k].geometry.roads[0],after[k].geometry.roads[0],k+' roads');
   console.log(k,'bridges',before[k].geometry.bridges[0],after[k].geometry.bridges[0]);
   assert.equal(before[k].box,after[k].box);
  }
  fs.writeFileSync(target+'captures.json',JSON.stringify({before,after},null,2)+'\n');
  console.log(names.length,'matched views. Same city targets, water routes and land path counts.');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
