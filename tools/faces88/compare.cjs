'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),{execFileSync}=require('node:child_process');
const base='55379ca696b464e2327e2f8dcb7615ecec892d75';
const dest='docs/verification/faces88/';
const labels=[
 ['san14-candidate-0383','A051 祝融'],['san14-candidate-0825','A080 鮑三娘'],
 ['san14-candidate-0858','A082 羊徽瑜'],['historical-lady-mu','A019 吳皇后'],
 ['historical-lady-teng','A024 滕皇后'],['historical-lady-zhu','A032 朱皇后'],
 ['historical-lady-yan','A030 鍾琰'],['historical-lady-zhang','A031 張皇后'],
 ['historical-lady-xu','A028 徐夫人'],['historical-lady-qinghe','A021 清河公主'],
 ['historical-lady-xie','A027 謝夫人'],['historical-lady-quan','A022 全皇后'],
 ['historical-lady-nanyang','A020 南陽王夫人'],['world-okjeo-chief','沃沮國主'],
 ['world-matsura-chief','末盧國主']
];
const pictures=labels.map(([key,name])=>{
 const file='game/assets/'+(key.startsWith('world-')?'court/rulers':'officers')+'/'+key+'.webp';
 const pair=[execFileSync('git',['show',base+':'+file]),fs.readFileSync(file)];
 return {name,img:(side,i=1)=>'<img width="'+side+'" height="'+side+'" src="data:image/webp;base64,'+pair[i].toString('base64')+'">'};
});
(async()=>{
 const b=await chromium.launch();
 try{
  const p=await b.newPage();
  for(const [id,size,cols,subtitle] of [['compare',162,3,'每組左為原圖，右為新版'],['framing',274,3,'新版完整取景與 40 像素縮圖']]){
   const table=pictures.map(({name,img})=>'<article>'+(id==='compare'?img(size,0):'')+img(size)+'<div>'+(id==='framing'?img(40)+'　':'')+name+'</div></article>').join('');
   const width=48+cols*(id==='compare'?2*size+5:size)+(cols-1)*22;
   await p.setViewportSize({width,height:240});
   await p.setContent('<meta charset="utf-8"><style>body{margin:24px;background:#0b2623;font:16px/1.6 system-ui;color:#faebc6}section{display:grid;grid-template-columns:repeat(3,1fr);gap:16px 22px}h1{font-size:23px;margin:0 0 18px;padding:0 0 12px;border-bottom:1px solid #aa874b}article{text-align:center}img{display:inline-block;vertical-align:middle}img+img{margin-left:5px}div{margin-top:6px}small{color:#d5b680;font-weight:400;font-size:16px}</style><h1>三國志　人物畫像　<small>'+subtitle+'</small></h1><section>'+table+'</section>');
   await p.evaluate(()=>Promise.all([...document.images].map(img=>img.decode())));
   await p.screenshot({path:dest+id+'.png',fullPage:true});
  }
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
