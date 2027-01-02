'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),{execFileSync}=require('node:child_process');
const base='a6a705755190a8f33851c34fe10c88f10703182c';
const dest='docs/verification/faces87/';
const names={
 'historical-lady-he':'何姬','historical-lady-nanyang':'南阳王夫人','historical-lady-mu':'吴皇后',
 'historical-lady-huangfu':'皇甫规夫人','historical-lady-qiu':'仇昭仪','historical-lady-cai':'蔡氏（羊衜妻）',
 'historical-lady-yuan':'袁夫人','san14-candidate-0292':'吴国太','san14-candidate-0636':'张昌蒲','historical-lady-wang':'王经之母'
};
const places='中原 江东 巴蜀 岭南 草原 东北 倭地 海岛 塔里木 粟特 波斯 中亚 犍陀罗 天竺 扶南 骠地'.split(' ');
const kin=places.map((place,i)=>{
 const n=String(2*i+2).padStart(2,'0');
 names['kin-'+n]='女儿 '+n+' · '+place;
 return 'kin-'+n;
});
const officers=Object.keys(names).slice(0,10);
const images=new Map();
for(const key of Object.keys(names)){
 const file='game/assets/'+(key.startsWith('kin-')?'frontier':'officers')+'/'+key+'.webp';
 images.set(key,[execFileSync('git',['show',base+':'+file]),fs.readFileSync(file)]);
}
const img=(key,size,i=1)=>'<img width="'+size+'" height="'+size+'" src="data:image/webp;base64,'+images.get(key)[i].toString('base64')+'">';
(async()=>{
 const b=await chromium.launch({headless:true});
 const p=await b.newPage();
 const render=async(file,width,title,body)=>{
  await p.setViewportSize({width,height:180});
  await p.setContent('<meta charset="utf-8"><style>body{margin:20px;background:#0e2725;font:16px/1.5 system-ui;color:#fbe9be}section{display:grid;gap:16px;justify-content:space-between}h1{font-size:22px;letter-spacing:1px;margin:0 0 18px;padding:0 0 12px;border-bottom:1px solid #aa874b}article{text-align:center}img{display:inline-block;vertical-align:middle}img+img{margin-left:6px}div{margin-top:5px}small{color:#d5b680}</style><h1>'+title+'</h1>'+body);
  await p.evaluate(()=>Promise.all([...document.images].map(img=>img.decode())));
  await p.screenshot({path:dest+file+'.png',fullPage:true});
 };
 for(const [file,group,cols,title] of [['women',officers,2,'史实人物'],['daughters',kin,3,'单地域女儿']]){
  await render(file,40+(160*2+6)*cols+16*(cols-1),title+'　<small>每组左为原图，右为本次版本</small>',
   '<section style="grid-template-columns:repeat('+cols+',auto)">'+group.map(key=>'<article>'+img(key,160,0)+img(key,160)+'<div>'+names[key]+(images.get(key)[0].equals(images.get(key)[1])?'　<small>保留</small>':'')+'</div></article>').join('')+'</section>');
 }
 await render('framing',1184,'成品取景　<small>274 像素与 40 像素</small>',
  '<section style="grid-template-columns:repeat(4,274px)">'+Object.keys(names).filter(k=>!images.get(k)[0].equals(images.get(k)[1])).map(k=>'<article>'+img(k,274)+'<div>'+img(k,40)+'　'+names[k]+'</div></article>').join('')+'</section>');
 await b.close();
})().catch(e=>{console.error(e);process.exitCode=1});
