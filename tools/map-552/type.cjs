'use strict';
// Standalone type proof. External subsets stay in build; the game remains offline.
const {chromium} = require('../browser-tests/node_modules/playwright');
const {execFileSync} = require('node:child_process');
const fs = require('node:fs');
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const path = 'build/m552/';
const samples = ['献帝の即位','赤壁の戦い','内政','出陣','外交','江夏の兵糧を確かめ、次の進軍に備えます。'];
const faces = [
  ['Yuji Syuku',400,'现用字库 · 城名与按钮'],
  ['Yuji Boku',400,'备选 · 章回题字'],
  ['Shippori Mincho',600,'推荐 · 剧本与事件标题'],
  ['Noto Serif JP',500,'推荐 · 说明与长文'],
];
const curl = (...args)=>execFileSync('curl',['-fsSL','--max-time','20',...args]);
fs.mkdirSync(path,{recursive:true});
const css = faces.map(([name,weight],i)=>{
  const file = i ? path+'proof-'+i+'.ttf' : 'game/assets/court-brush-jp.woff2';
  if(!fs.existsSync(file)){
    const sheet = curl('-G','https://fonts.googleapis.com/css2','--data-urlencode',
      'family='+name+':wght@'+weight,'--data-urlencode','text='+samples.join('')).toString();
    const url = sheet.match(/url\((https:\/\/fonts\.gstatic\.com\/[^)]+)\)/)[1];
    fs.writeFileSync(file,curl(url));
  }
  const bytes = fs.readFileSync(file);
  console.log(name,weight,createHash('sha256').update(bytes).digest('hex'));
  return '@font-face{font-family:sample'+i+';font-weight:'+weight+';src:url(data:font/'+(i?'ttf':'woff2')+';base64,'+bytes.toString('base64')+')}';
}).join('');
(async()=>{
  const browser = await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
  try{
    const p = await browser.newPage({viewport:{width:960,height:780},deviceScaleFactor:1.5});
    await p.setContent(`<html lang="zh-CN"><style>${css}
      *{box-sizing:border-box}body{margin:0;background:#0a2421;color:#ffedcb;font-family:sans-serif}
      main{padding:18px 36px;background:linear-gradient(105deg,#112e28,#061d1c)}
      section{padding:21px 0 23px;border-top:1px solid #927549}section:first-child{border:0}
      header{font-size:16px;letter-spacing:.03em;color:#d8b878;margin-bottom:8px}
      header span{float:right;font-size:14px;color:#d3c8ae}
      div{display:flex;align-items:center;gap:26px}
      b{font:inherit;font-size:36px;line-height:1.5;letter-spacing:.06em}
      i{font:inherit;font-size:23px;line-height:1.6;border:1px solid #ba9452;padding:0 16px;background:#081c1b}
      i:first-of-type{margin-left:auto;color:#281b0d;background:#f3d791}
      p{font:inherit;margin:9px 0 0;font-size:18px;color:#eae3cc}
      </style><main>${faces.map(([name,w,role],i)=>`<section>
      <header>${name}　${w}<span>${role}</span></header>
      <article lang="ja" style="font-family:sample${i},serif;font-weight:${w};font-synthesis:none">
      <div><b>${samples[0]}</b><b>${samples[1]}</b>${samples.slice(2,5).map(s=>'<i>'+s+'</i>').join('')}</div>
      <p>${samples[5]}</p></article></section>`).join('')}</main></html>`);
    await p.evaluate(()=>document.fonts.ready);
    const loaded = await p.evaluate(()=>[...document.fonts].map(f=>f.status));
    assert.deepEqual(loaded, Array(4).fill('loaded'));
    await p.locator('main').screenshot({path:path+'type.png'});
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
