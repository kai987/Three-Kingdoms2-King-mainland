'use strict';
const {run,assert,fs,begin,frame}=require('../../docs/verification/map-400/browser.cjs');
const url='http://127.0.0.1:'+(process.env.PORT||8976)+'/Three-Kingdoms2-King-mainland/';
const selector=id=>'[data-chapter="mainland'+id+'"]';
const settled=(page,id)=>page.waitForFunction(id=>setupPreview?.id==='mainland'+id&&
 !document.querySelector('#chapter-loading')&&!document.querySelector('#stage').inert&&
 !document.querySelector('[data-loading],#stage[aria-busy],#inspector [inert]'),id);
run(async browser=>{
 const rows=[];
 for(const small of [false,true]){
  const locale=small?'ja':'zh-Hant',errors=[];
  const page=await browser.newPage({viewport:small?{width:844,height:390}:{width:1440,height:930},
   reducedMotion:small?'reduce':'no-preference'});
  page.setDefaultTimeout(90000);
  page.on('pageerror',error=>errors.push(error.message));
  await page.addInitScript(locale=>localStorage.setItem('three-kingdoms-language',locale),locale);
  await page.goto(url+'?full=1#red-fleet');
  await page.locator('#game-loading-start').click({timeout:300000});
  await page.waitForSelector('#scenario',{state:'attached'});
  await page.evaluate(frame);
  const loading=await page.evaluate(button=>{
   const render=renderMap,raf=requestAnimationFrame;
   window.draws=0;
   renderMap=(...args)=>{draws++;return render(...args)};
   window.requestAnimationFrame=cb=>{window.resumeChapter=cb;return 0};
   document.querySelector(button).click();
   window.requestAnimationFrame=raf;
   const hint=document.querySelector('#chapter-loading');
   return [hint.textContent,hint.role,getComputedStyle(hint,'::before').animationName,
    document.querySelector('#stage').inert,document.querySelector('#begin').closest('[inert]')!==null];
  },selector('190-01'));
  console.log(locale,loading);
  assert.match(loading[0],small?/シナリオ.*190/:/載入劇本中.*190/);
  assert.deepEqual(loading.slice(1),['status',small?'none':'chapter-wind',true,true]);
  await page.screenshot({path:'build/m516/'+locale+'.png'});
  await page.evaluate(()=>window.resumeChapter());
  await settled(page,'190-01');
  const multi=async ids=>{
   await page.evaluate(buttons=>{
    draws=0;
    for(const button of buttons)document.querySelector(button).click();
   },ids.map(selector));
   await page.evaluate(frame);
  };
  await multi(['208-10','235-01','190-01']);
  await settled(page,'190-01');
  const cancelled=await page.evaluate(()=>draws);
  assert.equal(cancelled,0);
  await multi(['208-10','235-01']);
  await settled(page,'235-01');
  const rapid=await page.evaluate(()=>draws);
  assert.equal(rapid,1);
  assert.equal(await page.locator('#scenario').inputValue(),'mainland235-01');
  await page.evaluate(()=>{
   const render=renderMap;
   renderMap=()=>{renderMap=render;throw Error('deliberate failed preview')};
  });
  await multi(['190-01']);
  await settled(page,'235-01');
  assert.equal(await page.locator('#scenario').inputValue(),'mainland235-01');
  await page.locator('#scenario').selectOption('mainland208-10');
  await settled(page,'208-10');
  if(!small)await begin(page);
  else{
   await page.evaluate(button=>{document.querySelector(button).click();document.querySelector('#court-back').click()},selector('190-01'));
   await page.evaluate(frame);
   await page.locator('#game-loading-start').waitFor({state:'visible'});
   assert.equal(await page.locator('#chapter-loading,[data-loading]').count(),0);
  }
  assert.deepEqual(errors,[]);
  rows.push({locale,loading,cancelled,rapid,rollback:true,begin:!small,back:small,errors});
  await page.close();
 }
 fs.writeFileSync('docs/verification/map-516/interaction.json',JSON.stringify(rows,null,1)+'\n');
});
