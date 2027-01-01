const pw=require('../browser-tests/node_modules/playwright'),fs=require('node:fs'),assert=require('node:assert/strict');
const engine=process.argv[2]||'chromium',stem='build/kin83/ui-'+engine;
(async()=>{
 const b=await pw[engine].launch(engine==='chromium'?{channel:engine}:{}),errors=[],requests=new Set();
 const metrics={version:b.version(),errors};
 try{
 const p=await b.newPage({viewport:{width:1600,height:944}});
 p.on('pageerror',e=>{console.error(e);errors.push(e.message.slice(0,180))});
 p.on('request',r=>{if(r.url().includes('/assets/map-'))requests.add(r.url().split('/assets/')[1].split('?')[0])});
 p.on('console',e=>{if(e.type()==='error')console.log('error',e.text().slice(0,220))});
 p.setDefaultTimeout(120000);
 await p.goto('http://127.0.0.1:19192/new/');
 await p.locator('#game-loading-start:enabled').click();
 await p.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy&&setupPreview);
 console.log(await p.evaluate(()=>[setupPreview?.full_world,setupPreview?.id,document.querySelector('#map-projection')?.hidden]));
 metrics.arrow=await p.locator('#court-choose').evaluate(b=>{
  const middle=n=>{const r=n.getBoundingClientRect();return r.y+r.height/2;};
  return Math.abs(middle(b.querySelector('span'))-middle(b.querySelector('svg')));
 });
 console.log('arrow',metrics.arrow);
 await p.locator('#court-choose').screenshot({path:stem+'-arrow.png'});
 await p.locator('#map-projection').click();
 await p.waitForSelector('#world-map[data-gis][data-projection=laea] image[data-projected=ready]',{state:'attached'});
 await p.waitForTimeout(750);
 metrics.lambert=await p.evaluate(()=>{
  const svg=document.querySelector('#world-map'),reg=GameMapRegistration,extent=GameMapExtent;
  const sites=Object.entries(GameGISData.dates[reg.epoch].sites);
  const error=sites.map(([id,[xy]])=>{const [x,y]=extent.fromBase(reg.position({id}));return Math.hypot(x-xy[0],y-xy[1]);});
  return {seats:sites.length,maxError:Math.max(...error),roads:svg.querySelectorAll('use.road-line[href="#gis-roads"]').length,
   ports:svg.querySelectorAll('[data-landing]').length,projection:reg.gis.lambert,box:svg.getAttribute('viewBox'),
   stroke:getComputedStyle(svg.querySelector('use.road-line')).strokeWidth,ink:getComputedStyle(svg).getPropertyValue('--road-ink')};
 });
 console.log(metrics.lambert);
 metrics.raster=await p.evaluate(async()=>{
  async function pixels(url){
   const image=new Image();image.src=url;await image.decode();
   const canvas=document.createElement('canvas');
   canvas.width=image.width;canvas.height=image.height;
   const ctx=canvas.getContext('2d');ctx.drawImage(image,0,0);
   const bytes=ctx.getImageData(0,0,canvas.width,canvas.height).data;
   return (x,y,c)=>bytes[(y*canvas.width+x)*4+c];
  }
  const src=await pixels(GameMapLandscape.surveySource(setupPreview.month,1));
  const dest=await pixels(document.querySelector('#world-map > image[data-projected]').getAttribute('href'));
  let max=0,count=0;
  for(let y=0;y<1024;y+=80)for(let x=0;x<1352;x+=80){
   const [u,v]=GameMapExtent.fromBase([x+.5,y+.5]).map(n=>n-.5);
   const a=Math.floor(u),b=Math.floor(v),i=u-a,j=v-b;
   for(let c=0;c<3;c++){
    const expected=(src(a,b,c)*(1-i)+src(a+1,b,c)*i)*(1-j)+(src(a,b+1,c)*(1-i)+src(a+1,b+1,c)*i)*j;
    max=Math.max(max,Math.abs(dest(x,y,c)-expected));
   }
   count++;
  }
  return {max,count};
 });
 console.log('raster',metrics.raster);
 assert(metrics.raster.max<2);
 await p.locator('.map-viewport').screenshot({path:stem+'-map.png'});
 await p.evaluate(()=>mapNavigation.focus(700,385,12));
 await p.waitForFunction(()=>document.querySelector('#map-detail image[data-ready]')&&!document.querySelector('#map-detail image:not([data-ready])'));
 await p.locator('.map-viewport').screenshot({path:stem+'-detail.png'});
 metrics.tiles=await p.locator('#map-detail image[data-ready]').count();
 await p.locator('#map-projection').click();
 await p.waitForSelector('#world-map[data-gis][data-projection=eqc]');
 await p.locator('#map-history').click();
 metrics.history=await p.locator('#history-svg > image').getAttribute('href');
 metrics.history=metrics.history.split('/assets/').at(-1);
 assert.match(metrics.history,/map-426\/atlas2\/winter\/world.webp/);
 await p.locator('#history-projection').click();
 await p.waitForSelector('#history-svg[data-projection=laea]',{timeout:24000});
 await p.locator('#history-close').click();
 await p.locator('#scenario').selectOption('mainland227-02');
 await p.waitForFunction(()=>setupPreview?.id==='mainland227-02'&&!document.querySelector('#chapter-loading'));
 metrics.flags=await p.evaluate(()=>['liaodong','fanyang'].map(id=>document.querySelector('.city-hit[data-city='+id+'] .map-fort')?.getAttribute('color')));
 assert.deepEqual(metrics.flags,['#190005','#2467ac']);
 await p.evaluate(()=>GameLineage.open({view,preview:setupPreview,key:'san14-candidate-0501',dialog,openDialog,current:()=>view,faction,mode:'history',profile:()=>{}}));
 const plate=p.locator('[data-kin-mother="historical-lady-qiu"] .kin-monogram');
 await plate.waitFor();
 metrics.mother=await plate.evaluate(n=>[n.textContent,getComputedStyle(n).backgroundColor,n.getBoundingClientRect().height]);
 await plate.locator('..').screenshot({path:stem+'-mother.png'});
 console.log(metrics.mother);
 assert.deepEqual(metrics.mother.slice(0,2),['仇','rgb(231, 209, 165)']);
 metrics.plates=await p.evaluate(()=>{
  const root=document.createElement('div');
  document.body.appendChild(root);
  const entries=GameLineageData.people.filter(([key])=>GamePortraits.monogram(key));
  const result=entries.map(([key,name])=>{
   root.innerHTML=GamePortraits.html(key,name,{size:'detail'});
   const badge=root.querySelector('.portrait-monogram');
   return [key,badge.textContent,getComputedStyle(badge).backgroundColor,root.querySelectorAll('img').length];
  });
  root.remove();return result;
 });
 assert.deepEqual(metrics.plates.map(r=>r[1]).sort(),[...'蔡仇董劉周袁'].sort());
 assert(metrics.plates.every(r=>r[2]==='rgb(231, 209, 165)'&&r[3]===0));
 assert(metrics.arrow<=1&&metrics.lambert.maxError<.003&&metrics.lambert.ports>0&&metrics.lambert.roads===1);
 assert(![...requests].some(k=>k.includes('map-detail/laea-')||k.includes('map-wide.webp')));
 assert.deepEqual(errors,[]);
 }finally{metrics.requests=[...requests];fs.writeFileSync(stem+'.json',JSON.stringify(metrics));await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
