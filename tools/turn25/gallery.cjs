// Show the actual in-game mirror flags on the same characters before and after re-painting.
'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const {execFileSync}=require('node:child_process');
const fs=require('node:fs'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const base='b2a0c4828bb0042c55efaabee8c182c87ff9d119';
const dir='docs/verification/turn25/';
const before=require('../../docs/verification/turn25/before.json');
const after=require('../../docs/verification/turn25/after.json');
const examples=require('../../docs/verification/frontier-clerks/examples.json');
const styles=`
*{box-sizing:border-box} body{margin:0;color:#ffefd3;background:#0d2627;font-family:"PingFang SC",sans-serif}
main{padding:20px 24px;width:1198px}
header,footer{display:flex;justify-content:space-between;align-items:baseline}
header{padding-bottom:13px;border-bottom:1px solid #947a4c}
header strong{font:600 27px "Songti SC",serif;letter-spacing:2px}
header span,footer{font-size:17px;color:#c4d4ce}
section{display:grid;grid-template-columns:repeat(5,222px);gap:10px}
figure{margin:0}img{display:block;width:222px;outline:1px solid #dab874;outline-offset:-1px}
figcaption{text-align:center;padding-top:6px;font-size:17px;color:#e9dcba}
h2{font:500 19px "PingFang SC",sans-serif;margin:16px 0 7px;color:#f4d493}
footer{border-top:1px solid #947a4c;padding-top:13px;margin-top:14px}
`;
const at=(a,low,high)=>(a<0?low:high)+Math.abs(a).toFixed(1)+'°';
function draw(file,old){
 const [,x,y,h,,flip]=(old?before:after)[file];
 const bytes=old?execFileSync('git',['show',base+':'+file]):fs.readFileSync(file);
 assert.equal(crypto.createHash('sha256').update(bytes).digest('hex'),h);
 return `<figure><img style="transform:scaleX(${flip?-1:1})" src="data:image/webp;base64,${bytes.toString('base64')}"><figcaption>${at(x,'左','右')}　${at(y,'俯','仰')}</figcaption></figure>`;
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const page=await browser.newPage({viewport:{width:1198,height:860}});
  async function gallery(name,title,sections){
   await page.setContent(`<!doctype html><meta charset="utf-8"><style>${styles}</style><main>
   <header><strong>${title}</strong><span>左右 ≤ 25°　·　上仰 ≤ 16°　·　下俯 &lt; 10°</span></header>
   ${sections.map(([sub,files,old])=>'<h2>'+sub+'</h2><section>'+files.map(f=>draw(f,old)).join('')+'</section>').join('')}
   <footer><span>以游戏画面方向为准，角度按面部标记估算，图下注记取一位小数。</span><span>按未取整值验收</span></footer></main>`);
   await page.evaluate(()=>Promise.all([...document.images].map(i=>i.decode())));
   await page.locator('main').screenshot({path:dir+name+'.jpg',type:'jpeg',quality:95});
  }
  for(const [name,rows] of Object.entries(examples)){
   const files=rows.map(r=>Object.keys(before).find(f=>f.endsWith('/'+r.key+'.webp')&&['local','officer'].includes(before[f][0])));
   await gallery('angles-'+name,name==='clerks'?'域外文吏 · 原样本复测':'常服武将 · 原样本复测',
      [['原图　按原先 15°、20°、25°、30°、35° 分列',files,true],['现用图　同位置为同一人物，原来合格的保留',files,false]]);
  }
  const sample=['/rulers/san14-candidate-0526.webp','/rulers/san14-candidate-0945.webp','/imperial/san14-candidate-0521.webp',
    '/frontier/kin-103.webp','/frontier/local-yanqi-1.webp'].map(s=>Object.keys(before).find(k=>k.endsWith(s)));
  await gallery('pitch','俯仰校订 · 同一人物对照',[['原图　曹丕、刘禅、曹操帝服、子女专用、域外文吏',sample,true],['现用图',sample,false]]);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
