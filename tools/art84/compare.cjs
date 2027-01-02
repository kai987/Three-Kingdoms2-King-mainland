// Make a review sheet from the shipped bytes. No changes to the game UI.
'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright'),fs=require('node:fs');
require('../../game/lineage-data.js');
const dir='docs/verification/art84/';
const names=['qiu','liu','cai','yuan','zhou','donggui'];
const art=key=>fs.readFileSync('game/assets/officers/historical-lady-'+key+'.webp').toString('base64');
(async()=>{
 const b=await chromium.launch({channel:'chromium'});
 try{
  const page=await b.newPage({viewport:{width:990,height:780}});
  await page.setContent(`<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><style>
    body{background:#081e1b;margin:0;padding:24px;display:grid;grid-template-columns:repeat(3,1fr);gap:20px}
    figure{margin:0;color:#f8e7c2;text-align:center;font:24px/1.8 'Songti TC','Songti SC',serif;letter-spacing:2px}
    figure img{display:block;width:100%;outline:1px solid #c49a54}
   </style>`+names.map(k=>{
    const [,name]=GameLineageData.people.find(([id])=>id==='historical-lady-'+k);
    return '<figure><img src="data:image/webp;base64,'+art(k)+'"><figcaption>'+name+'</figcaption></figure>';
   }).join(''));
  await page.evaluate(()=>document.fonts.ready);
  await page.screenshot({path:dir+'comparison.png',fullPage:true});
  for(const engine of ['chromium','webkit']){
   await page.setContent('<!doctype html><style>body{margin:0}section{display:grid;grid-template-columns:repeat(3,auto);width:max-content;align-items:center;background:#eed9aa;gap:8px;padding:10px}</style><section>'+
    names.map(k=>'<img src="data:image/png;base64,'+fs.readFileSync(dir+engine+'-'+k+'.png').toString('base64')+'">').join('')+'</section>');
   await page.locator('section').screenshot({path:dir+engine+'-cards.png'});
  }
 }finally{await b.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
