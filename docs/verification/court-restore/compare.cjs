const fs=require('node:fs'),path=require('node:path');
const {pathToFileURL}=require('node:url');
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const root='build/restore37',gallery=root+'/review',ref=process.argv[2]||'build/ui44/delivery';
const names=['主選單','劇本選擇','戰役城池'],files=['top','choice','battle'];
const region={logo:[0,55,47,498,163],start:[0,78,303,402,73],campaign:[1,1279,849,339,70]};
fs.mkdirSync(gallery,{recursive:true});
const index=gallery+'/index.html';
let html=`<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>三國志 Ⅱ · UI 3.7 實機對照</title>
<style>
body{margin:0 auto;padding:2vw;background:#041713;color:#f4e7c3;font:17px/1.6 "Songti TC",serif;max-width:3400px}nav{display:flex;justify-content:space-between;gap:14px;align-items:center;border-bottom:1px solid #987743;flex-wrap:wrap}h1{font-size:clamp(22px,2vw,32px);margin:.25em 0}h2,a{color:#e3bf7b}h2{font-size:21px;margin:1.1em 0 .12em}button{background:#132e28;color:#edce8c;border:1px solid #a68149;padding:.5em 1em;font:inherit;cursor:pointer}button[aria-pressed=true]{color:#152220;background:#e3bf7b}section{display:grid;grid-template-columns:1fr 1fr;gap:1.25vw}figure{margin:0}img{width:100%;outline:1px solid #ad8a51;display:block}figcaption{margin:.3em 0;color:#e4d5af}p{font-size:15px;color:#ccc3aa}body:not(.old) .base,body.old .ref{display:none}@media(max-width:850px){section{grid-template-columns:1fr}}@media print{section{break-after:page}}
</style><nav><h1>三國志 Ⅱ　實機對照</h1><div><button aria-pressed="true">設計稿</button> <button aria-pressed="false">修改前</button></div></nav>
<p>可切換對照版本。點擊圖片查看 1672 × 941 原圖。實機沿用赤壁劇本的城池、兵力、地圖及可用指令。</p>`;
files.forEach((name,i)=>{
 html+='<h2>0'+(i+1)+'　'+names[i]+'</h2><section>';
 for(const [group,label] of [['ref','UI 3.7 分層稿'],['base','修改前'],['candidate','修改後 · 實機']]){
  const file=group+'-'+name+'.png';
  fs.copyFileSync(group==='ref'?ref+'/畫面/00'+(i+1)+'.png':root+'/'+group+'/'+name+'.png',gallery+'/'+file);
  html+='<figure class="'+group+'"><figcaption>'+label+'</figcaption><a href="'+file+'"><img alt="'+names[i]+label+'" src="'+file+'"></a></figure>';
 }
 html+='</section>';
});
html+='<script>const buttons=document.querySelectorAll("button");buttons.forEach((b,i)=>b.onclick=()=>{document.body.classList.toggle("old",!!i);buttons.forEach(a=>a.setAttribute("aria-pressed",String(a===b)))})</script></html>';
fs.writeFileSync(index,html);
(async()=>{
 const b=await chromium.launch({channel:'chromium',args:['--allow-file-access-from-files']});
 try{
  const p=await b.newPage();
  await p.goto(pathToFileURL(path.resolve(index)).href);
  const result=await p.evaluate(regions=>{
   if(document.images.length!==9||[...document.images].some(img=>img.naturalWidth!==1672||img.naturalHeight!==941))throw Error('Incomplete images');
   const ctx=document.createElement('canvas').getContext('2d',{willReadFrequently:true}),out={};
   for(const [key,[i,x,y,w,h]] of Object.entries(regions)){
    ctx.canvas.width=w;ctx.canvas.height=h;
    const [ref,...runs]=[...document.querySelectorAll('section')[i].querySelectorAll('img')].map(img=>{
     ctx.drawImage(img,-x,-y);return ctx.getImageData(0,0,w,h).data;
    });
    out[key]=runs.map(pixels=>{
     let total=0;
     for(let j=0;j<pixels.length;j++)if(j%4!==3)total+=Math.abs(pixels[j]-ref[j]);
     return +(total/(3*w*h)).toFixed(3);
    });
   }
   return out;
  },region);
  await p.locator('button').last().click();
  if(await p.locator('figure:visible').count()!==6)throw Error('Comparison switch');
  console.log(result);
  fs.writeFileSync(root+'/difference.json',JSON.stringify(result,null,2)+'\n');
  if(Object.values(result).some(([before,after])=>after>=before))throw Error('Design difference did not decrease');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
