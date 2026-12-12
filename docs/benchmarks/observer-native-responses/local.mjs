// Fresh native server and browser per session. Use the actual public observer command.
import {spawn} from 'node:child_process';
import {createHash} from 'node:crypto';
import {once} from 'node:events';
import {readFile,writeFile} from 'node:fs/promises';
import {createRequire} from 'node:module';
import {resolve} from 'node:path';
import readline from 'node:readline';

const {chromium}=createRequire(new URL('../../../tools/browser-tests/package.json',import.meta.url))('playwright');
const [python,checkout,input,mode,output]=process.argv.slice(2);
const save=await readFile(input,'utf8');
const server=spawn(resolve(python),['-B','-u','game/serve.py','--port','0'],{
  cwd:checkout,env:{...process.env,PYTHONHASHSEED:'0',MARCH_CORE_BACKEND:'python'},
  stdio:['ignore','pipe','inherit']
});
const done=once(server,'exit');
let browser;
try {
  let url;
  for await(const line of readline.createInterface({input:server.stdout})){
    url=line.match(/http:\/\/127\.0\.0\.1:\d+\//)?.[0];
    if(url)break;
  }
  if(!url)throw Error('No server');
  browser=await chromium.launch({channel:'chromium'});
  const page=await browser.newPage(mode==='touch'?{hasTouch:true,isMobile:true,viewport:{width:390,height:844}}:{});
  await page.goto(url);
  await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy,null,{timeout:90000});
  const backend=await page.evaluate(async()=>await (await fetch('/api/march-status')).json());
  if(backend.engine!=='python')throw Error('Unexpected engine');
  const samples=[];
  const result={browser:browser.version(),input:createHash('sha256').update(save).digest('hex'),backend,mode,samples};
  async function restore(){
    if(!await page.evaluate(data=>loadSave(data),save))throw Error('Load failed');
    await page.locator('#observer-speed').selectOption('instant');
  }
  if(mode==='details')await page.evaluate(()=>{
    function wrap(object,key){
      const original=object[key];
      object[key]=function(...args){
        const t=performance.now(),v=original.apply(this,args);
        const finish=()=>{if(window.stats)stats[key]=(stats[key]??0)+performance.now()-t;};
        if(v?.then)return v.finally(finish);
        finish();return v;
      };
    }
    wrap(window,'fetch');wrap(Response.prototype,'json');wrap(viewCache,'hydrate');wrap(window,'render');
  });
  if(['desktop','touch'].includes(mode)){
    for(const fault of ['normal','stale','malformed']){
      await restore();
      const row=await page.evaluate(async fault=>{
        const original=window.fetch,turn=view.game.turn;
        let posts=0,reads=0;
        window.fetch=async(path,settings)=>{
          const reply=await original(path,settings);
          if(path==='/api/state')reads++;
          if(path!=='/api/command')return reply;
          posts++;
          const packet=await reply.clone().json();
          if(packet.transport!=='tk2-view-v1'||packet.static_catalog)throw Error('Expected warm compact reply');
          if(fault==='stale')viewCache.clear();
          return fault==='malformed'?new Response('{'):reply;
        };
        try{
          if(!await command('observe_turn')||view.game.turn!==turn+1||posts!==1||reads!==Number(fault!=='normal'))
            throw Error('Recovery failed');
          return {fault,posts,reads,turn,checksum:(await request('/api/save')).checksum};
        }finally{window.fetch=original;}
      },fault);
      samples.push(row);
    }
    if(new Set(samples.map(s=>s.checksum)).size!==1)throw Error('Recovery diverged');
    const compact=await page.evaluate(async()=>JSON.stringify(await request('/api/save?compact=1')));
    const next=()=>page.evaluate(async()=>{
      if(!await command('observe_turn'))throw Error('Continuation failed');
      return (await request('/api/save')).checksum;
    });
    result.continued=await next();
    await page.reload();
    await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
    if(!await page.evaluate(data=>loadSave(data),compact)||result.continued!==await next())throw Error('Reload diverged');
  }else{
    const n={gate:3,window:5,details:3,memory:100}[mode];
    if(!n)throw Error('Unknown mode');
    for(let i=0;i<n;i++){
      if(i===0||['gate','details'].includes(mode))await restore();
      const row=await page.evaluate(async mode=>{
        const turn=view.game.turn;
        if(mode==='details')window.stats={};
        const start=performance.now();
        if(!await command('observe_turn')||view.game.turn!==turn+1)throw Error('Turn failed');
        const ms=performance.now()-start;
        const row={turn,ms};
        if(mode==='details'){
          row.phases=window.stats;window.stats=null;
          const resource=performance.getEntriesByType('resource').filter(e=>e.name.endsWith('/api/command')).at(-1);
          row.encoded=resource.encodedBodySize;row.decoded=resource.decodedBodySize;
          row.transfer=resource.responseEnd-resource.responseStart;
        }
        if(mode!=='memory'){
          const canonical=JSON.stringify(view,(_,v)=>v&&typeof v==='object'&&!Array.isArray(v)
            ?Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
          const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(canonical));
          row.view=Array.from(new Uint8Array(digest),x=>x.toString(16).padStart(2,'0')).join('');
        }
        const saved=await request('/api/save');
        return {...row,checksum:saved.checksum,rng:saved.state.rng};
      },mode);
      if(mode==='memory'){
        const {execFileSync}=await import('node:child_process');
        row.server_rss_kib=Number(execFileSync('ps',['-o','rss=','-p',String(server.pid)],{encoding:'utf8'}));
        row.js_heap=await page.evaluate(()=>performance.memory.usedJSHeapSize);
      }
      samples.push(row);
    }
  }
  await writeFile(output,JSON.stringify(result)+'\n',{flag:'wx'});
}finally{
  if(browser)await browser.close();
  if(server.exitCode===null)server.kill('SIGTERM');
  await done;
}
