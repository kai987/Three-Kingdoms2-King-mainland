'use strict';
// Upload only reviewed, public files from a self-contained game build.
// Run under an authenticated Wrangler CLI. There is no deployed write route.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const {getPlatformProxy}=require('wrangler');
const [site,output,mode]=process.argv.slice(2);
assert.ok(site&&output&&['upload','audit'].includes(mode));
const hash=raw=>createHash('sha256').update(raw).digest('hex');
const manifest=JSON.parse(fs.readFileSync(path.join(site,'runtime/build.json')));
const groups=['map-426','event-scenes','officers','frontier','court/rulers','map-detail','loading/history/4k'];
const sources={},files={},steps=[];
for(const group of groups){
 const rows=Object.entries(manifest.files).filter(([key])=>key.startsWith('assets/'+group+'/')&&
  (group!=='map-426'||/\/(eqc-[-\d]+|world|expanded)\.webp$/.test(key)&&!key.includes('/atlas'))).sort(([x],[y])=>x<y?-1:x>y?1:0);
 assert.ok(rows.length,group);
 const token=hash(rows.map(([key,row])=>key+' '+row.sha256+'\n').join(''));
 sources[group]=token;
 for(const [key,row] of rows){
  assert.match(key,/^assets\/(?:[\w-]+\/)*[\w-]+\.webp$/);
  files[key]=row;
  steps.push({key,id:'v1/'+token+'/'+key,...row});
 }
}
fs.mkdirSync(output,{recursive:true});
const save=(name,data)=>fs.writeFileSync(path.join(output,name),JSON.stringify(data)+'\n');
save('catalog.json',{sources,files});
console.log('inventory',steps.length,steps.reduce((n,v)=>n+v.bytes,0),sources);
async function run(){
 const proxy=await getPlatformProxy({configPath:path.join(__dirname,'wrangler.jsonc'),envFiles:[],persist:false,remoteBindings:true});
 const store=proxy.env.ART,ok=[],errors=[];
 try{
  const existing=new Map();
  let cursor;
  do{
   const page=await store.list({prefix:'v1/',include:['customMetadata'],cursor});
   for(const item of page.objects)existing.set(item.key,item);
   cursor=page.truncated?page.cursor:null;
  }while(cursor);
  let index=0;
  const consume=async()=>{
   while(index<steps.length&&errors.length<12){
    const item=steps[index++],{key,id,sha256,bytes}=item;
    for(let attempt=0;attempt<5;attempt++){
     try{
      const current=existing.get(id);
      if(current){
       assert.equal(current.size,bytes);assert.equal(current.customMetadata.sha256,sha256);
      }else{
       assert.equal(mode,'upload');
       const raw=fs.readFileSync(path.join(site,key));
       assert.equal(hash(raw),sha256);
       const sent=await store.put(id,raw,{sha256,customMetadata:{sha256},httpMetadata:{contentType:'image/webp'}});
       assert.equal(sent.size,bytes);
      }
      if(mode==='audit'){
       const obj=await store.get(id);
       assert.equal(hash(Buffer.from(await obj.arrayBuffer())),sha256);
      }
      ok.push([key,sha256,bytes]);
      if(ok.length%250===0||ok.length===1)console.log(mode,ok.length,new Date().toISOString());
      break;
     }catch(e){
      if(attempt===4){errors.push(key);console.log('failed',key,String(e.message).slice(0,170));}
      else await new Promise(r=>setTimeout(r,450*(attempt+1)));
     }
    }
   }
  };
  await Promise.all(Array.from({length:12},consume));
  console.log('complete',ok.length,errors.length);
  assert.equal(ok.length,steps.length);
 }finally{
  save(mode+'.json',{ok:ok.sort((a,b)=>a[0].localeCompare(b[0])),errors});
  await proxy.dispose();
 }
}
run().catch(e=>{console.error(e.message.slice(0,210));process.exitCode=1;});
