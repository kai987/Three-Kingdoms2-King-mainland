// Display the original, unmodified files side by side in Chromium for visual inspection.
const fs=require('node:fs'),path=require('node:path'),{pathToFileURL}=require('node:url');
const {chromium}=require('../browser-tests/node_modules/playwright');
const dir='build/m521/',data=fs.readFileSync('docs/verification/map-521/index.jsonl','utf8').trim().split('\n').map(JSON.parse);
const file=(r,v)=>pathToFileURL(path.resolve((v===520?'game':'build/m'+(v+1)+'/old/game')+r.path)).href;
(async()=>{
 const browser=await chromium.launch();
 const page=await browser.newPage({viewport:{width:1500,height:1000}});
 const html=path.resolve(dir+'sheet.html');
 fs.writeFileSync(html,'<!doctype html><meta charset="utf-8">');
 await page.goto(pathToFileURL(html).href);
 async function group(k,rows,size,cols,per,versions){
  for(let start=0;start<rows.length;start+=per){
   const subset=rows.slice(start,start+per);
   const cards=subset.map(r=>{
    const vs=versions(r);
    const pics=vs.map(item=>{const rec=typeof item==='number'?r:item, v=typeof item==='number'?item:520;return '<img style="transform:scaleX('+(rec.flips[v-516]?-1:1)+')" src="'+file(rec,v)+'">'}).join('');
    return '<article><section>'+pics+'</section>'+r.n+' '+r.name+(r.inspect?' *':'')+'</article>';
   }).join('');
   const code='<style>body{margin:0;background:#101719;color:white;font:13px/18px sans-serif}main{display:grid;grid-template-columns:repeat('+cols+',max-content);gap:4px 8px;width:max-content}article{background:#273435;text-align:center}section{display:flex;justify-content:center}img{width:'+size+'px;height:'+size+'px}</style><main>'+cards+'</main>';
   await page.evaluate(x=>document.body.innerHTML=x,code);
   await page.evaluate(()=>Promise.all([...document.images].map(i=>i.decode())));
   const name=k+start/per;
   await page.locator('main').screenshot({path:dir+name+'.jpg',quality:93});
   console.log(name,subset.length);
  }
 }
 try{
 if(process.argv[2]==='pairs'){
 const pairs=JSON.parse(fs.readFileSync('docs/verification/map-521/scores.json'))['520'].pairs;
 await group('match',pairs.map(([i,j])=>({...data[i],name:' · '+j,inspect:false,partner:data[j]})),91,7,56,r=>[520,r.partner]);
 return;
 }
 if(process.argv[2]){await group('detail',process.argv.slice(2).map(i=>data[i]),178,3,18,r=>[...new Set([516,...r.stages.slice(0,-1),520])].slice(-3));return}
 await group('w',data.filter(r=>r.women),134,5,30,r=>[519,520]);
 await group('new',data.filter(r=>!r.women&&r.stages.includes(520)),89,8,80,r=>[519,520]);
 await group('past',data.filter(r=>r.stages.some(v=>v<520)),71,10,110,r=>[516,520]);
 await group('same',data.filter(r=>!r.stages.length),75,17,170,r=>[520]);
 await group('soft',data.filter(r=>r.inspect),149,9,63,r=>[520]);
 await group('mid',data.filter(r=>r.stages.length>1),55,6,66,r=>[516,...r.stages]);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
