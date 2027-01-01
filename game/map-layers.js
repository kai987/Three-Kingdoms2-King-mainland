/* Retained map display lists. World coordinates are always those of the live
   SVG. Leave hit targets, text, filters, masks and the accessible tree there. */
'use strict';
(function(root){
 const source=typeof document==='undefined'?null:document.currentScript?.src;
 const pad=.50; // includes the camera's .46 compositor margin
 const overlaps=(a,b)=>a.x<=b.x+b.width&&a.x+a.width>=b.x&&a.y<=b.y+b.height&&a.y+a.height>=b.y;
 const expand=(b,x,y=x)=>({x:b.x-x,y:b.y-y,width:b.width+2*x,height:b.height+2*y});
 const frame=b=>expand(b,b.width*pad,b.height*.32);
 // Use the same density limit for choosing the GIS mip and allocating the
 // worker canvas. The viewport alone omits the compositor's pan margins.
 function density(rect,scale,dpr,limit,terrain){
  const mobile=Math.min(rect.width,rect.height)*scale<850;
  // A padded phone viewport can cross 850 CSS px on rotation or on
  // entering fullscreen. Keep terrain continuous across this breakpoint.
  // Retain the smaller overlay budgets for roads, borders and ports.
  const area=terrain?9000000:mobile?2300000:4500000;
  return Math.min(scale*dpr,Math.sqrt(area/(rect.width*rect.height)),
   Math.min(limit,terrain?6144:4096)/Math.max(rect.width,rect.height));
 }
 const limits=new WeakMap();
 function rasterFrame(view,scale,dpr){
  // Preserve multiplication order at integer edges, including DPR 3.
  return expand(view,Math.ceil(view.width*pad*scale*dpr)/(scale*dpr),
   Math.ceil(view.height*.32*scale*dpr)/(scale*dpr));
 }
 function terrainDensity(box,scale,dpr,svg){
  // SVG fallback samples directly at device density. Only a mounted
  // compositor needs to budget its offscreen drag margin.
  if(svg&&!limits.has(svg))return scale*dpr;
  return density(rasterFrame(box,scale,dpr),scale,dpr,limits.get(svg)??6144,true);
 }
 const contains=(a,b)=>a.x<=b.x&&a.y<=b.y&&a.x+a.width>=b.x+b.width&&a.y+a.height>=b.y+b.height;

 // Never remove a city or alter its tabindex. Only skip its decorative paint,
 // with a conservative margin for the castle, flag and selection halo.
 function cityIndex(svg){
  const rows=[];
  for(const node of svg.querySelectorAll('.city-hit[data-road-town]')){
   const [x,y,u,v]=node.dataset.roadTown.split(/\s+/).map(Number);
   if([x,y,u,v].every(Number.isFinite))
    rows.push({node,x:Math.min(x,u),y:Math.min(y,v),width:Math.abs(x-u),height:Math.abs(y-v)});
  }
  return (box,scale)=>{
   const rect=box&&expand(frame(box),45+90/scale);
   for(const row of rows){
    const hidden=!!rect&&!overlaps(row,rect);
    if(row.hidden!==hidden){row.node.toggleAttribute('data-off-map',hidden);row.hidden=hidden;}
   }
  };
 }

 // Absolute subpaths remain intact (including joins and dash origins). An
 // unsupported command always falls back to the entire, unmodified path.
 function segments(d){
  if(!/^M[0-9.,\sML+eE-]+$/.test(d)||!d.includes('M',1))return [{d}];
  return d.slice(1).split('M').map(part=>{
   const numbers=part.match(/[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?/g);
   const item={d:'M'+part};
   if(!numbers||numbers.length%2)return item;
   let x=Infinity,y=Infinity,u=-Infinity,v=-Infinity;
   for(let i=0;i<numbers.length;i+=2){
    const a=+numbers[i],b=+numbers[i+1];
    x=Math.min(x,a);y=Math.min(y,b);u=Math.max(u,a);v=Math.max(v,b);
   }
   return {...item,x,y,width:u-x,height:v-y};
  });
 }

 if(typeof module!=='undefined'&&module.exports){module.exports={overlaps,segments,frame,contains,cityIndex,terrainDensity};return;}

 function list(svg,terrainOnly){
  const jobs=[],defs=new Map(),styles=new Map();
  const style=e=>{if(!styles.has(e))styles.set(e,getComputedStyle(e));return styles.get(e);};
  const visible=e=>e&&style(e).display!=='none'&&style(e).visibility==='visible'&&+style(e).opacity>0;
  // Symbols repeat for every harbour and army. Scope to this SVG snapshot.
  const symbols=new Map();
  function ref(e){
   const id=e.getAttribute('href');
   if(!id?.startsWith('#'))return null;
   if(!symbols.has(id))symbols.set(id,svg.querySelector(id));
   return symbols.get(id);
  }
  const number=(e,k)=>Number(e.getAttribute(k)||0);
  const box=e=>({x:number(e,'x'),y:number(e,'y'),width:number(e,'width'),height:number(e,'height')});
  function picture(e){
   const href=e?.getAttribute('href');
   if(!href||!visible(e)||e.hasAttribute('transform')||style(e).filter!=='none')return null;
   const url=new URL(href,document.baseURI);
   if(url.origin!==location.origin&&!root.GamePaths?.isMapArt?.(url))return null;
   const r=box(e);
   if(!(r.width>0&&r.height>0)||!['xMidYMid meet','xMidYMid','none',null].includes(e.getAttribute('preserveAspectRatio')))return null;
   return {...r,url:url.href,stretch:e.getAttribute('preserveAspectRatio')==='none',alpha:+style(e).opacity};
  }
  function stroke(e){
   const path=e.localName==='use'?ref(e):e;
   if(!path||path.localName!=='path'||!path.getAttribute('d'))return null;
   const s=style(e);
   if(!s.stroke.startsWith('rgb')||s.filter!=='none'||s.transform!=='none'||s.strokeDashoffset!=='0px')return null;
   if(!defs.has(path))defs.set(path,path.getAttribute('d'));
   return {d:defs.get(path),colour:s.stroke,alpha:+s.opacity*Number(s.strokeOpacity),
    width:parseFloat(s.strokeWidth),cap:s.strokeLinecap,join:s.strokeLinejoin,
    dash:s.strokeDasharray==='none'?[]:s.strokeDasharray.split(/[, ]+/).map(parseFloat),
    fixed:path.getAttribute('vector-effect')==='non-scaling-stroke'||s.vectorEffect==='non-scaling-stroke'};
  }
  function group(name,nodes,make){
   const live=Array.from(nodes).filter(visible);
   if(!live.length||!visible(live[0].parentElement))return;
   const items=live.map(make);
   if(items.every(Boolean))jobs.push({name,items,nodes:live});
  }
  const base=svg.querySelector(':scope > image:first-of-type'),detail=svg.querySelector('#map-detail');
  // Keep the single decoded seasonal overview shared by the SVG, loading
  // screen and filters. Re-fetching that 6K plate from a worker costs a
  // second full decode (and another network request with no-store).
  // The worker composes the near-field GIS tiles and oil relief above it.
  if(base&&detail&&detail.parentElement===svg&&!detail.hasAttribute('data-direct')&&visible(detail)){
   const tiles=[...detail.querySelectorAll('image')];
   if(tiles.every(e=>e.dataset.ready==='1')){
    const images=[...tiles],nodes=[detail],oil=detail.nextElementSibling;
    if(oil?.id==='oil-relief'&&visible(oil)){images.push(oil);nodes.push(oil);}
    const items=images.map(picture);
    if(items.length&&items.every(Boolean))jobs.push({name:'terrain',nodes,items});
   }
  }
  if(terrainOnly)return jobs;
  group('border',svg.querySelectorAll('#realm-areas > use[href="#realm-border"]'),stroke);
  // The live atlas filters toggle individual reaches, banks and ferry signs
  // synchronously. Keep those SVG layers live together while inspecting them.
  if(svg.closest('#stage')?.dataset.network==='true')return jobs;
  for(const layer of svg.querySelectorAll('[data-road-tier]')){
   // The patterned topcoat remains vector, above the cached earth and verge.
   const roads=[...layer.querySelectorAll(':scope > use')].filter(e=>!style(e).stroke.startsWith('url('));
   group('road-'+layer.dataset.roadTier,roads,stroke);
  }
  // Keep the channel mask on the parent. Arrows and the yellow river border
  // stay SVG, including their CSS rules for ice and hidden routes.
  group('water',svg.querySelectorAll('.navigation-ink > :is(.river-lane,.coastal-lane)'),stroke);
  const images=new Map();
  function sprite(e){
   const symbol=ref(e);
   if(!symbol)return null;
   if(!images.has(symbol))images.set(symbol,picture(symbol.localName==='image'?symbol:
     symbol.children.length===1?symbol.querySelector('image'):null));
   const p=images.get(symbol);
   if(!p||style(e).filter!=='none')return null;
   // Read the transform without consolidating the SVGTransformList in place.
   let m=new DOMMatrix();
   for(let i=0;i<e.transform.baseVal.numberOfItems;i++)m=m.multiply(e.transform.baseVal.getItem(i).matrix);
   if(m.b||m.c||!m.a||!m.d)return null;
   return {...p,x:m.e+(number(e,'x')+p.x+(m.a<0?p.width:0))*m.a,
    y:m.f+(number(e,'y')+p.y+(m.d<0?p.height:0))*m.d,flipX:m.a<0,flipY:m.d<0,
    width:p.width*Math.abs(m.a),height:p.height*Math.abs(m.d),alpha:p.alpha*Number(style(e).opacity)};
  }
  const ports=svg.querySelectorAll('#harbours > use[href^="#quay-"]');
  group('ports',ports,sprite);
  const army=svg.querySelector('#army-marks');
  if(visible(army)){
   group('army',army.querySelectorAll(':scope > [data-army-city]'),e=>{
    const m=e.transform.baseVal.getItem(0)?.matrix;
    if(!m||m.a!==1||m.d!==1||m.b||m.c)return null;
    const parts=[];
    for(const child of e.children){
     if(!visible(child))continue;
     const s=style(child);
     if(child.localName==='use'){
      const icon=sprite(child);
      if(!icon)return null;
      parts.push({...icon,x:m.e+icon.x,y:m.f+icon.y});
     }else if(['rect','path'].includes(child.localName)){
      parts.push({...box(child),dx:m.e,dy:m.f,r:number(child,'rx'),path:child.getAttribute('d'),
       fill:s.fill,line:s.stroke,weight:parseFloat(s.strokeWidth),alpha:+s.opacity});
     }else return null;
    }
    return {x:m.e-48,y:m.f-48,width:96,height:96,parts};
   });
  }
  return jobs;
 }

 // A replaced scene can immediately reclaim an idle renderer. No game
 // state or scene DOM crosses this hand-off, only immutable asset caches.
 // Parked workers can serve successive SVG roots. Never recycle a request ID.
 let spare=null,expiry,sequence=0;
 function park(worker){
  spare?.terminate();clearTimeout(expiry);
  spare=worker;
  const drop=()=>{worker.terminate();if(spare===worker)spare=null;};
  worker.onmessage=worker.onerror=worker.onmessageerror=drop;
  expiry=setTimeout(drop,12000);
 }
 function mount(svg,refresh){
  if(!svg.dataset.gis||svg.dataset.projection==='laea'||!source||!root.Worker||!root.OffscreenCanvas||!root.WebGL2RenderingContext||
     !document.createElement('canvas').getContext('bitmaprenderer')||svg.hasAttribute('data-port-review'))return;
  limits.set(svg,6144);
  const cull=cityIndex(svg);
  let worker,dead=false,serial=0,timer,view,scale,dpr,current,waiting=false;
  const slots=[];
  // Keep the last complete frame through short pans and wheel/pinch bursts.
  // It stays in world coordinates. Never drag past the displayed texture.
  let presented,revision=0,vectors=null;
  // The worker keeps a matching display list. Only camera and tile changes
  // may reuse it. All observed overlay/style changes invalidate both copies.
  const covers=box=>!presented||contains(presented.rect,box);
  function release(terrainOnly=false){
   for(let i=slots.length-1;i>=0;i--){
    const {el,nodes}=slots[i];
    if(terrainOnly&&el.dataset.gpuLayer!=='terrain')continue;
    el.remove();slots.splice(i,1);
    for(const n of nodes)n.removeAttribute('data-gpu-source');
   }
   if(!terrainOnly||!slots.length){
    presented=null;
    delete svg.dataset.gpu;
   }
  }
  // Tile nodes can disappear and return in a pinch without changing the
  // authored plate. Compare actual decoded sources and coordinates, never
  // just the zoom level or the number of tiles.
  const detail=svg.querySelector('#map-detail');
  function tilesKey(){
   if(!detail)return '';
   if(detail.hasAttribute('data-direct'))return 'direct';
   return JSON.stringify([...detail.querySelectorAll('image')].map(n=>
    ['href','x','y','width','height','data-ready'].map(k=>n.getAttribute(k))));
  }
  function aligned(){
   return presented&&dpr===presented.dpr&&scale===presented.scale&&covers(view);
  }
  function restore(){
   clearTimeout(timer);current=presented;
  }
  function destroy(){
   if(dead)return;
   dead=true;limits.delete(svg);observer.disconnect();clearTimeout(timer);
   if(worker){
    if(waiting||!svg.dataset.gpu)worker.terminate();
    else park(worker);
   }
   release();cull(null);
  }
  function failure(){
   waiting=true;destroy();refresh?.();
  }
  function receive({data}){
   if(data.error){failure();return;}
   const {id,rect,images}=data;
   // A late or duplicate reply must not clear the new request's busy flag.
   if(!waiting||serial!==id||dead||!svg.isConnected){
    for(const im of images)im.close();
    return;
   }
   waiting=false;
   if(!current?.jobs||current.id!==id||held||svg.classList.contains('dragging')){
    for(const im of images)im.close();
    if(current?.id===id)current=null;
    if(!current)schedule();
    return;
   }
   // Validate the complete composition before hiding any SVG sources. An
   // interrupted transfer must never mix an old terrain with new boundaries.
   const match=images.length===current.jobs.length&&rect&&
    ['x','y','width','height'].every(k=>rect[k]===current.rect[k])&&contains(rect,view)&&
    current.revision===revision&&current.tiles===tilesKey()&&
    images.every((im,i)=>im.width>0&&im.height>0&&svg.contains(current.jobs[i].nodes[0]));
   if(!match){
    for(const im of images)im.close();
    if(retrying){failure();return;}
    retrying=true;vectors=null;invalidate(covers(view));return;
   }
   retrying=false;
   try{
    const batch=images.map((im,i)=>{
     const {nodes,name}=current.jobs[i];
     const el=document.createElementNS('http://www.w3.org/2000/svg','foreignObject');
     const canvas=document.createElement('canvas');
     canvas.width=im.width;canvas.height=im.height;
     el.setAttribute('width',im.width);el.setAttribute('height',im.height);
     el.setAttribute('transform','translate('+rect.x+' '+rect.y+') scale('+rect.width/im.width+' '+rect.height/im.height+')');
     el.setAttribute('aria-hidden','true');el.setAttribute('pointer-events','none');
     el.dataset.gpuLayer=name;
     canvas.getContext('bitmaprenderer').transferFromImageBitmap(im);
     el.append(canvas);
     return {nodes,el};
    });
    release(current.terrainOnly);
    for(const slot of batch){
     slot.nodes[0].before(slot.el);slots.push(slot);
     for(const n of slot.nodes)n.setAttribute('data-gpu-source','');
    }
    presented=current={rect,scale,dpr,revision,tiles:current.tiles};
    if(!svg.dataset.gpu)svg.dataset.gpu='webgl2';
    if(data.limit<limits.get(svg)){
     limits.set(svg,data.limit);
     refresh?.();
    }
   }catch{destroy();}
   finally{for(const im of images)im.close();}
  }
  let held=false,retrying=false;
  function hold(value){
   // During a compositor-only move, view still describes the previous
   // camera. Only the presented frame has passed the pan coverage test.
   held=value;
   if(held&&current?.jobs)current=null;
   if(!held&&!current)schedule();
  }
  function render(){
   if(dead||held||waiting||!svg.isConnected||!view||svg.classList.contains('dragging'))return;
   try{
    // Non-tile scene changes release the whole frame in the observer.
    // For a pan on the same grid only the new terrain needs CSS or GPU work.
    const terrainOnly=!!aligned();
    // Retain a complete, aligned plate while its replacements decode.
    // Tile load, failure and removal each notify the observer below.
    if(terrainOnly&&slots.some(s=>s.el.dataset.gpuLayer==='terrain')&&
       detail?.querySelector('image:not([data-ready])'))return;
    const reuseVectors=!terrainOnly&&vectors!==null;
    const changed=terrainOnly||reuseVectors?slots.filter(s=>s.el.dataset.gpuLayer==='terrain'):slots;
    for(const {nodes} of changed)for(const n of nodes)n.removeAttribute('data-gpu-source');
    const jobs=list(svg,terrainOnly||reuseVectors);
    const layers=jobs.map(j=>({name:j.name,items:j.items}));
    if(reuseVectors)jobs.push(...vectors);
    for(const {nodes} of changed)for(const n of nodes)n.setAttribute('data-gpu-source','');
    if(!jobs.length){
     release(terrainOnly);
     if(presented)presented.tiles=null;
     return;
    }
    if(!worker){
     clearTimeout(expiry);worker=spare||new Worker(source,{name:'map-layers'});spare=null;
     worker.onmessage=receive;worker.onerror=failure;worker.onmessageerror=failure;
    }
    // Align the overscan to physical pixels so high-contrast edges
    // don't blur when the compositor positions a ready layer.
    const rect=terrainOnly?presented.rect:rasterFrame(view,scale,dpr);
    serial=++sequence;
    current={id:serial,jobs,rect,terrainOnly,revision,tiles:tilesKey()};waiting=true;
    worker.postMessage({id:serial,rect,scale,dpr,layers,terrainOnly,reuseVectors});
    if(!terrainOnly&&!reuseVectors)vectors=jobs.filter(j=>j.name!=='terrain');
   }catch{destroy();}
  }
  function schedule(){
   clearTimeout(timer);
   if(dead||held||waiting||svg.classList.contains('dragging'))return;
   // The last tile load and pointer release both schedule a fresh pass.
   // Coalesce synchronous changes and observer notifications, with a bounded fallback
   // for incomplete tiles so that other layers never wait on the network.
   const pending=detail&&!detail.hasAttribute('data-direct')&&detail.querySelector('image:not([data-ready])');
   timer=setTimeout(render,worker&&!pending?0:130);
  }
  function invalidate(keep=false){
   if(!keep)release();
   current=null;schedule();
  }
  function change(box,ratio){
   if(dead)return;
   const density=root.devicePixelRatio||1;
   // Check the viewport itself. The camera calls covers() before every
   // compositor move and rebases synchronously at the edge of the texture.
   const reusable=current&&current.revision===revision&&scale===ratio&&dpr===density&&contains(current.rect,box);
   if(dpr!==density||view&&(Math.abs(view.width*scale-box.width*ratio)>.5||
      Math.abs(view.height*scale-box.height*ratio)>.5))vectors=null;
   view=box;scale=ratio;dpr=density;
   cull(box,scale);
   if(reusable){
    // The pending camera can cover a pan while the previous bitmap does not.
    if(!covers(box))release();
    return;
   }
   const covered=presented&&density===presented.dpr&&covers(box);
   if(covered&&revision===presented.revision&&ratio===presented.scale){
    // A wheel/pinch burst ended back inside the committed frame. Cancel
    // even an in-flight replacement, without discarding the visible image.
    restore();
    return;
   }
   invalidate(covered&&ratio>=presented.scale*.75&&ratio<=presented.scale*1.34);
  }
  const observer=new MutationObserver(records=>{
   let tiles=false;
   for(const r of records){
    if(r.type==='childList'&&[...r.addedNodes,...r.removedNodes].every(e=>e.dataset?.gpuLayer))continue;
    // Heading arrows stay vector-only. Scaling one must not drop the
    // river, terrain and border bitmaps already under the pointer.
    if(r.attributeName==='style'&&r.target.classList?.contains('sailing-direction'))continue;
    if(r.target===svg&&r.attributeName==='class'){
     if(!svg.classList.contains('dragging')&&!current)schedule();
     continue;
    }
    // A change of detail tiles within this same GIS plate can be shown
    // atomically. Topic, ownership, season and theme changes cannot.
    if((r.type==='childList'||['href','data-ready','data-direct'].includes(r.attributeName))&&
       r.target.closest?.('#map-detail')){tiles=true;continue;}
    vectors=null;revision++;invalidate();return;
   }
   if(tiles){
    revision++;
    if(aligned()&&presented.tiles===tilesKey()){
     presented.revision=revision;restore();
    }else{
     if(detail.hasAttribute('data-direct')||!detail.childElementCount)release(true);
     invalidate(true);
    }
   }
  });
  for(const el of [svg,svg.closest('#stage'),svg.closest('.map-frame'),document.documentElement,document.body]){
   if(el)observer.observe(el,{attributes:true,attributeFilter:['data-interface','data-topic','data-network',
    'data-ink','data-range','data-realms','data-army','data-army-metric','data-districts','data-layers-off','data-no-realm-colour','class']});
  }
  for(const el of svg.querySelectorAll('#map-detail,#oil-relief,#oil-symbols,#army-marks,#harbours,.navigation-ink,[data-road-tier],#realm-areas')){
   observer.observe(el,{subtree:true,childList:true,attributes:true,
    attributeFilter:['href','data-ready','data-direct','data-ice-state','stroke','d','class','transform','style']});
  }
  return {change,destroy,covers,hold};
 }

 if(source){root.GameMapLayers={mount,terrainDensity};return;}

 // Worker entry, served by the same content-addressed script as the client.
 // Keep one context for all layers, one in-flight frame, no readPixels.
 function renderer(){
  const target=new OffscreenCanvas(1,1);
  const gl=target.getContext('webgl2',{alpha:true,antialias:false,depth:false,stencil:false,premultipliedAlpha:true});
  if(!gl)throw Error('WebGL2 unavailable');
  target.addEventListener('webglcontextlost',()=>root.postMessage({error:true}));
  const program=gl.createProgram();
  function shader(type,code){
   const s=gl.createShader(type);
   gl.shaderSource(s,'#version 300 es\n'+code);gl.compileShader(s);
   if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error('Map shader');
   gl.attachShader(program,s);gl.deleteShader(s);
  }
  shader(gl.VERTEX_SHADER,`
   uniform vec4 quads[64];
   out vec2 uv;
   void main(){
    uv=vec2(gl_VertexID & 1, gl_VertexID >> 1);
    vec4 quad=quads[gl_InstanceID];
    vec2 p=quad.xy+uv*quad.zw;
    gl_Position=vec4(p.x*2.-1.,1.-2.*p.y,0.,1.);
   }`);
  shader(gl.FRAGMENT_SHADER,`
   precision highp float;
   uniform sampler2D tex;
   uniform float alpha;
   in vec2 uv;
   out vec4 color;
   void main(){color=texture(tex,uv)*alpha;}`);
  gl.linkProgram(program);
  if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error('Map shader link');
  const quad=gl.getUniformLocation(program,'quads[0]'),alpha=gl.getUniformLocation(program,'alpha');
  const limit=Math.min(gl.getParameter(gl.MAX_TEXTURE_SIZE),gl.getParameter(gl.MAX_RENDERBUFFER_SIZE));
  const ink=new OffscreenCanvas(1,1),ctx=ink.getContext('2d');
  const textures=new Map(),paths=new Map(),sheets=new Map();
  // Creating an ImageBitmap from an SVGImageElement can synchronously
  // rasterise the entire atlas on the UI thread. Decode cached same-origin
  // files here. Keep compressed sheets, never an unbounded decoded atlas.
  // Account for compressed sources separately from GPU textures. Trim
  // on resize as well as on insertion (including desktop to mobile).
  let compressed=0,sheetBudget=0;
  function trimSheets(reserve){
   while(sheets.size&&compressed+reserve>sheetBudget){
    const [key,old]=sheets.entries().next().value;
    sheets.delete(key);compressed-=old.size;
   }
  }
  async function sheet(url){
   let blob=sheets.get(url);
   if(!blob){
    const response=await fetch(url,{mode:'cors',credentials:'omit',referrerPolicy:'no-referrer',cache:'force-cache'});
    if(!response.ok)throw Error('Map sheet unavailable');
    blob=await response.blob();
    if(blob.size<=sheetBudget){
     trimSheets(blob.size);sheets.set(url,blob);compressed+=blob.size;
    }
   }else{
    sheets.delete(url);sheets.set(url,blob);
   }
   return createImageBitmap(blob,{premultiplyAlpha:'premultiply'});
  }
  let bytes=0;
  function upload(bitmap){
   const tex=gl.createTexture();
   gl.bindTexture(gl.TEXTURE_2D,tex);
   gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);
   gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);
   gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
   gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,true);
   gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,bitmap);
   return tex;
  }
  async function texture(url,upcoming){
   upcoming?.delete(url);
   let asset=textures.get(url);
   if(asset){textures.delete(url);textures.set(url,asset);return asset;}
   // Evicting a decoded texture should not force another round trip
   // through the network or service worker during a zoom reversal.
   const bmp=await sheet(url);
   try{
    const {width,height}=bmp,size=width*height*4;
    if(Math.max(width,height)>limit||size>budget)throw Error('Map texture too large');
    while(bytes+size>budget){
     // A phone can hold fewer decoded tiles than one viewport. Evict
     // an already drawn item before a hit needed later in this pass.
     // Otherwise each miss can evict the next tile in drawing order.
     let key=textures.keys().next().value;
     if(upcoming?.has(key)){
      for(const other of textures.keys())if(!upcoming.has(other)){key=other;break;}
     }
     const old=textures.get(key);
     gl.deleteTexture(old.tex);textures.delete(key);bytes-=old.size;
    }
    asset={width,height,tex:upload(bmp),size};
    bytes+=size;textures.set(url,asset);
    return asset;
   }finally{bmp.close();}
  }
  function draw(tex,x,y,w,h,opacity){
   gl.bindTexture(gl.TEXTURE_2D,tex);
   gl.uniform4f(quad,x,y,w,h);gl.uniform1f(alpha,opacity);
   gl.drawArrays(gl.TRIANGLE_STRIP,0,4);
  }
  // Only adjacent identical sprites may share a draw. Keep transparency
  // order, and submit before any upload could evict the current texture.
  const quads=new Float32Array(64*4);
  function geometry(d){
   let parts=paths.get(d);
   if(!parts){
    parts=segments(d).map(({d,...bounds})=>({...bounds,path:new Path2D(d)}));
    // A new dated boundary/road path can be several MB. Never retain
    // stale compound meshes from many successive ownership changes.
    if(paths.size>=256)paths.delete(paths.keys().next().value);
    paths.set(d,parts);
   }
   return parts;
  }
  let budget,plate,overlays=[];
  return async({rect,scale,dpr,layers,id,terrainOnly,reuseVectors})=>{
   if(reuseVectors)layers.push(...overlays);
   else if(!terrainOnly)overlays=layers.filter(layer=>layer.name!=='terrain');
   const mobile=Math.min(rect.width,rect.height)*scale<850;
   budget=(mobile?72:144)*1024*1024;
   sheetBudget=(mobile?12:24)*1024*1024;
   trimSheets(0);
   const ratio=density(rect,scale,dpr,limit,false);
   // Retain exactly one composition of the static plate between turns.
   // The key includes every tile, seasonal URL, overlay, alpha and crop.
   const terrain=layers.find(l=>l.name==='terrain');
   const detail=terrain?.items.some(item=>item.url?.includes('/map-426/'));
   const terrainRatio=detail?density(rect,scale,dpr,limit,true):ratio;
   const tw=Math.max(1,Math.round(rect.width*terrainRatio)),th=Math.max(1,Math.round(rect.height*terrainRatio));
   const key=terrain&&JSON.stringify([tw,th,rect,terrain.items]);
   if(plate&&plate.key!==key){gl.deleteTexture(plate.tex);plate=null;}
   if(terrain)budget-=tw*th*4;
   // Cache native 16 px tiles only when the complete window fits with
   // one tile of headroom. Otherwise retain the original cropped path.
   const nativeFits=detail&&limit>=2498&&(terrain.items.length+1)*2498*2402*4<=budget;
   while(bytes>budget){
    const [url,old]=textures.entries().next().value;
    gl.deleteTexture(old.tex);textures.delete(url);bytes-=old.size;
   }
   gl.useProgram(program);
   gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
   const activePaths=new Set(layers.flatMap(layer=>layer.items.filter(p=>p.d).map(p=>p.d)));
   if(activePaths.size)for(const key of paths.keys())if(!activePaths.has(key))paths.delete(key);
   const images=[];
   for(const {items,name} of layers){
    const w=name==='terrain'?tw:Math.max(1,Math.round(rect.width*ratio));
    const h=name==='terrain'?th:Math.max(1,Math.round(rect.height*ratio));
    if(target.width!==w)target.width=w;
    if(target.height!==h)target.height=h;
    gl.viewport(0,0,w,h);
    const sx=w/rect.width,sy=h/rect.height;
    function beginInk(){
     if(ink.width!==w)ink.width=w;
     if(ink.height!==h)ink.height=h;
     ctx.setTransform(1,0,0,1,0,0);ctx.clearRect(0,0,w,h);
     ctx.setTransform(sx,0,0,sy,-rect.x*sx,-rect.y*sy);
    }
    gl.clear(gl.COLOR_BUFFER_BIT);
    if(name==='terrain'&&plate){
     // Framebuffer copies use a bottom-left texture origin.
     draw(plate.tex,0,1,1,-1,1);
     if(gl.getError()!==gl.NO_ERROR||gl.isContextLost())throw Error('Lost map context');
     images.push(target.transferToImageBitmap());
     continue;
    }
    let painted=false;
    function flush(){
     if(!painted)return;
     const tex=upload(ink);draw(tex,0,0,1,1,1);gl.deleteTexture(tex);painted=false;
    }
    let sprite=null,opacity,count=0;
    function submit(){
     if(!count)return;
     gl.bindTexture(gl.TEXTURE_2D,sprite.tex);
     gl.uniform4fv(quad,quads,0,count*4);
     gl.uniform1f(alpha,opacity);
     gl.drawArraysInstanced(gl.TRIANGLE_STRIP,0,4,count);
     count=0;sprite=null;
    }
    const visible=new Map();
    const upcoming=name==='terrain'?new Set(items.map(p=>p.url)):null;
    for(const item of items){
     if(item.x!==undefined&&!overlaps(item,rect))continue;
     for(const p of item.parts||[item]){
      if(p.url){
       flush();
       // All intermediate GIS levels fit the minimum WebGL2 texture size.
       // Share one byte-limited texture cache across scales and seasons.
       const crop=name==='terrain'&&!/\/map-426\/(?:d4|d6|mid|d12)\//.test(p.url)&&
        !(nativeFits&&/\/map-426\/(?:(?:spring|summer|winter)\/)?eqc-/.test(p.url));
       if(count&&(sprite!==textures.get(p.url)||opacity!==p.alpha||crop))submit();
       const asset=sprite||(crop?await sheet(p.url):await texture(p.url,upcoming));
       let {x,y,width,height}=p;
       if(!p.stretch){
        const size=Math.min(width/asset.width,height/asset.height);
        x+=(width-asset.width*size)/2;y+=(height-asset.height*size)/2;
        width=asset.width*size;height=asset.height*size;
       }
       if(p.flipX){x+=width;width=-width;}
       if(p.flipY){y+=height;height=-height;}
       if(crop){
        // The atlas can exceed MAX_TEXTURE_SIZE. Crop at device resolution
        // before upload; the GPU still composes each tile at its native alpha.
        beginInk();ctx.globalAlpha=1;ctx.drawImage(asset,x,y,width,height);asset.close();
        const tex=upload(ink);draw(tex,0,0,1,1,p.alpha);gl.deleteTexture(tex);
       }else if(name==='terrain'){
        draw(asset.tex,(x-rect.x)/rect.width,(y-rect.y)/rect.height,width/rect.width,height/rect.height,p.alpha);
       }else{
        sprite=asset;opacity=p.alpha;
        const i=count*4;
        quads[i]=(x-rect.x)/rect.width;quads[i+1]=(y-rect.y)/rect.height;
        quads[i+2]=width/rect.width;quads[i+3]=height/rect.height;
        if(++count===64)submit();
       }
       continue;
      }
      submit();
      if(!painted){beginInk();painted=true;}
      ctx.globalAlpha=p.alpha;
      if(p.d){
       const units=p.fixed?1/scale:1;
       ctx.lineWidth=p.width*units;ctx.lineJoin=p.join;ctx.lineCap=p.cap;
       ctx.strokeStyle=p.colour;ctx.setLineDash(p.dash.map(n=>n*units));
       if(!visible.has(p.d)){
        const path=new Path2D(),clip=expand(rect,24+24/scale);
        for(const part of geometry(p.d))if(part.x===undefined||overlaps(part,clip))path.addPath(part.path);
        visible.set(p.d,path);
       }
       ctx.stroke(visible.get(p.d));
      }else{
       ctx.save();ctx.translate(p.dx,p.dy);
       ctx.setLineDash([]);ctx.lineCap='butt';ctx.lineJoin='miter';
       const path=new Path2D(p.path||'');
       if(!p.path)path.roundRect(p.x,p.y,p.width,p.height,p.r);
       if(p.fill!=='none'){ctx.fillStyle=p.fill;ctx.fill(path);}
       if(p.line!=='none'){ctx.strokeStyle=p.line;ctx.lineWidth=p.weight;ctx.stroke(path);}
       ctx.restore();
      }
     }
    }
    submit();flush();
    if(name==='terrain'){
     plate={key,tex:gl.createTexture()};
     gl.bindTexture(gl.TEXTURE_2D,plate.tex);
     gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);
     gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);
     gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
     gl.copyTexImage2D(gl.TEXTURE_2D,0,gl.RGBA,0,0,w,h,0);
    }
    if(gl.getError()!==gl.NO_ERROR||gl.isContextLost())throw Error('Lost map context');
    images.push(target.transferToImageBitmap());
   }
   root.postMessage({id,rect,images,limit},images);
  };
 }
 let render;
 root.onmessage=async({data})=>{
  try{render??=renderer();await render(data);}
  catch(e){root.postMessage({error:String(e)});}
 };
})(globalThis);
