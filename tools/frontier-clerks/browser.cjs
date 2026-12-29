// Exercise the built site's actual registry, event and family image helpers.
const {chromium} = require('../../tools/browser-tests/node_modules/playwright');
const fs = require('node:fs'), path = require('node:path'), assert = require('node:assert/strict');
const base = 'docs/verification/frontier-clerks', site = 'build/clerks/site';
const active = require('../../docs/verification/frontier-clerks/selected.json');
const groups = ['zhouhu','ujjain','paithan','vijayapuri'];
const labels = ['州胡','西薩特拉普','百乘','案達羅甘蔗'];
const near = require('../../docs/verification/frontier-clerks/near.json').flatMap(([a,b])=>[a,b]);
const wide = Object.keys(active).filter(k => Math.abs(active[k][2])>30);
const region = k => k.split('-')[1];
const large = Object.keys(active).filter(k => groups.includes(region(k))).sort((a,b)=>groups.indexOf(region(a))-groups.indexOf(region(b)));
const screens = [];
(async()=>{
  const browser = await chromium.launch({channel:'chromium'});
  try {
    const page = await browser.newPage();
    const failures = [];
    page.on('pageerror', e=>failures.push(e.message));
    page.on('requestfailed', req=>failures.push(req.url()));
    await page.route('**/*',route=>{
      const file = new URL(route.request().url()).pathname;
      if(file === '/') return route.fulfill({contentType:'text/html',body:'<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="style.css"><link rel="stylesheet" href="events.css"><script src="portraits.js"></script><script src="civil-staff.js"></script><main></main>'});
      const filePath = path.join(site,file);
      if (!fs.existsSync(filePath)) return route.abort();
      return route.fulfill({path:filePath});
    });
    await page.goto('http://portraits.test/');
    await page.addStyleTag({content:'body{display:block;padding:0;margin:0;overflow:auto;height:auto;background:#081f1e}main{display:block;container-type:normal;color:#f3deae;padding:14px}section{display:grid;gap:5px}figure{margin:0}h2{font:20px serif;margin:13px 0 8px}img{display:block}'});
    async function draw(rows,locale,cols,size,mode,file) {
      await page.setViewportSize({width: cols*(size+5)+24+(file==='near.jpg'?50:0),height:1000});
      const count = await page.evaluate(async ({rows,locale,cols,size,mode})=>{
        const host=document.querySelector('main');
        host.innerHTML=rows.map(([title,keys])=>
           (title?'<h2>'+title+'</h2>':'')+'<section style="grid-template-columns:repeat('+cols+',1fr)">'+keys.map(key=>{
             const markup = mode==='family'?GamePortraits.civilHtml(key,'',{locale}):GameCivilStaff.portrait({portrait:key},locale,
               {className:mode==='event'?'event-staff-face':'civil-staff-portrait'});
             return '<figure>'+markup+'</figure>';
           }).join('')+'</section>').join('');
        if (rows[0][0].startsWith('跨區')) {
          host.querySelector('section').classList.add('pairs');
          for (const im of host.querySelectorAll('img')) im.style.borderWidth='0';
        }
        await Promise.all([...document.images].map(async im=>{
          im.loading='eager';
          if(mode==='event') im.style.cssText='width:48px;height:60px;object-fit:cover';
          if(mode==='large') im.style.cssText='width:'+size+'px;height:'+size+'px;object-fit:cover';
          await im.decode();
          if(im.naturalWidth!==224||im.naturalHeight!==224||!im.alt)throw Error(im.src);
        }));
        const bounds=host.getBoundingClientRect();
        for (const image of document.images) {
          const r=image.getBoundingClientRect();
          if (r.width<40 || r.height<48 || r.bottom>bounds.bottom || r.right>bounds.right)
            throw Error('Clipped gallery '+image.src);
        }
        return document.images.length;
      },{rows,locale,cols,size,mode});
      assert.equal(count,rows.flatMap(r=>r[1]).length);
      if (file) await page.locator('main').screenshot({path:base+'/'+file, type:'jpeg',quality:93});
      screens.push({locale,mode,count,file});
    }
    const keys=Object.keys(active);
    await draw(groups.map((k,i)=>[labels[i],large.filter(id=>region(id)===k)]),'zh-Hant',12,100,'large','four.jpg');
    await draw([['側向複核 · 30° 以上',wide]],'ja',10,95,'large','wide.jpg');
    await page.addStyleTag({content:'section.pairs figure:nth-child(even){margin-right:10px}'});
    await draw([['跨區複核 · 每兩幅一對',near]],'zh-Hant',10,86,'large','near.jpg');
    await draw([['在地文吏',keys]],'zh-Hant',12,64,'card','cards.jpg');
    await draw([['在地文吏',keys]],'ja',6,48,'event');
    await draw([['子女',keys]],'ja',6,48,'family');
    assert.deepEqual(failures,[]);
    fs.writeFileSync(base+'/browser.json',JSON.stringify({version:browser.version(),screens,failures},null,2)+'\n');
    console.log(screens);
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
