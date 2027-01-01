'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs'),{execFileSync}=require('node:child_process');
const {chromium}=require('../browser-tests/node_modules/playwright');
const stage=process.argv[3]||'after',before=stage==='before';
const base='7aad3bdf47935b0fdc322fbe6d82db3b0edaf4d4';
const out='build/kinship74/'+stage;
fs.mkdirSync(out,{recursive:true});
const pid=n=>'san14-candidate-'+String(n).padStart(4,'0');
const colors=async page=>page.evaluate(()=>{
 const read=(panel,selector)=>{
  const root=document.querySelector(panel),el=root.querySelector(selector);
  const cs=getComputedStyle(root);
  const text=el.querySelector('[data-locale-only]:not([hidden])')||el;
  return {ink:getComputedStyle(text).color,bg:cs.backgroundColor,overflow:Math.max(0,root.scrollWidth-root.clientWidth)};
 };
 return {ruler:read('.observer-return','strong'),title:read('#inspector .marriage-advice','summary'),
  ...(document.querySelector('#inspector .marriage-advice').open?{body:read('#inspector .marriage-advice','p')}:{})};
});
// Hide only the glyphs and sample the actual textured background. Exclude
// the one-pixel separator along the upper edge of a proposal paragraph.
async function contrast(page,selector){
 const el=page.locator(selector).first();
 const ink=await el.evaluate(e=>getComputedStyle(e.querySelector('[data-locale-only]:not([hidden])')||e).color);
 await el.scrollIntoViewIfNeeded();
 const clip=await el.boundingBox();
 // The parent paints the surface. Hide the child so shadows, markers,
 // and localised text cannot be counted as part of its background.
 await el.evaluate(e=>e.style.setProperty('visibility','hidden','important'));
 const png=await page.screenshot({clip});
 await el.evaluate(e=>e.style.removeProperty('visibility'));
 const ratio=await page.evaluate(async([data,ink])=>{
  const image=new Image();
  image.src='data:image/png;base64,'+data;
  await image.decode();
  const c=document.createElement('canvas');
  c.width=image.width;c.height=image.height;
  const ctx=c.getContext('2d');
  ctx.drawImage(image,0,0);
  const pixels=ctx.getImageData(2,2,c.width-4,c.height-4).data;
  function luminance(r,g,b){
   const linear=x=>x<=.04045?x/12.92:((x+.055)/1.055)**2.4;
   return .05+.2126*linear(r/255)+.7152*linear(g/255)+.0722*linear(b/255);
  }
  const fg=luminance(...ink.match(/[0-9]+/g).map(Number));
  let min=21;
  for(let i=0;i<pixels.length;i+=4){
   const bg=luminance(pixels[i],pixels[i+1],pixels[i+2]);
   min=Math.min(min,Math.max(fg,bg)/Math.min(fg,bg));
  }
  return +min.toFixed(2);
 },[png.toString('base64'),ink]);
 if(!before)assert(ratio>=4.5,selector+' '+ratio);
 return ratio;
}
async function sample(browser,skin,locale){
 const page=await browser.newPage({viewport:{width:1440,height:900},reducedMotion:'reduce'});
 const errors=[],el=k=>page.locator(k);
 page.on('pageerror',e=>errors.push(e.message));
 page.setDefaultTimeout(10000);
 try{
  if(before)for(const file of ['lineage.js','court.css']){
   const body=execFileSync('git',['show',base+':game/'+file]);
   await page.route('**/'+file+'*',r=>r.fulfill({body,contentType:file.endsWith('js')?'application/javascript':'text/css'}));
  }
  await page.addInitScript(l=>localStorage.setItem('three-kingdoms-language',l),locale);
  await page.goto('http://127.0.0.1:'+process.argv[2]+'/#'+skin);
  await el('#game-loading-start:enabled').click({timeout:60000});
  await el('#scenario').waitFor();
  if(await el('#cancel-setup').isVisible())await el('#cancel-setup').click();
  else await page.keyboard.press('Escape');
  await page.evaluate(async()=>{
   if(!await command('new',{...newCampaignRules(),scenario:'mainland200-01',faction:'observer',seed:74}))throw Error('new');
   setObserverPlaying(false);
   if(!await command('observer_control',{faction:'yuan_shao'}))throw Error('transfer');
   setupPreview=null;if(dialog.open)dialog.close(); selectedCity='wei';
   // Only override the presentation's advice. No names, matches or other edits enter the campaign.
   view.catalog.marriage_advice=Array.from({length:8},(_,i)=>({woman:'甲',man:'乙',city:'wei',
    reason:i%2?'ready':'funds',secondary:false,expected:320,gold:40,grain:800}));
   render();
  });
  await el('#observer-return').waitFor();
  assert.equal(await el('html').getAttribute('data-interface'),skin);
  const rev=await page.evaluate(()=>view.revision);
  const name=skin+'-'+locale;
  const summary=el('#inspector .marriage-advice summary');
  assert.match(await summary.innerText(),locale==='ja'?/縁組の提案/:/婚配提案/);
  await page.evaluate(()=>document.fonts.ready);
  const take=async label=>{
   await el('#inspector').evaluate(e=>e.scrollTop=0);
   await el('#inspector').screenshot({path:out+'/'+name+'-'+label+'.png'});
  };
  const closed=await colors(page);
  await take('closed');
  const ratios=[await contrast(page,'.observer-return strong'),await contrast(page,'#inspector .marriage-advice summary')];
  await summary.click();
  const open=await colors(page);
  await take('open');
  ratios.push(await contrast(page,'#inspector .marriage-advice summary'),await contrast(page,'#inspector .marriage-advice p:first-of-type'));
  await summary.click();
  for(const state of [closed,open])for(const entry of Object.values(state))assert.equal(entry.overflow,0);
  await page.setViewportSize({width:390,height:844});
  const narrow=await colors(page);
  for(const entry of Object.values(narrow))assert.equal(entry.overflow,0);
  await page.setViewportSize({width:1440,height:900});
  await page.evaluate(()=>openCouncilAt('wei','family'));
  await el('#strategy [name="method"]').waitFor();
  const council=await page.evaluate(()=>{
   const box=document.querySelector('#strategy .council-content');
   const copy=document.querySelector('#inspector .marriage-advice').cloneNode(true);
   box.prepend(copy);
   const result=[getComputedStyle(copy).backgroundColor,getComputedStyle(copy.querySelector('summary')).color];
   copy.remove();dialog.close();return result;
  });
  const commandState=await page.evaluate(()=>view.revision);
  assert.equal(rev,commandState);
  await page.evaluate(()=>{
   const v={revision:1,game:{year:204,officers:{},extension:{households:{couples:[
    {parents:[951,162],opening:true,start:2400,secondary:true},{parents:[951,791],opening:true,start:2400}
   ],children:{son:{pair:0,birth:2401},girl:{pair:1,birth:2407}}}}},catalog:{library:[]}};
   for(const id of [951,162,791])v.game.officers[id]={person_id:'san14-candidate-'+String(id+1).padStart(4,'0'),alive:true};
   const people={son:{name:'劉伯佑',portrait:'clerk-01',gender:'male',alive:true},
                 girl:{name:'劉俊嫻',portrait:'clerk-08',gender:'female',alive:true}};
   window.familyReads=0;
   GameLineage.open({view:v,preview:null,dialog,openDialog,current:()=>v,key:v.game.officers[951].person_id,mode:'campaign',
    request:async()=>{window.familyReads++;return {revision:1,people}},restore(){},profile(){},faction:()=>''});
  });
  const card=k=>el('.kin-canvas [data-person-key="'+k+'"]');
  await card('son').waitFor();
  const family=async()=>{
   const coords=[];
   for(const k of [pid(792),pid(163),'girl','son']){
    const {x,width}=await card(k).boundingBox();
    coords.push(Math.round(x+width/2));
   }
   return coords;
  };
  const xs=await family();
  assert.equal(xs[0],xs[2]);assert.equal(xs[1],xs[3]);
  assert.equal(xs[0]<xs[1],!before);
  await page.evaluate(async()=>{await document.fonts.ready;await Promise.all([...document.querySelectorAll('.kin-canvas img')].map(x=>x.decode()));});
  await el('.kin-paper').screenshot({path:out+'/'+name+'-tree.png'});
  await card('girl').click();
  assert((await card('girl').boundingBox()).x<(await card('son').boundingBox()).x);
  await card(pid(952)).click();
  assert.deepEqual(await family(),xs);
  await page.setViewportSize({width:390,height:844});
  await el('[data-kin=home]').click();
  const phone=await family();
  assert.equal(phone[0]<phone[1],!before);
  assert.equal(await page.evaluate(()=>window.familyReads),1);
  assert.equal(await page.evaluate(()=>view.revision),rev);
  if(skin==='oil'&&locale==='zh-Hant'){
   await page.setViewportSize({width:1440,height:900});
   await page.evaluate(()=>dialog.close());
   await el('#observer-return').click();
   await el('#observer-status').waitFor();
   assert.equal(await page.evaluate(()=>view.game.player),'observer');
  }
  assert.deepEqual(errors,[]);
  console.log(JSON.stringify({name,closed,open,narrow,ratios,council,xs,phone,reads:1,returned:skin==='oil'&&locale==='zh-Hant',errors}));
 }catch(err){
  await page.screenshot({path:out+'/error.png'});
  console.error(errors.slice(0,3));throw err;
 }finally{await page.close();}
}
(async()=>{
 const browser=await chromium.launch();
 try{
  for(const skin of ['court','oil'])for(const locale of ['ja','zh-Hant'])await sample(browser,skin,locale);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
