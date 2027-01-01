/* Map 2.7. Four display pixels per world unit, with the native road map as fallback. */
'use strict';
(function(root){
 const VERSION='map-regions-v2',SOURCE='/assets/map-road-centers.png',ASSET='/assets/map-regions.webp';
 const MAPS='svg#world-map, svg.event-map, svg[data-transfer-supply-svg]',XLINK='http://www.w3.org/1999/xlink';
 const RETRY_DELAYS=[1000,4000,16000];
 if(root?.GameMapTerrain?.version===VERSION&&root.GameMapTerrain.controller)return;
 const installed=new WeakMap();
 function install({document=root?.document,Image=root?.Image}={}){
  if(!document?.documentElement||typeof Image!=='function')return null;
  if(installed.has(document))return installed.get(document);
  const network=document.defaultView;
  let active=false,destroyed=false,image=null,retryTimer=null,retryCount=0;
  const source=root?.GamePaths?.asset(SOURCE)||SOURCE;
  const artHash=document.currentScript?.getAttribute?.('data-art-sha256');
  // build_web injects content hashes. Local serve.py revalidates bare paths by ETag.
  const suffix=/^[a-f0-9]{64}$/i.test(artHash||'')?'?v='+artHash:'';
  const fallback=root?.GameMapGeography?(root.GamePaths?.asset('/assets/map-geographic-preview.webp')||'/assets/map-geographic-preview.webp')+suffix:source;
  const asset=(root?.GamePaths?.asset(ASSET)||ASSET)+suffix;
  const href=node=>node.getAttribute('href')||node.getAttributeNS(XLINK,'href');
  function replace(svg){
   if(destroyed||!active||!svg?.matches?.(MAPS)||!svg.isConnected)return false;
   // A map's direct image is its background. Never touch images in filters,
   // definitions, portraits, sprite layers or an unrelated SVG illustration.
   const background=Array.from(svg.children).find(node=>node.localName==='image'&&[source,asset,fallback].includes(href(node)));
   if(!background)return false;
   let changed=false;
   if(href(background)!==asset){
    background.setAttribute('href',asset);
    if(background.hasAttributeNS(XLINK,'href'))background.setAttributeNS(XLINK,'xlink:href',asset);
    background.setAttribute('data-terrain-art',VERSION);changed=true;
   }
   // Late decode can land after the old raster and its patch masks were
   // inserted. Keep the vector path referenced by the road layer intact.
   for(const selector of ['g[data-terrain-recolor="chengdu-west"]','g[data-terrain-repair]']){
    for(const layer of svg.querySelectorAll(selector)){layer.remove();changed=true;}
   }
   return changed;
  }
  function refresh(){
   if(destroyed||!active)return 0;
   let changed=0;for(const svg of document.querySelectorAll(MAPS))if(replace(svg))changed++;
   return changed;
  }
  let finish;
  const ready=new Promise(resolve=>{finish=resolve;});
  function cancelRetry(){
   if(retryTimer===null)return;
   network.clearTimeout(retryTimer);
   retryTimer=null;
  }
  function load(){
   if(destroyed||image)return;
   cancelRetry();
   const candidate=new Image();
   image=candidate;
   candidate.decoding='async';
   function loaded(ok){
    if(destroyed||image!==candidate||active)return;
    candidate.onload=candidate.onerror=null;
    active=ok&&candidate.naturalWidth===5408&&candidate.naturalHeight===4096;
    if(active){
     // Retain the decoded image so new SVGs can reuse it during an outage.
     refresh();
    }else{
     image=null;
     if(network?.navigator?.onLine!==false&&retryCount<RETRY_DELAYS.length){
      retryTimer=network?.setTimeout(()=>{
       retryTimer=null;
       load();
      },RETRY_DELAYS[retryCount++])??null;
     }
    }
    finish(active);
   }
   candidate.onerror=()=>loaded(false);
   candidate.onload=()=>{
    if(typeof candidate.decode==='function')Promise.resolve().then(()=>candidate.decode()).then(()=>loaded(true),()=>loaded(false));
    else loaded(true);
   };
   candidate.src=asset;
  }
  let demanded=!root?.GameMapChronology;
  function reconnect(){
   if(!demanded)return;
   retryCount=0;
   load();
  }
  // The renderers resolve before inserting SVG markup. Setting the fallback
  // href first would initiate a request even if it were replaced before paint.
  // The active GIS board never uses the legacy 4x plate. Load it on
  // first request from a legacy map, event or explicit readiness check.
  function demand(){
   if(!demanded){demanded=true;load();}
  }
  const controller={get ready(){demand();return ready;},refresh,
   resolve(background){
    if(background!==source)return background;
    demand();
    return active?asset:fallback;
   },
   get active(){return active;},destroy(){
   if(destroyed)return;
   destroyed=true;active=false;
   cancelRetry();
   network?.removeEventListener('online',reconnect);
   if(image)image.onload=image.onerror=null;
   image=null;installed.delete(document);finish(false);
  }};
  installed.set(document,controller);
  // Until decoding succeeds the original map and recolor stay together. A
  // missing/corrupt asset therefore retains a complete, usable old map.
  network?.addEventListener('online',reconnect);
  if(demanded)load();
  return controller;
 }
 const api={version:VERSION,SOURCE,ASSET,install};
 if(typeof module==='object'&&module.exports)module.exports=api;
 if(root){root.GameMapTerrain=api;api.controller=install();}
})(typeof window==='object'?window:null);
