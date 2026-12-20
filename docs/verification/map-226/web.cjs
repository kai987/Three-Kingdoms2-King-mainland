// Run after turns.py. One local Chromium, one module worker at a time.
'use strict';
const fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const cases=['208-10','190-01','235-01'];
function compare(file){
 const rows=fs.readFileSync(file,'utf8').trim().split('\n').map(s=>JSON.parse(s));
 assert.equal(rows.length,54);
 const median=a=>a.sort((a,b)=>a-b)[1];
 for(const scene of [...cases,'all']){
  const times={base:[],new:[]},commands={base:[],new:[]};
  for(let run=0;run<3;run++){
   const take=v=>rows.filter(r=>r.version===v&&r.run===run&&(scene==='all'||scene===r.scenario));
   const results=rs=>rs.map(({scenario,turn,save,view})=>[scenario,turn,save,view]);
   assert.deepEqual(results(take('base')),results(take('new')));
   for(const v of Object.keys(times)){
    const list=take(v);
    assert.equal(list.length,scene==='all'?9:3);
    times[v].push(list.reduce((s,r)=>s+r.ms,0)/list.length);
    commands[v].push(list.reduce((s,r)=>s+r.commandMs,0)/list.length);
   }
  }
  const a=median(times.base),b=median(times.new);
  const x=median(commands.base),y=median(commands.new);
  console.log(scene,'with compact save',a.toFixed(2),b.toFixed(2),((1-b/a)*100).toFixed(2),
              'command',x.toFixed(2),y.toFixed(2),((1-y/x)*100).toFixed(2));
 }
}
async function measure({version,initial,run}){
 const w=new Worker('/'+version+'/browser-engine-worker.js',{type:'module'});
 try{
  const cache=GameViewCache.create(),decoder=new TextDecoder();
  const parse=raw=>cache.hydrate(JSON.parse(raw));
  let id=0;
  const request=(path,value)=>new Promise((resolve,reject)=>{
   const timeout=setTimeout(()=>reject(new Error(path+' timeout')),120000);
   w.onmessage=({data})=>{
    if(data.type!=='response'||data.id!==id)return;
    clearTimeout(timeout);
    if(data.status!==200)reject(new Error(path+' '+data.status+' '+data.body.slice(0,100)));
    else resolve(typeof data.body==='string'?data.body:decoder.decode(data.body));
   };
   const transport=path.startsWith('/api/save')?{}:{
    view_cache:cache.token(true),accept_utf8:true,shared_rows:cache.sharedRows};
   w.postMessage({id:++id,type:'request',method:value?'POST':'GET',path,body:value?JSON.stringify(value):null,...transport});
  });
  const sha=async raw=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(raw))),
   n=>n.toString(16).padStart(2,'0')).join('');
  let revision=parse(await request('/api/state')).revision;
  const rows=[];
  for(const scene of [null,...Object.keys(initial)]){
   const save=initial[scene||'208-10'];
   revision=parse(await request('/api/load',{save,revision})).revision;
   for(let turn=1;turn<=(scene?3:1);turn++){
    const t=performance.now();
    const v=await request('/api/command',{kind:'observe_turn',payload:{},revision});
    const view=parse(v);
    revision=view.revision;
    const commandMs=performance.now()-t;
    const saved=await request('/api/save?compact=1');
    const ms=performance.now()-t;
    if(scene){
     // Worker hash seeds can change dictionary order (e.g. inbound cargo).
     // Keep every key, value and array order. Hashing is outside the timer.
     const canonical=JSON.stringify(view,(_,x)=>x&&typeof x==='object'&&!Array.isArray(x)
       ?Object.fromEntries(Object.keys(x).sort().map(k=>[k,x[k]])):x);
     rows.push({version,run,scenario:scene,turn,ms,commandMs,save:await sha(saved),
                rawView:await sha(v),view:await sha(canonical)});
    }
   }
  }
  return rows;
 }finally{w.terminate();}
}
async function main(){
 if(process.argv[2]==='--report')return compare(path.join(__dirname,'web.jsonl'));
 const roots={base:path.resolve(process.argv[2],'build/web'),new:path.resolve('build/web')};
 const file='build/governance/web.jsonl';
 const initial=Object.fromEntries(cases.map(k=>[k,JSON.parse(fs.readFileSync('build/governance/'+k+'.json'))]));
 fs.writeFileSync(file,'');
 const server=http.createServer((req,res)=>{
  const {pathname}=new URL(req.url,'http://localhost');
  if(pathname==='/'){res.setHeader('Content-Type','text/html');return res.end('<!doctype html>');}
  const [,v,...parts]=pathname.split('/');
  if(!Object.hasOwn(roots,v)||!parts.every(s=>/^[\w.-]+$/.test(s)&&s!=='..'))return res.writeHead(404).end();
  const p=path.join(roots[v],...parts);
  res.setHeader('Content-Type',/\.m?js$/.test(p)?'text/javascript':p.endsWith('.wasm')?'application/wasm':'application/octet-stream');
  fs.createReadStream(p).on('error',()=>res.writeHead(404).end()).pipe(res);
 });
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
 let browser;
 try{
  browser=await require('playwright').chromium.launch();
  console.log('Chromium',browser.version());
  for(const [name,root] of Object.entries(roots))console.log(name,createHash('sha256').update(fs.readFileSync(root+'/runtime/python.zip')).digest('hex'));
  const page=await browser.newPage();
  await page.goto('http://127.0.0.1:'+server.address().port+'/');
  for(let run=0;run<3;run++)for(const version of run%2?['new','base']:['base','new']){
   await page.addScriptTag({url:'/'+version+'/view-cache.js'});
   const rows=await page.evaluate(measure,{version,initial,run});
   fs.appendFileSync(file,rows.map(r=>JSON.stringify(r)+'\n').join(''));
   console.log(run,version,rows.map(r=>Math.round(r.ms)));
  }
  compare(file);
 }finally{
  if(browser)await browser.close();
  server.close();
 }
}
main().catch(err=>{console.error(err);process.exitCode=1;});
