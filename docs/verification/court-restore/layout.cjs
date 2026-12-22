const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
(async()=>{
 const b=await chromium.launch({channel:'chromium'});
 try{
 const p=await b.newPage({viewport:{width:1672,height:941},reducedMotion:'reduce'});
 p.on('pageerror',e=>{console.log('error',e.message);process.exitCode=1});
 await p.addInitScript(()=>localStorage.setItem("three-kingdoms-language","zh-Hant"));
 await p.goto('http://127.0.0.1:8947/Three-Kingdoms2-King-mainland/#red-fleet');
 await p.locator('#game-loading-start').click({timeout:100000});
 for(const lang of ['zh-Hant','ja']){
 await p.evaluate(l=>GameI18n.setLocale(l),lang);
 for(const [width,height] of [[1672,941],[1920,1080],[1500,820],[1440,900],[1350,801],[1280,720],[1024,768],[390,844],[375,667]]){
  await p.setViewportSize({width,height});await p.waitForTimeout(120);await p.evaluate(()=>document.fonts.ready);
  const rows=await p.evaluate(()=>{
   const failed=[];
   for(const n of document.querySelectorAll('.court-chapter,#begin,#begin-observation,#court-back,.setup-fields,.setup-menu>.actions,#court-era>span,#court-era,.setup-menu>.court-scroll')){
    if(n.scrollWidth-n.clientWidth>2||n.scrollHeight-n.clientHeight>2)failed.push([n.id||n.className,n.innerText.slice(0,20),n.scrollWidth-n.clientWidth,n.scrollHeight-n.clientHeight].join('|'));
   }
   return [document.documentElement.scrollWidth-innerWidth,failed.length,failed.slice(0,4)];
  });
  console.log(lang,width,JSON.stringify(rows));if(rows[0]>1||rows[1])process.exitCode=1;
 }
 }
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
