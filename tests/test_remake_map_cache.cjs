'use strict';
// Exercise the published worker's fetch and quota paths without a DOM.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const {webcrypto,createHash}=require('node:crypto');
const scope='https://example.org/game/',prefix=scope+'assets/map-426/';
const file='d4/spring/eqc--2-0.webp',version='a'.repeat(64),url=prefix+file+'?v='+version;
const digest=createHash('sha256').update('plate').digest('hex');
const remote='https://cdn.example.org/v1/'+digest+'/assets/map-426/';
const inventory={version,remote,files:{[file]:[digest,5]}};
const source=fs.readFileSync('game/map-cache-sw.js','utf8').replace('/* MAP_INVENTORY */null',JSON.stringify(inventory));
const listeners={},storage=new Map();
let body='plate',fetches=0,unavailable=false,full=false,policy='public';
const cache={
 keys:async()=>Array.from(storage.keys(),key=>({url:key})),
 delete:async key=>storage.delete(key.url),
 match:async key=>storage.get(key)?.clone(),
 put:async(key,value)=>{if(full)throw Error('Quota exceeded');storage.set(key,value)}
};
vm.runInNewContext(source,{
 self:{registration:{scope},addEventListener:(name,f)=>{listeners[name]=f}},
 URL,Response,crypto:webcrypto,
 caches:{open:async name=>{assert.ok(name.endsWith(scope));if(unavailable)throw Error('No storage');return cache}},
 fetch:async (req,opts)=>{
  if(typeof req==='string'){
   assert.equal(req,remote+file+'?v='+version);
   assert.equal(opts.mode,'cors');assert.equal(opts.credentials,'omit');assert.equal(opts.referrerPolicy,'no-referrer');
  }
  fetches++;const response=new Response(body,{headers:{'Content-Type':'image/webp','Cache-Control':policy}});
  const clone=response.clone.bind(response);
  response.clone=()=>Object.defineProperty(clone(),'type',{value:opts?'cors':'basic'});
  return response;
 }
});
function load(at=url,props={}){
 const work=[];let pending;
 listeners.fetch({request:{method:'GET',url:at,headers:new Headers(),...props},
  waitUntil:p=>work.push(p),respondWith:p=>{pending=p}});
 if(!pending)return null;
 return Promise.all([pending,...work]).then(([r])=>r.text());
}
(async()=>{
 for(const path of [scope,scope+'runtime/build.json',scope+'api/save',url+'&retry=1',
   url.replace('spring','winter'),url.replace(version,'b'.repeat(64)),url.replace('/game/','/other/')])
  assert.equal(load(path),null);
 for(const opts of [{method:'POST'},{cache:'no-store'},{cache:'reload'},{destination:'script'},
   {headers:new Headers({Authorization:'excluded'})},{headers:new Headers({Range:'bytes=0-3'})}])
  assert.equal(load(url,opts),null);
 assert.deepEqual(await Promise.all([load(),load()]),['plate','plate']);
 assert.equal(fetches,1);assert.equal(storage.size,1);
 assert.equal(await load(),'plate');assert.equal(fetches,1);
 storage.clear();
 body='wrong';assert.equal(await load(),'wrong');assert.equal(storage.size,0);
 body='plate';policy='private';assert.equal(await load(),'plate');assert.equal(storage.size,0);
 policy='public';unavailable=true;assert.equal(await load(),'plate');unavailable=false;
 full=true;assert.equal(await load(),'plate');full=false;assert.equal(storage.size,0);
 storage.set(prefix+'old?bytes='+96*1024*1024,new Response('old'));
 await load();assert.equal(storage.size,1);
 storage.clear();
 for(let i=0;i<160;i++)storage.set(prefix+i+'?bytes=2',new Response('x'));
 await load();assert.equal(storage.size,160);assert.ok(!storage.has(prefix+'0?bytes=2'));
 storage.clear();
 const cdn=remote+file+'?v='+version,n=fetches;
 assert.equal(load(cdn.replace(digest,version)),null);
 assert.equal(load(cdn.replace('cdn.example','other.example')),null);
 assert.equal(await load(cdn),'plate');assert.equal(storage.size,1);
 assert.equal(await load(),'plate');assert.equal(fetches,n+1,'same content from both hosts shares one digest');
 console.log('Map storage: scoped GET, shared fetch, independent streams, digest validation, quotas, private responses and eviction passed');
})().catch(e=>{console.error(e);process.exitCode=1});
