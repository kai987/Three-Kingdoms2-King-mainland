// Paired fresh Chromium sessions; digest the rendered logical view outside the timer.
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {chromium} from 'playwright';

const [control,candidate,...files]=process.argv.slice(2);
if(!files.length || [control,candidate].some(url=>!['127.0.0.1','localhost'].includes(new URL(url).hostname)))
  throw Error('Expected two local build URLs followed by input saves');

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

for(let i=0;i<files.length;i++){
  const bytes=await readFile(files[i]), input=createHash('sha256').update(bytes).digest('hex');
  for(let block=0;block<2;block++){
    const order=(i+block)%2?['control','candidate']:['candidate','control'];
    const pair={};
    for(const build of order){
      pair[build]=await windowFor(build==='control'?control:candidate,bytes);
      console.log(JSON.stringify({input,block,build,...pair[build]}));
    }
    for(const [index,a] of pair.control.rows.entries()){
      const b=pair.candidate.rows[index];
      if(a.turn!==b.turn || a.save!==b.save || a.view!==b.view)throw Error('Paired window diverged');
    }
  }
}
