'use strict';
const fs=require('node:fs'),path=require('node:path');
const out=process.argv[2]||'build/council-25';
const gallery=path.join(out,'gallery');
fs.mkdirSync(gallery,{recursive:true});
const options=[
 ['1440-zh-Hant-full-oil','桌面 · 歷史油畫'],
 ['390-zh-Hant-full-oil','手機 · 歷史油畫'],
 ['320-ja-full-oil','手機 · 日本語'],
 ['1024-zh-Hant-stable-court','青金宮廷 · 穩定規則']
];
const scenes={front:'軍議',rules:'戰役規則',setup:'選擇劇本',map:'戰略地圖',works:'城政工程',food:'糧肉魚',grain:'調糧比價',confirm:'確認運單',custom:'自訂規則'};
const frames=options.map(([name])=>{
 if(!JSON.parse(fs.readFileSync(path.join(out,name+'.json'))).pass)throw Error(name);
 const available={};
 for(const [key,label] of Object.entries(scenes)){
  const file=name+'-'+key+'.jpg';
  const src=path.join(out,file);
  if(!fs.existsSync(src))continue;
  fs.copyFileSync(src,path.join(gallery,file));
  available[key]=[label,file];
 }
 return available;
});
fs.copyFileSync('docs/verification/council-25/before.jpg',path.join(gallery,'before.jpg'));
frames[0].before=['改版前軍議','before.jpg'];
fs.writeFileSync(path.join(gallery,'index.html'),`<!doctype html>
<html lang="zh-Hant"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>三國 · 軍議與新局預覽</title>
<style>
*{box-sizing:border-box}body{margin:auto;padding:16px 4vw 32px;max-width:1660px;background:#191512;color:#fbe7bf;font:16px/1.55 "Songti TC","Noto Serif TC",serif}
header,nav,.tools{display:flex;gap:10px;align-items:center;flex-wrap:wrap}header{justify-content:space-between}
h1{font-size:clamp(22px,2vw,32px);font-weight:600;letter-spacing:.08em;margin:0}nav{margin:14px 0;gap:4px;border-block:1px solid #806540;padding-block:6px}
a,button,select{font:inherit;color:inherit;background:none;border:0;text-decoration:none;cursor:pointer;padding:7px 14px}
select,header a{border:1px solid #856743}header a{color:#ffdda5}button[aria-pressed=true]{background:#8a3e25;color:#fff0cc}button:hover,header a:hover{background:#63311e}
small{display:block;text-align:center;color:#d8bf95;margin-top:10px}#view{padding:0;display:block}
img{display:block;margin:auto;width:auto;max-width:100%;max-height:calc(100dvh - 195px);outline:1px solid #70563c}
@media(max-width:700px){body{padding:12px}button,select,header a{padding:7px 9px;font-size:15px}nav{margin:10px 0}img{max-height:none}}
</style>
<header><h1>三國 · 軍議與新局</h1><div class="tools"><select aria-label="檢視尺寸">${options.map(([,label],i)=>'<option value="'+i+'">'+label+'</option>').join('')}</select><a href="http://127.0.0.1:18825/#oil">本機試玩 ↗</a></div></header>
<nav aria-label="實機畫面"></nav>
<a id="view" target="_blank" rel="noopener"><img alt=""></a>
<small>234 年 2 月　蜀漢 · 成都　　點開畫面檢視原尺寸</small>
<script>
const frames=${JSON.stringify(frames)},select=document.querySelector('select'),nav=document.querySelector('nav');
const zoom=document.querySelector('#view'),pic=zoom.querySelector('img');
let current=innerWidth<700?1:0,key='front';
function show(k){
 const available=frames[current];key=available[k]?k:'front';
 const [label,file]=available[key];pic.alt=label;pic.src=file;zoom.href=file;
 for(const b of nav.children)b.setAttribute('aria-pressed',String(b.value===key));
}
function init(){
 select.value=current;nav.replaceChildren();
 for(const [id,[label]] of Object.entries(frames[current])){
  const b=document.createElement('button');b.textContent=label;b.value=id;b.onclick=()=>show(id);nav.append(b);
 }
 show(key);
}
select.onchange=()=>{current=Number(select.value);init()};init();
</script></html>`);
