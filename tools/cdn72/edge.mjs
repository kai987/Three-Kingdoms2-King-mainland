// Only immutable, public artwork lives in this bucket. Never proxy an arbitrary URL.
export default {
 async fetch(request,env,ctx){
  const url=new URL(request.url);
  const cors={'Access-Control-Allow-Origin':'*','Timing-Allow-Origin':'*','Cross-Origin-Resource-Policy':'cross-origin'};
  if(!['GET','HEAD'].includes(request.method))return new Response(null,{status:405,headers:cors});
  if(!/^\/v1\/[a-f0-9]{64}\/assets\/(?:map-426|map-detail|officers|frontier|court\/rulers|event-scenes|loading\/history\/4k)\/(?:[\w-]+\/)*[\w-]+\.webp$/.test(url.pathname))
   return new Response(null,{status:404,headers:cors});
  url.search='';
  const key=new Request(url.href),cache=caches.default;
  let response=await cache.match(key);
  if(!response){
   const row=await env.ART.get(url.pathname.slice(1));
   if(!row)return new Response(null,{status:404,headers:cors});
   response=new Response(row.body,{headers:{...cors,'Content-Type':'image/webp',
    'Cache-Control':'public, max-age=31536000, immutable, no-transform',
    'X-Content-Type-Options':'nosniff','ETag':row.httpEtag,'X-Image-SHA256':row.customMetadata.sha256}});
   ctx.waitUntil(cache.put(key,response.clone()));
  }
  return request.method==='HEAD'?new Response(null,{headers:response.headers}):response;
 }
};
