/* Resolve shipped assets under both a domain root and a Pages project path. */
'use strict';
(function(root){
 const entry=root.document?.currentScript,script=entry?.src;
 const base=script?new URL('.',script):null;
 const origins=new Map(),local=new Set();
 if(entry?.dataset?.art){
  const {origin,groups,local:shipped=[]}=JSON.parse(entry.dataset.art);
  if(origin==='https://tk2-art-cdn-v1.kai987.workers.dev'){
   for(const key of shipped)local.add('/'+key);
   for(const [group,stamp] of Object.entries(groups)){
    if(/^[0-9a-f]{64}$/.test(stamp))origins.set(group,origin+'/v1/'+stamp);
   }
  }
 }
 function remote(value){
  if(!origins.size||!value.endsWith('.webp'))return null;
  const match=/^\/assets\/(map-426|map-detail|officers|frontier|court\/rulers|event-scenes|loading\/history\/4k)\/((?:[\w-]+\/)*[\w-]+\.webp)$/.exec(value);
  if(!match)return null;
  if(match[1]==='map-426'&&!/^(?:(?:d4|d6|mid|d12)\/)?(?:(?:spring|summer|winter)\/)?(?:eqc--?\d+--?\d+|world|expanded)\.webp$/.test(match[2]))return null;
  return origins.get(match[1]);
 }
 function asset(value){
  if(!base||typeof value!=='string')return value;
  const name=value.startsWith('assets/')?'/'+value:value;
  if(local.has(name))return new URL('.'+name,base).pathname;
  const host=remote(name);
  if(host)return host+name;
  if(!['/config/duel-appearances.json','/config/battlefield-city-bindings.json'].includes(value)&&!/^\/(?:assets|locales|wasm|vendor)\//.test(value)&&!/^\/[A-Za-z0-9-]+\.js$/.test(value))return value;
  return new URL('.'+value,base).pathname;
 }
 const isMapArt=url=>['map-426','map-detail'].some(group=>origins.has(group)&&
  url.href.startsWith(origins.get(group)+'/assets/'+group+'/')&&
  remote(url.pathname.slice(origins.get(group).length-url.origin.length))===origins.get(group));
 // The opening previews stay on the document origin even when their
 // full resolution counterpart is delivered from a separate host.
 function overview(src,level){
  const folder='atlas'+(2*level)+'/';
  const host=origins.get('map-426');
  if(host&&src.startsWith(host+'/assets/map-426/')){
   const url=new URL(src);
   return asset(url.pathname.slice(host.length-url.origin.length).replace('/map-426/','/map-426/'+folder))+url.search;
  }
  return src.replace('/map-426/','/map-426/'+folder);
 }
 const api={asset,base:base?.href||null,isMapArt,overview};
 if(typeof module==='object'&&module.exports)module.exports=api;else root.GamePaths=Object.freeze(api);
})(typeof window==='object'?window:globalThis);
