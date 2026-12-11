// Exercise the existing local game exactly as a player would. One fresh server per session.
import {createRequire} from 'node:module';
import {readFile,writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import readline from 'node:readline';
import {performance} from 'node:perf_hooks';
const root=new URL('../../../',import.meta.url);
const {chromium}=createRequire(new URL('tools/browser-tests/package.json',root))('playwright');
const [python,savePath,mode,output]=process.argv.slice(2);
if(!output||!['timing','details'].includes(mode))throw Error('Expected Python executable, save, mode and output');
const save=await readFile(savePath,'utf8'),started=performance.now();
const server=spawn(python,['-u','-B','game/serve.py','--port','0'],{cwd:root,env:{...process.env,PYTHONHASHSEED:'0',MARCH_CORE_BACKEND:'python'},stdio:['ignore','pipe','pipe']});
const exited=once(server,'exit');
let stderr='';
server.stderr.on('data',v=>{stderr=(stderr+v).slice(-2000);});
const listen=async()=>{
 for await(const line of readline.createInterface({input:server.stdout})){
  const m=line.match(/http:\/\/127\.0\.0\.1:(\d+)\//);
  if(m)return m[0];
 }
 throw Error('Local game failed to listen: '+stderr);
};
let timer,browser;
try{
 const url=await Promise.race([listen(),new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('Local game startup timeout')),180000);})]);
 clearTimeout(timer);
 const listenMs=performance.now()-started;
 browser=await chromium.launch({channel:'chromium'});const page=await browser.newPage();
 const at=performance.now();await page.goto(url);
 await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy,null,{timeout:180000});
 const uiMs=performance.now()-at;
 const status=await page.evaluate(async()=>(await fetch('/api/march-status')).json());
 if(status.engine!=='python')throw Error('Unexpected local backend '+JSON.stringify(status));
 if(mode==='details')await page.evaluate(()=>{
  window.localStats=null;
  const wrap=(fn,k)=>function(...args){
   if(!localStats)return fn.apply(this,args);
   const start=performance.now(),v=fn.apply(this,args);
   const add=()=>{localStats[k]=(localStats[k]||0)+performance.now()-start;};
   if(v?.then)return v.finally(add);add();return v;
  };
  window.fetch=wrap(window.fetch,'fetch');Response.prototype.json=wrap(Response.prototype.json,'json');
  request=wrap(request,'request');render=wrap(render,'render');
 });
 const samples=[];
 for(let i=0;i<3;i++){
  if(!await page.evaluate(x=>loadSave(x),save))throw Error('Local load failed');
  await page.locator('#observer-speed').selectOption('instant');
  const row=await page.evaluate(async details=>{
   if(details)window.localStats={};
   const t=performance.now(),turn=view.game.turn;
   if(!await command('observe_turn')||view.game.turn!==turn+1)throw Error('Local turn failed');
   const ms=performance.now()-t,times=window.localStats;window.localStats=null;
   const response=performance.getEntriesByType('resource').filter(e=>e.name.endsWith('/api/command')).at(-1);
   const raw=JSON.stringify(view,(_,v)=>v&&typeof v==='object'&&!Array.isArray(v)?Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
   const hash=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(raw)),saved=await request('/api/save');
   return {turn,ms,checksum:saved.checksum,view:Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,'0')).join(''),
    rng:saved.state.rng,...(details?{times,encoded_bytes:response?.encodedBodySize,decoded_bytes:response?.decodedBodySize}: {})};
  },mode==='details');
  samples.push(row);
 }
 await writeFile(output,JSON.stringify({browser:browser.version(),input:createHash('sha256').update(save).digest('hex'),
  mode,status,listen_ms:listenMs,ui_ready_ms:uiMs,samples})+'\n');
}finally{
 clearTimeout(timer);
 if(browser)await browser.close();
 if(server.exitCode===null&&server.signalCode===null)server.kill('SIGTERM');
 await exited;
}
