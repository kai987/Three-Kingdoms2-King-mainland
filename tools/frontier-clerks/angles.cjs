// Document the actual game-facing direction, including each officer's display transform.
const {chromium} = require('../browser-tests/node_modules/playwright');
const fs = require('node:fs'), assert = require('node:assert/strict'), crypto = require('node:crypto');
const dir = 'docs/verification/frontier-clerks';
const read = file => JSON.parse(fs.readFileSync(dir+'/'+file+'.json'));
const local = read('selected'), officers = read('officers');
require('../../game/officer-paintings.js');
require('../../game/court-rulers.js');
const registry = require('../../game/portraits.js').create();

const rows = {
  clerks: [
    ['yilou-9','kuna-7','buyeo-8','zhouhu-10','khwarazm-9'],
    ['xiyu-9','yueban-11','matsura-12','danhan-7','kuna-11']
  ].map(row=>row.map(key=>'local-'+key)),
  officers: [
    ['0112','0072','0234','0827','world-yueban-chief'],
    ['0103','0699','0014','world-iki-guard','0420']
  ].map(row=>row.map(key=>key.includes('-')?key:'san14-candidate-'+key))
};
const targets = [15,20,25,30,35];
const styles = `
* { box-sizing:border-box } body {margin:0;background:#0d2627;color:#f8edcf;font:17px "PingFang SC",sans-serif}
main{padding:24px 28px 19px;width:1216px}
header,footer{display:flex;justify-content:space-between;align-items:baseline}
header{padding-bottom:15px;border-bottom:1px solid #947a4c}
header strong{font:600 28px "Songti SC",serif;letter-spacing:2px}
header span,footer{color:#c4d4ce}section{display:grid;grid-template-columns:repeat(5,224px);gap:10px}
h2{text-align:center;color:#eed195;font:normal 26px Georgia;margin:12px 0 1px}
figure{margin:0}img{width:224px;display:block;outline:1px solid #cfae6e;outline-offset:-1px}
figcaption{display:flex;align-items:center;justify-content:center;gap:8px;padding:9px 0 5px;font-size:17px}
b{color:#f1d6a2;font:22px Georgia;font-variant-numeric:tabular-nums}footer{font-size:15px;border-top:1px solid #947a4c;padding-top:13px;margin-top:10px}
`;
(async()=>{
  const browser = await chromium.launch({channel:'chromium'});
  const evidence = {};
  try {
    const page = await browser.newPage({viewport:{width:1216,height:850}});
    for(const [kind, pair] of Object.entries(rows)){
      const clerks = kind==='clerks';
      evidence[kind]=[];
      const figures = pair.map((row,side)=>row.map((key,col)=>{
        const [zone,yaw,pitch,sha] = clerks?local[key].slice(1):officers[key];
        assert.ok(Math.abs((side?1:-1)*yaw-targets[col])<1);
        const item = clerks?{path:'/assets/frontier/'+key+'.webp'}:registry.asset(key,'detail');
        const bytes = fs.readFileSync('game'+item.path);
        assert.equal(crypto.createHash('sha256').update(bytes).digest('hex'),sha);
        evidence[kind].push({key,target:targets[col],zone,yaw,pitch,mirror:!!item.mirror});
        return `<figure><img style="transform:scaleX(${item.mirror?-1:1})" src="data:image/webp;base64,${bytes.toString('base64')}">
        <figcaption>${side?'向右':'向左'} <b>${Math.abs(yaw).toFixed(1)}°</b></figcaption></figure>`;
      }).join('')).join('');
      await page.setContent(`<!doctype html><meta charset="utf-8"><style>${styles}</style>
      <main><header><strong>${clerks?'域外文吏':'常服武将'} · 转头角度</strong><span>以画面左右为准　｜　正脸 0°</span></header>
      <section>${targets.map(n=>'<h2>'+n+'°</h2>').join('')}${figures}</section>
      <footer><span>上排朝画面左侧，下排朝画面右侧。每列上方为目标角度，图下为估测值。</span>
      <span>不同人物　·　俯仰角略有差异</span></footer></main>`);
      await page.evaluate(()=>Promise.all([...document.images].map(i=>i.decode())));
      await page.locator('main').screenshot({path:dir+'/angles-'+kind+'.jpg',type:'jpeg',quality:96});
    }
    fs.writeFileSync(dir+'/examples.json',JSON.stringify(evidence,null,2)+'\n');
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
