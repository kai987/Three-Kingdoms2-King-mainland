/* Near-map paint. All lengths, brush marks and seeds are fixed to the
 * survey, not the camera. No changes to terrain or route registration. */
'use strict';
(function(root){
 const unit=8,size=48,side=unit*size,pad=10,width=side+2*pad;
 const clamp=x=>Math.min(1,Math.max(0,x));
 const range=(p,a,b,fade)=>clamp(1-Math.max(a-p,p-b,0)/fade);
 function weights([x,y]){
  const shore=Math.max(range(x,1080,1145,30)*range(y,568,615,32),
   range(x,1200,1260,30)*range(y,508,562,32));
  const pass=range(x,854,935,33)*range(y,493,622,40);
  const crops=range(x,1042,1135,42)*range(y,440,522,28);
  return [shore,pass,crops];
 }
 // Work from both sides of the *painted* shoreline. A two-pass chamfer
 // gives shallow water, a narrow wet margin and a drier shelf inland.
 function bankDistance(mask,w){
  const d=new Float32Array(mask.length).fill(12);
  for(let row=w;row<d.length-w;row+=w)for(let i=row+1;i<row+w-1;i++){
   if(mask[i]!==mask[i-1]||mask[i]!==mask[i+1]||mask[i]!==mask[i+w]||mask[i]!==mask[i-w])d[i]=0;
   else d[i]=Math.min(d[i-1]+1,d[i-w]+1,d[i-w-1]+1.414,d[i-w+1]+1.414,d[i]);
  }
  for(let row=d.length-2*w;row>0;row-=w)for(let i=row+w-2;i>row;i--)
   d[i]=Math.min(d[i],d[i+1]+1,d[i+w]+1,d[i+w-1]+1.414,d[i+w+1]+1.414);
  return d;
 }
 function noise(x,y){
  let h=Math.imul(x,374761393)+Math.imul(y,668265263);
  h=Math.imul(h^h>>>13,1274126177);
  return ((h^h>>>16)>>>0)/4294967296;
 }
 function paint(ctx,source,road,abutments,left,top,project){
  const originX=left*unit-pad,originY=top*unit-pad;
  const xs=originX-source.x.baseVal.value*unit,ys=originY-source.y.baseVal.value*unit;
  ctx.resetTransform();
  ctx.clearRect(0,0,width,width);
  ctx.drawImage(source,-xs,-ys,source.width.baseVal.value*unit,source.height.baseVal.value*unit);
  const colour=ctx.getImageData(0,0,width,width).data;
  // The source has a one-pixel bleed. Extend the outermost texels
  // across our wider filter margin so a tile edge cannot turn into a bank.
  const x0=Math.max(0,-xs),y0=Math.max(0,-ys);
  const x1=Math.min(width,source.width.baseVal.value*unit-xs);
  const y1=Math.min(width,source.height.baseVal.value*unit-ys);
  const rgb=new Uint32Array(colour.buffer);
  for(let row=y0;row<y1;row++){
   const i=row*width;
   if(x0)rgb.fill(rgb[i+x0],i,i+x0);
   if(x1<width)rgb.fill(rgb[i+x1-1],i+x1,i+width);
  }
  for(let i=0;i<y0;i++)rgb.copyWithin(i*width,y0*width,(y0+1)*width);
  for(let i=y1;i<width;i++)rgb.copyWithin(i*width,(y1-1)*width,y1*width);
  const mask=new Uint8Array(width*width);
  for(let i=0,k=0;i<mask.length;i++,k+=4)
   mask[i]=+(colour[k+2]-colour[k]>31&&colour[k+1]-colour[k]>15);
  const banks=bankDistance(mask,width);
  // Blue shadows in the tree canopy are not shallow water. Require a
  // connected-looking expanse of saturated channel colour nearby.
  const water=new Uint8Array(mask.length);
  for(let i=0;i<mask.length;i++){
   const p=i*4;
   if(mask[i]&&banks[i]>=2&&colour[p+1]-colour[p]>38&&colour[p+2]-colour[p]>50&&colour[p+2]>92)
    water[i]=1;
  }
  const channel=bankDistance(water,width);
  ctx.clearRect(0,0,width,width);
  ctx.setTransform(unit,0,0,unit,-originX,-originY);
  ctx.lineCap='round';
  ctx.lineJoin='round';
  for(const [span,value] of [[3,20],[2.18,48],[1.55,80],[1.10,124],[.78,178],[.53,227],[.34,255]]){
   ctx.strokeStyle='rgb('+value+',0,0)';
   ctx.lineWidth=span;
   ctx.stroke(road);
  }
  ctx.strokeStyle='rgb(0,255,0)';
  ctx.lineWidth=1.14;
  ctx.stroke(abutments);
  ctx.resetTransform();
  const paths=ctx.getImageData(0,0,width,width).data;
  const tile=ctx.createImageData(side,side),pixels=tile.data;
  let visible=0;
  // Interpolate district strength over small blocks. Evaluating the
  // inverse projection for every rock or grain is unnecessary.
  const strength=[];
  for(let y=0;y<=side;y+=16){
   const row=[];
   for(let x=0;x<=side;x+=16)row.push(weights(project([left+x/unit,top+y/unit])));
   strength.push(row);
  }
  for(let y=0,k=0;y<side;y++){
   const Y=y+pad+originY,j=y>>4,t=(y&15)/16;
   let a,b,c,e;
   for(let x=0;x<side;x++,k+=4){
    if(!(x&15)){
     const i=x>>4;
     a=strength[j][i];b=strength[j][i+1];c=strength[j+1][i];e=strength[j+1][i+1];
    }
    const f=(x&15)/16;
    const factor=n=>(1-t)*((1-f)*a[n]+f*b[n])+t*((1-f)*c[n]+f*e[n]);
    const shore=factor(0),pass=factor(1),farm=factor(2);
    const index=(y+pad)*width+x+pad,p=index*4;
    if(x+pad>=x1-1||y+pad>=y1-1)continue;
    const r=colour[p],g=colour[p+1],blue=colour[p+2],wet=mask[index];
    const X=x+pad+originX,v=noise(X,Y),grain=v-.5;
    const patch=noise(X>>2,Y>>1),rough=noise((X+2)>>1,(Y+1)>>1);
    const edge=banks[index],roadside=paths[p]/255,step=paths[p+1]/255;
    // Keep stone faces and woodland separate from sunlit crop parcels.
    const crop=farm*clamp((g-blue-40)/43)*clamp((r-g+12)/25)*clamp((g-68)/51);
    const ridge=pass*clamp((g-24)/55)*clamp((143-blue)/64);
    const riparian=Math.max(shore,.64,.82*pass,.71*farm);
    let red=r,green=g,azure=blue,opacity=0;
    if(!wet&&(crop||ridge)){
     // Local relief from the original fine tile, including the direction
     // of its existing rows, field boundaries and sunlit rock faces.
     const high=g-(colour[p-7]+colour[p+9]+colour[p-8*width+1]+colour[p+8*width+1])*.25;
     const light=Math.min(22,Math.max(-19,high*.44))+grain*13;
     red+=light+crop*16+ridge*3;
     green+=light+crop*8+ridge*5;
     azure+=light*.85-crop*10;
     opacity=Math.max(crop*.66,ridge*.57);
    }
    if(!wet&&roadside>0){
     // Thin out the canopy to either side of a worn centre. Carry the
     // surrounding colour into the grass instead of painting a green
     // outline through dry passes, cropland or desert.
     const canopy=clamp((g-blue-6)/25)*clamp((g-r+17)/28);
     const centre=clamp((roadside-.26)*2.2+(patch-.5)*.24+grain*.14);
     const verge=clamp(roadside*3.3+(rough-.5)*.52);
     const h=grain*32+(patch-.5)*25+(rough-.5)*18;
     const grass=canopy*(.58+noise(X>>3,Y>>3)*.42);
     red=centre*187+(1-centre)*(r*.33+104-grass*68)+h;
     green=centre*148+(1-centre)*(g*.33+85-grass*14)+h;
     azure=centre*91+(1-centre)*(blue*.33+49-grass*27)+h*.69;
     opacity=centre*.94+(1-centre)*verge*(.36+.36*canopy);
    }
    if(edge<8&&channel[index]<9){
     const falloff=clamp(1-(edge+grain*1.6)/7)*clamp((9-channel[index])/3);
     const gleam=(banks[index+width]-banks[index-width]+banks[index+1]-banks[index-1])*8;
     if(wet){
      // Broken, light-catching ripples taper into the darker channel.
      const foam=edge<1.5&&patch>.54&&v>.48;
      const glint=(noise(X>>2,Y)-.5)*36+gleam;
      red=foam?195:46+glint;green=foam?214:140+glint;azure=foam?192:144+glint;
      opacity=riparian*falloff*(foam?.54:.46);
     }else if(roadside<.27){
      // Continuous shifts between silt, sandy shelves, reed beds and
      // exposed rock. Use world coordinates across patch boundaries.
      const reach=Math.sin(X*.025+Math.sin(Y*.037)*1.8)+Math.sin(Y*.049-X*.017);
      const reed=clamp((reach+.24)*1.6+noise(X>>1,Y>>2)-.45)*clamp(edge*.72);
      const sand=clamp(-reach-.28);
      const h=gleam*.7+grain*35+(rough-.5)*38-(edge<.9?31:0);
      red=148+48*sand-63*reed+h;
      green=120+43*sand-12*reed+h;
      azure=82+26*sand-41*reed+h*.8;
      opacity=riparian*falloff*(.47+.45*Math.max(sand,reed))*(1-roadside*3);
     }
    }
    if(!wet&&step>0){
     const h=grain*36+(rough-.5)*30;
     red=173+h;green=139+h;azure=90+h;
     opacity=step*.87;
    }
    if(opacity<=.01)continue;
    pixels[k]=red;pixels[k+1]=green;pixels[k+2]=azure;pixels[k+3]=255*opacity;
    visible++;
   }
  }
  return visible?tile:null;
 }
 // Each scene owns a bounded tile cache. Panning or revisiting a close
 // view reuses the registered roads. Replacing the SVG drops the cache.
 function prepare(svg,trails,spans){
  const doc=svg.ownerDocument;
  if(!doc||!root.Path2D||!spans?.length)return;
  const eqc=svg.dataset.projection==='eqc';
  const project=eqc?p=>p:root.GameMapExtent.fromBase;
  const [w,h]=eqc?[312,300]:[338,256];
  const tiles=new Map();
  const tag=name=>doc.createElementNS(svg.namespaceURI,name);
  let road,abutments,layer,ctx,canvas,pending,frame,visible,currentScale;
  function init(){
   layer=tag('g');
   layer.setAttribute('id','roadside-detail');
   layer.setAttribute('pointer-events','none');
   layer.setAttribute('aria-hidden','true');
   svg.querySelector('#map-detail').after(layer);
   road=new Path2D(trails.join(''));
   abutments=new Path2D();
   for(const span of spans)for(const end of [span[0],span.at(-1)]){
    abutments.moveTo(...end);
    abutments.lineTo(end[0]+.01,end[1]);
   }
   const buffer=doc.createElement('canvas');
   buffer.width=buffer.height=width;
   ctx=buffer.getContext('2d',{willReadFrequently:true});
   canvas=doc.createElement('canvas');
   canvas.width=canvas.height=side;
  }
  function fill(){
   frame=0;
   if(!svg.isConnected||!pending?.size)return;
   const [key,job]=pending.entries().next().value;
   pending.delete(key);
   const {source,x,y}=job;
   if(source.isConnected){
    const data=paint(ctx,source,road,abutments,x,y,project);
    let image=null;
    if(data){
     canvas.getContext('2d').putImageData(data,0,0);
     image=tag('image');
     image.setAttribute('href',canvas.toDataURL());
     for(const [k,v] of Object.entries({x,y,width:size,height:size}))image.setAttribute(k,v);
     image.dataset.patch=key;
     layer.append(image);
    }
    tiles.set(key,image);
    // Keep all on-screen patches even on a wide monitor. Evict only
    // off-screen tiles, in least-recently-used order.
    if(tiles.size>Math.max(32,visible.size)){
     for(const id of tiles.keys())if(!visible.has(id)){tiles.delete(id);break}
    }
   }
   if(pending.size)frame=root.requestAnimationFrame(fill);
   else layer.removeAttribute('data-pending');
  }
  function update(scale){
   currentScale=scale;
   if(scale<=5){
    if(layer){layer.style.display='none';layer.removeAttribute('data-pending')}
    pending=null;
    return;
   }
   if(!layer)init();
   layer.style.display='';
   const box=svg.viewBox.baseVal;
   layer.style.opacity=clamp((scale-5)/1.7);
   visible=new Set();
   pending=new Map();
   for(const source of svg.querySelector('#map-detail').children){
    if(!source.dataset.ready){
     if(!source.dataset.waiting){
      source.dataset.waiting='1';
      source.addEventListener('load',()=>{
       source.dataset.ready='1';
       if(source.isConnected&&layer.style.display!=='none')update(currentScale);
      },{once:true});
     }
     continue;
    }
    const u=source.x.baseVal.value+.125,v=source.y.baseVal.value+.125;
    for(let x=u;x<u+w;x+=size)for(let y=v;y<v+h;y+=size){
     if(x>box.x+box.width||x+size<box.x||y>box.y+box.height||y+size<box.y)continue;
     const key=x+'-'+y;
     visible.add(key);
     if(!tiles.has(key)){pending.set(key,{x,y,source});continue}
     const image=tiles.get(key);
     tiles.delete(key);tiles.set(key,image);
     if(image&&!image.isConnected)layer.append(image);
    }
   }
   for(const image of Array.from(layer.children))if(!visible.has(image.dataset.patch))image.remove();
   if(tiles.size>32){
    for(const key of tiles.keys()){
     if(tiles.size<=32)break;
     if(!visible.has(key))tiles.delete(key);
    }
   }
   if(pending.size){
    layer.setAttribute('data-pending','');
    if(!frame)frame=root.requestAnimationFrame(fill);
   }else layer.removeAttribute('data-pending');
  }
  return update;
 }
 const api={weights,bankDistance,prepare};
 if(typeof module==='object'&&module.exports)module.exports=api;
 root.GameRoadside=api;
})(globalThis);
