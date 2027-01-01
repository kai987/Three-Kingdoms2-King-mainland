/* Reproject the current seasonal survey on demand. A worker samples the same
 * inverse projection as the historical atlas, without a second terrain pack. */
'use strict';
(function(root){
 const worker=!root.document;
 const sheet=(w,h)=>{
  const c=worker?new OffscreenCanvas(w,h):document.createElement('canvas');
  c.width=w;c.height=h;
  return c;
 };
 // Neighbouring output cells often use the same source. Retain at most
 // one medium atlas or a small group of nearby high-resolution tiles.
 const decoded=new Map(),budget=15_000_000;
 let pixelsHeld=0;
 async function read(url){
  if(decoded.has(url)){
   const image=decoded.get(url);
   decoded.delete(url);decoded.set(url,image);
   return image;
  }
  let image;
  if(worker){
   const r=await fetch(url,{credentials:'omit',referrerPolicy:'no-referrer'});
   if(!r.ok)throw Error('Map source '+r.status);
   image=await createImageBitmap(await r.blob());
  }else{
   image=new Image();
   image.crossOrigin='anonymous';image.src=url;
   await image.decode();
  }
  pixelsHeld+=image.width*image.height;
  while(decoded.size&&pixelsHeld>budget){
   const [key,old]=decoded.entries().next().value;
   pixelsHeld-=old.width*old.height;
   old.close?.();decoded.delete(key);
  }
  decoded.set(url,image);
  return image;
 }
 async function convert({width,height,step,cols,grid,parts,scale,left,top,right,bottom}){
  // Crop first. Even at 16 pixels per unit there is never a full-detail world buffer.
  const canvas=sheet(right-left,bottom-top),ctx=canvas.getContext('2d',{willReadFrequently:true});
  for(const [url,x,y,w,h] of parts){
   const image=await read(url);
   ctx.drawImage(image,x-left,y-top,w,h);
  }
  const stride=canvas.width*4,src=ctx.getImageData(0,0,canvas.width,canvas.height).data;
  const dest=ctx.createImageData(width,height),dst=dest.data;
  // Linear interpolation of the inverse mesh, then bilinear sampling in
  // source pixel centres. Adjacent tiles share a one-pixel gutter.
  for(let y=0;y<height;y++){
   if(!worker&&y&&y%128===0)await new Promise(done=>setTimeout(done,0));
   const row=Math.floor(y/step),f=y/step-row;
   for(let x=0;x<width;x+=step){
    const k=2*(row*cols+x/step),j=k+2*cols;
    let u=grid[k]*(1-f)+grid[j]*f,v=grid[k+1]*(1-f)+grid[j+1]*f;
    const du=(grid[k+2]*(1-f)+grid[j+2]*f-u)*scale/step;
    const dv=(grid[k+3]*(1-f)+grid[j+3]*f-v)*scale/step;
    u=u*scale-left-.5;v=v*scale-top-.5;
    for(let n=x;n<Math.min(width,x+step);n++,u+=du,v+=dv){
     const a=Math.floor(u),b=Math.floor(v),px=u-a,py=v-b;
     const i=a*4+b*stride,r=(y*width+n)*4;
     for(let c=0;c<4;c++){
      const p=i+c,q=p+stride;
      dst[r+c]=(src[p]*(1-px)+src[p+4]*px)*(1-py)+(src[q]*(1-px)+src[q+4]*px)*py;
     }
    }
   }
  }
  canvas.width=width;canvas.height=height;ctx.putImageData(dest,0,0);
  return worker?canvas.convertToBlob():new Promise(resolve=>canvas.toBlob(resolve));
 }
 if(worker){
  root.onmessage=async({data})=>{
   try{root.postMessage(await convert(data));}catch{root.postMessage(null);}
  };
  return;
 }
 const script=document.currentScript.src;
 let thread,disabled=false,expiry;
 function raster(job){
  function local(){
   clearTimeout(expiry);
   expiry=setTimeout(()=>{decoded.clear();pixelsHeld=0;},15000);
   return convert(job);
  }
  if(disabled||!root.Worker||!root.OffscreenCanvas||!root.createImageBitmap)return local();
  clearTimeout(expiry);
  return new Promise((resolve,reject)=>{
   function fallback(){
    disabled=true;thread?.terminate();thread=null;
    local().then(resolve,reject);
   }
   try{
    thread??=new Worker(script,{name:'map-lambert'});
    thread.onmessage=({data})=>{
     if(!data)return fallback();
     thread.onmessage=thread.onerror=null;
     expiry=setTimeout(()=>{thread.terminate();thread=null;},15000);
     resolve(data);
    };
    thread.onerror=fallback;
    thread.postMessage(job);
   }catch{fallback();}
  });
 }
 // Only one region in flight. Drop queued work if the user has already
 // panned away or reverted to the cylindrical map.
 let queue=Promise.resolve();
 function region(month,x,y,w,h,density,gutter,needed,oil){
  const task=queue.then(()=>{
   if(!needed())return null;
   const width=w*density+2*gutter,height=h*density+2*gutter;
   const step=4*density,cols=Math.ceil(width/step)+1,rows=Math.ceil(height/step)+1;
   const grid=new Float32Array(rows*cols*2);
   let minX=Infinity,maxX=-Infinity,minY=Infinity,maxY=-Infinity;
   for(let j=0,k=0;j<rows;j++)for(let i=0;i<cols;i++){
    const [u,v]=root.GameMapExtent.fromBase([x+(i*step+.5-gutter)/density,y+(j*step+.5-gutter)/density]);
    grid[k++]=u;grid[k++]=v;
    minX=Math.min(u,minX);maxX=Math.max(u,maxX);
    minY=Math.min(v,minY);maxY=Math.max(v,maxY);
   }
   const source=root.GameMapLandscape.surveySource,parts=[],scale=density;
   const left=Math.floor(minX*scale)-2,right=Math.ceil(maxX*scale)+2;
   const top=Math.floor(minY*scale)-2,bottom=Math.ceil(maxY*scale)+2;
   if(oil)parts.push([oil,-312,-300,2184,2100]);
   else if(scale<=3)parts.push([source(month,scale),0,0,1872*scale,1800*scale]);
   else{
    const tw=156*scale,th=150*scale;
    for(let b=Math.floor(top/th);b<Math.ceil(bottom/th);b++)
     for(let a=Math.floor(left/tw);a<Math.ceil(right/tw);a++)
      parts.push([source(month,scale,a,b),a*tw-1,b*th-1,tw+2,th+2]);
   }
   return raster({width,height,step,cols,grid,parts,scale,left,top,right,bottom});
  });
  queue=task.catch(()=>{});
  return task;
 }
 // Retain only the current season's overview and the optional relief.
 let overview,reliefLayer;
 function prepare(month,oil){
  const url=oil||root.GameMapLandscape.surveySource(month,1);
  const recent=oil?reliefLayer:overview;
  if(recent?.url===url)return recent.promise;
  const entry={url};
  entry.promise=region(month,0,0,1352,1024,1,0,()=>true,oil).then(async blob=>{
   const src=URL.createObjectURL(blob),img=new Image();
   img.src=src;
   try{await img.decode();}catch(e){URL.revokeObjectURL(src);throw e;}
   entry.src=src;
   return src;
  }).catch(e=>{entry.url=null;throw e;});
  if(recent)recent.promise.then(src=>URL.revokeObjectURL(src),()=>{});
  if(oil)reliefLayer=entry;else overview=entry;
  return entry.promise;
 }
 function relief(image,url){
  prepare(0,url).then(src=>{if(image.isConnected)image.setAttribute('href',src);}).catch(()=>{});
 }
 function bind(button,month,locked,redraw,t){
  button.onclick=async()=>{
   if(locked()||button.disabled)return;
   const extent=root.GameMapExtent,wide=extent.active;
   if(wide){
    button.disabled=true;button.setAttribute('aria-busy','true');
    try{await prepare(month);}
    catch{button.textContent=t('重試等積圖','正積図を再読込');return;}
    finally{button.disabled=false;button.removeAttribute('aria-busy');}
    if(!button.isConnected||locked())return;
   }
   extent.select(!wide);redraw();
   document.getElementById('map-projection')?.focus({preventScroll:true});
  };
 }
 function paint(svg,layer,scale){
  const month=svg.dataset.mapMonth,base=svg.querySelector(':scope > image[data-atlas]');
  if(!base)return;
  if(!base.dataset.projected){
   base.dataset.projected='loading';
   prepare(month).then(src=>{
    if(!base.isConnected)return;
    base.setAttribute('href',src);base.dataset.projected='ready';
   }).catch(()=>{delete base.dataset.projected;});
  }
  const pixels=scale*(root.devicePixelRatio||1);
  const d=[1,2,4,6,8,12,16].find(n=>pixels<=n*1.15)||16;
  const {x,y,width,height}=svg.viewBox.baseVal;
  const left=Math.max(0,Math.floor(x/104)),right=Math.min(13,Math.ceil((x+width)/104));
  const top=Math.max(0,Math.floor(y/128)),bottom=Math.min(8,Math.ceil((y+height)/128));
  const key=[d,left,right,top,bottom].join(':');
  if(layer.dataset.window===key)return;
  layer.dataset.window=key;
  const want=new Map();
  if(d>1)for(let j=top;j<bottom;j++)for(let i=left;i<right;i++)want.set([d,i,j].join(':'),[i*104,j*128]);
  for(const image of [...layer.children])if(!want.delete(image.dataset.tile))image.remove();
  for(const [id,[u,v]] of want){
   const image=document.createElementNS(svg.namespaceURI,'image');
   image.dataset.tile=id;
   for(const [k,n] of Object.entries({x:u-1/d,y:v-1/d,width:104+2/d,height:128+2/d}))image.setAttribute(k,n);
   layer.append(image);
   const needed=()=>image.isConnected;
   region(month,u,v,104,128,d,1,needed).then(blob=>{
    if(!blob||!needed())return;
    const url=URL.createObjectURL(blob);
    image.onload=image.onerror=e=>{
     URL.revokeObjectURL(url);
     if(e.type==='load')image.dataset.ready='1';
     else{image.remove();delete layer.dataset.window;}
    };
    image.setAttribute('href',url);
   }).catch(()=>{image.remove();delete layer.dataset.window;});
  }
 }
 root.GameLambert={paint,bind,relief};
})(globalThis);
