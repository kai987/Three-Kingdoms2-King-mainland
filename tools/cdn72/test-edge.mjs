import assert from 'node:assert/strict';
import worker from './edge.mjs';
import {readFileSync} from 'node:fs';
const {origin,groups}=JSON.parse(readFileSync(new URL('../../game/config/art-delivery.json',import.meta.url)));
const store=new Map(),pending=[];
globalThis.caches={default:{
 match:async key=>store.get(key.url)?.clone(),
 put:async(key,r)=>store.set(key.url,r)
}};
let reads=0;
const obj='v1/'+groups.officers+'/assets/officers/test.webp',url=origin+'/'+obj;
const env={ART:{get:async key=>{
 reads++;
 return key===obj?{httpEtag:'"test"',customMetadata:{sha256:'test'},body:'original'}:null;
}}};
const run=(url,method='GET')=>worker.fetch(new Request(url,{method}),env,{waitUntil:p=>pending.push(p)});
assert.equal((await run(origin+'/api/state')).status,404);
assert.equal((await run(url,'PUT')).status,405);
assert.equal((await run(url+'.js')).status,404);
assert.equal(reads,0);
const r=await run(url+'?v=gis');
assert.equal(await r.text(),'original');
assert.equal(r.headers.get('access-control-allow-origin'),'*');
assert.match(r.headers.get('cache-control'),/immutable, no-transform/);
await Promise.all(pending);
assert.equal(await (await run(url,'HEAD')).text(),'');
assert.equal(await (await run(url)).text(),'original');
assert.equal(reads,1);
assert.equal((await run(url.replace('test.webp','missing.webp'))).status,404);
assert.deepEqual([...store.keys()],[url]);
console.log('Read-only edge, object miss, cached HEAD and query reuse OK');
