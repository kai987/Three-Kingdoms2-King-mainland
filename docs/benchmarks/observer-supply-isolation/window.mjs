// Paired fresh Chromium sessions; digest the rendered logical view outside the timer.
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {createRequire} from 'node:module';
const {chromium}=createRequire(new URL('../../../tools/browser-tests/package.json',import.meta.url))('playwright');
const [url,file]=process.argv.slice(2);
if(new URL(url).hostname!=='127.0.0.1')throw Error('Expected a loopback build');

async function windowFor(url, bytes) {
  const browser=await chromium.launch({channel:'chromium'});
  try{
    const page=await browser.newPage();
    await page.goto(url);
    await page.locator('#game-loading-start').click({timeout:180000});
    await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
    if(!await page.evaluate(data=>loadSave(data),bytes.toString('utf8')))throw Error('Restore failed');
    await page.locator('#observer-speed').selectOption('instant');
    const rows=[];
    for(let i=0;i<5;i++){
      rows.push(await page.evaluate(async()=>{
        const turn=view.game.turn,start=performance.now();
        if(!await command('observe_turn')||view.game.turn!==turn+1)throw Error('Turn did not finish');
        const ms=performance.now()-start;
        const canonical=JSON.stringify(view,(_,v)=>v && typeof v==='object' && !Array.isArray(v)
          ? Object.fromEntries(Object.keys(v).sort().map(key=>[key,v[key]])):v);
        const hash=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(canonical));
        return {turn,ms,view:Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,'0')).join(''),
          save:(await request('/api/save')).checksum};
      }));
    }
    return {browser:browser.version(),rows};
  }finally{await browser.close();}
}

const bytes=await readFile(file),input=createHash('sha256').update(bytes).digest('hex');
console.log(JSON.stringify({input,...await windowFor(url,bytes)}));
