/* Static Pages edition only. The build inserts the immutable map inventory.
   Never handle navigation, APIs, saves, arbitrary queries or other sites. */
'use strict';
const inventory=/* MAP_INVENTORY */null;
const directory=new URL('assets/map-426/',self.registration.scope).href;
const name='tk2-map-v1:'+self.registration.scope;
const maxBytes=96*1024*1024,maxEntries=160;
let writes=Promise.resolve();
const pending=new Map();
self.addEventListener('activate',event=>event.waitUntil(self.clients.claim()));

async function store(cache,key,copy,hash,size){
 if(copy.status!==200||!['basic','cors'].includes(copy.type)||copy.redirected||
    !/^image\/webp\b/i.test(copy.headers.get('Content-Type')||'')||
    /(?:no-store|private)/i.test(copy.headers.get('Cache-Control')||''))return;
 const bytes=await copy.arrayBuffer();
 if(bytes.byteLength!==size)return;
 const digest=new Uint8Array(await crypto.subtle.digest('SHA-256',bytes));
 if(Array.from(digest,b=>b.toString(16).padStart(2,'0')).join('')!==hash)return;
 // Serialize admission, including eviction, across images and tabs.
 // Keys include the encoded length so a worker restart needs no body reads.
 const admit=async()=>{
  const keys=await cache.keys();
  const length=k=>Number(new URL(k.url).searchParams.get('bytes'))||0;
  let total=keys.reduce((n,k)=>n+length(k),size);
  while(keys.length&&(total>maxBytes||keys.length>=maxEntries)){
   const oldest=keys.shift();
   await cache.delete(oldest);total-=length(oldest);
  }
  await cache.put(key,new Response(bytes,{headers:{'Content-Type':'image/webp','Content-Length':String(size)}}));
 };
 writes=writes.then(admit,admit);
 await writes;
}

async function locate(request,hash,size){
 const key=directory+'cache/'+hash+'?bytes='+size;
 let cache;
 try{
  cache=await caches.open(name);
  const hit=await cache.match(key);
  if(hit)return {response:hit};
 }catch{cache=null;}
 // Anonymous CORS also gives the cache a readable response for SVG
 // images, whose default cross-origin requests would be opaque.
 const response=inventory.remote&&request.url.startsWith(inventory.remote)?
  await fetch(request.url,{mode:'cors',credentials:'omit',referrerPolicy:'no-referrer',cache:request.cache}):
  await fetch(request);
 return {response,saved:cache&&store(cache,key,response.clone(),hash,size).catch(()=>{})};
}

self.addEventListener('fetch',event=>{
 const req=event.request;
 if(!inventory||req.method!=='GET'||req.mode==='navigate'||(req.destination&&req.destination!=='image')||
    req.headers.has('Range')||
    req.headers.has('Authorization')||['reload','no-store','no-cache'].includes(req.cache))return;
 const source=req.url.startsWith(directory)?directory:inventory.remote;
 if(!source||!req.url.startsWith(source))return;
 const file=req.url.slice(source.length),stamp='?v='+inventory.version;
 if(!file.endsWith(stamp))return;
 const entry=inventory.files[file.slice(0,-stamp.length)];
 if(!Array.isArray(entry))return;
 const [hash,size]=entry;
 // The SVG image and the composition worker can ask for the same tile.
 // Return an independent stream to each while writing the cache only once.
 let task=pending.get(req.url);
 if(!task){
  task=locate(req,hash,size);
  pending.set(req.url,task);
  event.waitUntil(task.then(result=>result.saved).catch(()=>{}).finally(()=>pending.delete(req.url)));
 }
 event.respondWith(task.then(result=>result.response.clone()));
});
