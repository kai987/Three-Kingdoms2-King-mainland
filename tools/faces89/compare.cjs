'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),{execFileSync}=require('node:child_process');
const base='8c0369e0399f1622c78cbf726448a8ed593a1a6f';
const dest='docs/verification/faces89/';
require('../../game/officer-paintings.js');
const labels=[
 ['san14-candidate-0858','A082 羊徽瑜'],['san14-candidate-0383','A051 祝融'],
 ['historical-lady-zhu','A032 朱皇后'],['historical-lady-yan','A030 鍾琰'],
 ['historical-lady-mu','A019 吳皇后'],['historical-lady-qinghe','A021 清河公主'],
 ['historical-lady-teng','A024 滕皇后'],['historical-lady-xu','A028 徐夫人'],
 ['historical-lady-quan','A022 全皇后'],['san14-candidate-0322','A050 崔氏'],
 ['san14-candidate-0516','曹植'],['san14-candidate-0962','劉曄'],
 ['san14-candidate-0595','張允'],['san14-candidate-0884','雷緒'],
 ['san14-candidate-0798','武安國'],['san14-candidate-0361','朱異'],
 ['historical-expansion-0024','虞昺'],['san14-candidate-0649','趙統'],
 ['san14-candidate-0980','呂虔'],['san14-candidate-0617','張紘'],
 ['kin-13','子女 13'],['kin-15','子女 15']
];
const pictures=labels.map(([key,name])=>{
 const file='game/assets/'+(key.startsWith('kin-')?'frontier/bust':'officers')+'/'+key+'.webp';
 const flip=PortraitFraming[key]?.[3]?' style="transform:scaleX(-1)"':'';
 const pair=[execFileSync('git',['show',base+':'+file]),fs.readFileSync(file)];
 return {name,img:(side,i=1)=>'<img'+flip+' width="'+side+'" height="'+side+'" src="data:image/webp;base64,'+pair[i].toString('base64')+'">'};
});
(async()=>{
 const b=await chromium.launch();
 try{
  const p=await b.newPage();
  for(const [id,size,cols,subtitle] of [['compare',162,4,'每組左為原圖，右為新版'],['framing',274,4,'新版完整取景與 40 像素縮圖']]){
   const table=pictures.map(({name,img})=>'<article>'+(id==='compare'?img(size,0):'')+img(size)+'<div>'+(id==='framing'?img(40)+'　':'')+name+'</div></article>').join('');
   const width=48+cols*(id==='compare'?2*size+5:size)+(cols-1)*22;
   await p.setViewportSize({width,height:240});
   await p.setContent('<meta charset="utf-8"><style>body{margin:24px;background:#0b2623;font:16px/1.6 system-ui;color:#faebc6}section{display:grid;grid-template-columns:repeat('+cols+',1fr);gap:16px 22px}h1{font-size:23px;margin:0 0 18px;padding:0 0 12px;border-bottom:1px solid #aa874b}article{text-align:center}img{display:inline-block;vertical-align:middle}img+img{margin-left:5px}div{margin-top:6px}small{color:#d5b680;font-weight:400;font-size:16px}</style><h1>三國志　人物畫像　<small>'+subtitle+'</small></h1><section>'+table+'</section>');
   await p.evaluate(()=>Promise.all([...document.images].map(img=>img.decode())));
   await p.screenshot({path:dest+id+'.png',fullPage:true});
  }
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
