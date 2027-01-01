/* A presentation-only camera. Zoom is relative to a full, fitted map. */
'use strict';
(function(root){
 const MIN_ZOOM=1,MAX_ZOOM=4,DRAG_THRESHOLD=6;
 const finite=(value,fallback)=>Number.isFinite(value)?value:fallback;
 const clamp=(value,min,max)=>Math.max(min,Math.min(max,value));
 class Camera{
  constructor(world,width,height,initial={}){
   if(!world||!(world.width>0)||!(world.height>0)||![world.x??0,world.y??0,world.width,world.height].every(Number.isFinite))throw new TypeError('Invalid map bounds');
   initial=initial??{};
   this.world={x:world.x??0,y:world.y??0,width:world.width,height:world.height};
   this.x=finite(initial.x,this.world.x+world.width/2);this.y=finite(initial.y,this.world.y+world.height/2);
   this.filling=!!initial.filling;
   this.maxZoom=Math.max(MIN_ZOOM,finite(world.maxZoom,MAX_ZOOM));
   this.zoom=clamp(finite(initial.zoom,1),MIN_ZOOM,this.maxZoom);this.resize(width,height);
  }
  resize(width,height){
   this.viewportWidth=Math.max(1,finite(width,1));this.viewportHeight=Math.max(1,finite(height,1));
   const aspect=this.viewportWidth/this.viewportHeight;
   this.fitWidth=Math.max(this.world.width,this.world.height*aspect);this.fitHeight=this.fitWidth/aspect;
   return this.filling?this.fill():this.constrain();
  }
  constrain(){
   const w=this.fitWidth/this.zoom,h=this.fitHeight/this.zoom,b=this.world;
   this.x=w>=b.width?b.x+b.width/2:clamp(this.x,b.x+w/2,b.x+b.width-w/2);
   this.y=h>=b.height?b.y+b.height/2:clamp(this.y,b.y+h/2,b.y+b.height-h/2);
   return this;
  }
  snapshot(){return {x:this.x,y:this.y,zoom:this.zoom,...(this.filling?{filling:true}:{})};}
  box(){return {x:this.x-this.fitWidth/this.zoom/2,y:this.y-this.fitHeight/this.zoom/2,width:this.fitWidth/this.zoom,height:this.fitHeight/this.zoom};}
  point(u=.5,v=.5){const b=this.box();return {x:b.x+u*b.width,y:b.y+v*b.height};}
  zoomAt(zoom,u=.5,v=.5,anchor=this.point(u,v)){
   this.filling=false;this.zoom=clamp(finite(zoom,this.zoom),MIN_ZOOM,this.maxZoom);
   this.x=anchor.x-(u-.5)*this.fitWidth/this.zoom;this.y=anchor.y-(v-.5)*this.fitHeight/this.zoom;
   return this.constrain();
  }
  panPixels(dx,dy){
   this.x-=finite(dx,0)*this.fitWidth/this.zoom/this.viewportWidth;
   this.y-=finite(dy,0)*this.fitHeight/this.zoom/this.viewportHeight;
   return this.constrain();
  }
  focus(x,y,zoom=3){this.filling=false;this.x=finite(x,this.x);this.y=finite(y,this.y);this.zoom=clamp(finite(zoom,this.zoom),MIN_ZOOM,this.maxZoom);return this.constrain();}
  fill(x=this.x,y=this.y){
   // Track rotation and the delayed native fullscreen resize until the
   // user requests a different zoom or a specific destination.
   this.focus(x,y,Math.max(this.fitWidth/this.world.width,this.fitHeight/this.world.height));
   this.filling=true;
   return this;
  }
  reset(){return this.focus(this.world.x+this.world.width/2,this.world.y+this.world.height/2,1);}
 }
 function sceneMotion(svg,viewport,active,within=()=>true,surface=svg){
  // Transform the complete rendered scene, including its SVG interaction layer.
  // Rebase when we leave the cached margin, and settle before the next hit test.
  let bounds=null,anchor,transform,scrolling=false;
  function endScroll(){
   if(!scrolling)return;
   viewport.scrollTo({left:0,top:0,behavior:'instant'});
   viewport.removeAttribute('data-scroll-drag');
   scrolling=false;
  }
  return {
   active,
   rect:()=>bounds,
   move(box,w,h){
    if(!within(box))return false;
    if(!bounds){
     const {x,y,width}=svg.viewBox.baseVal;
     anchor={x,y,width};
    }
    const s=anchor.width/box.width,dx=(anchor.x-box.x)*w/box.width,dy=(anchor.y-box.y)*h/box.height;
    const over=(svg.dataset.gpu ? .46 : .27)*s;
    const vertical=.27*s;
    if(s>1.34||dx>w*over||dy>h*vertical||dx+w*(s+over)<w||dy+h*(s+vertical)<h)return false;
    if(!bounds){
     bounds=svg.getBoundingClientRect();
     if(!svg.dataset.gpu)viewport.classList.add('moving');
    }
    // Moving the transform on every frame makes Blink re-layerize the
    // foreignObject canvases. At a fixed zoom, translate once to make room
    // in both directions, then scroll the clipped viewport over that plate.
    // The logical camera stays unrounded and is committed on pointer-up.
    if(surface!==svg&&svg.dataset.gpu&&active()&&Math.abs(s-1)<1e-6&&viewport.scrollTo){
     const x=Math.ceil(w*.5),y=Math.ceil(h*.32);
     if(!scrolling){
      viewport.setAttribute('data-scroll-drag','');
      surface.style.transform=transform='translate3d('+x+'px,'+y+'px,0)';
      scrolling=true;
     }
     viewport.scrollTo({left:x-dx,top:y-dy,behavior:'instant'});
     return true;
    }
    endScroll();
    const next='translate3d('+dx+'px,'+dy+'px,0) scale('+s+')';
    if(transform!==next)surface.style.transform=transform=next;
    return true;
   },
   reset(){
    if(!bounds)return;
    endScroll();
    bounds=null;transform=null;
    surface.style.removeProperty('transform');viewport.classList.remove('moving');
   }
  };
 }
 function attach(svg,{world,initial,onChange=()=>{},motion}){
  // The main SVG has a composited drag and a frame-batched viewBox for
  // zoom. Custom layers keep their own active/fallback contract.
  let batchZoom=false;
  if(!motion&&svg.id==='world-map'&&svg.parentElement?.classList.contains('map-frame')&&
     svg.ownerDocument.defaultView.requestAnimationFrame){
   batchZoom=true;
   const viewport=svg.ownerDocument.createElement('div');
   viewport.className='map-viewport';
   svg.before(viewport);viewport.append(svg);
   let surface=svg;
   if(root?.GameMapLayers&&svg.dataset.gis){
    // Move a single compositor surface. Transforming the SVG root directly
    // also re-evaluates non-scaling strokes on every pointer movement.
    surface=svg.ownerDocument.createElement('div');
    surface.className='map-pan';svg.before(surface);surface.append(svg);
   }
   motion=sceneMotion(svg,viewport,()=>pointers.size===1&&gestured&&!pinch,box=>layers?.covers(box)??true,surface);
  }
  const win=svg.ownerDocument.defaultView,rect=()=>motion?.rect()||svg.getBoundingClientRect();let size=rect();
  const camera=new Camera(world,size.width,size.height,initial),pointers=new Map(),listeners=[];
  let destroyed=false,pinch=null,gestured=false,suppressUntil=0,touchedDistrict,touchedRealm;
  const now=()=>win.performance.now();
  // A burst may contain several wheel or pinch updates before the next
  // frame. The first sample reads layout. Keep every subsequent world
  // delta, refreshing bounds at the next frame or camera reset.
  let frameBounds=null;
  const inputRect=()=>batchZoom?(frameBounds??=rect()):rect();
  const layers=batchZoom?root?.GameMapLayers?.mount(svg,()=>{
   if(!destroyed&&lastScale)root.GameMapLandscape?.detail(svg,lastScale);
  }):null;
  let lastBox,lastZoom,lastScale,lastDensity;
  function paint(){
   if(destroyed)return;
   cancelFrame();
   const b=camera.box(),scale=camera.viewportWidth/b.width;
   const box=b.x+' '+b.y+' '+b.width+' '+b.height,zoom=String(camera.zoom);
   if(box!==lastBox)svg.setAttribute('viewBox',box);
   if(zoom!==lastZoom)svg.dataset.zoom=zoom;
   // A button or a restored camera can change UI selection even at exactly
   // the same position. Only the map raster depends solely on these inputs.
   onChange(camera.snapshot(),scale);
   if(box!==lastBox||scale!==lastScale||lastDensity!==win.devicePixelRatio)
    layers?.change(b,scale);
   lastBox=box;lastZoom=zoom;lastScale=scale;lastDensity=win.devicePixelRatio;
  }
  // Accumulate every input delta in world space. Commit only the last
  // camera of a frame while the scene is moving. Commands, resize
  // and the end of a drag always expose the final camera synchronously.
  let wheelHeld=false,frame=null,settle=null,lastWheelFrame=-Infinity,wheelEvents=0;
  function cancelFrame(){
   if(frame!==null){win.cancelAnimationFrame(frame);frame=null;}
   if(settle!==null){win.clearTimeout(settle);settle=null;}
   frameBounds=null;wheelEvents=0;motion?.reset();
   if(wheelHeld){wheelHeld=false;if(!held)layers?.hold(false);}
  }
  function requestPaint(){
   if(!win.requestAnimationFrame||(!batchZoom&&!motion?.active())){paint();return;}
   if(settle!==null){win.clearTimeout(settle);settle=null;}
   if(batchZoom&&!pointers.size)wheelEvents++;
   if(frame===null)frame=win.requestAnimationFrame(()=>{
    frame=null;frameBounds=null;
    // Reuse the last complete frame from the first wheel tick. Commit
    // coalesced jumps immediately unless a gesture is already in progress.
    const wheel=batchZoom&&!pointers.size;
    const preview=svg.dataset.gpu&&(pinch||wheel&&(wheelEvents===1||now()-lastWheelFrame<90));
    wheelEvents=0;lastWheelFrame=wheel?now():-Infinity;
    if(!(motion.active()||preview)||!motion.move(camera.box(),camera.viewportWidth,camera.viewportHeight))paint();
    else if(!pointers.size){
     if(!wheelHeld&&layers){wheelHeld=true;layers.hold(true);}
     settle=win.setTimeout(paint,batchZoom?24:125);
    }
   });
  }
  function local(point,r=rect()){return {x:(point.x-r.left)/Math.max(1,r.width),y:(point.y-r.top)/Math.max(1,r.height)};}
  function capture(id){try{svg.setPointerCapture(id);}catch{}}
  function release(id){try{if(svg.hasPointerCapture(id))svg.releasePointerCapture(id);}catch{}}
  // Changing inherited style on the SVG invalidates thousands of
  // descendants on the first drag frame. GPU pans only move the wrapper.
  let held=false;
  function beginDrag(){
   gestured=true;
   if(held)return;
   if(svg.dataset.gpu&&layers){layers.hold(true);held=true;}
   else svg.classList.add('dragging');
  }
  function endDrag(){
   if(held){layers.hold(false);held=false;}
   else svg.classList.remove('dragging');
  }
  function startPinch(){
   const [a,b]=[...pointers.values()],center={x:(a.current.x+b.current.x)/2,y:(a.current.y+b.current.y)/2},p=local(center);
   pinch={distance:Math.max(1,Math.hypot(a.current.x-b.current.x,a.current.y-b.current.y)),zoom:camera.zoom,anchor:camera.point(p.x,p.y)};
   beginDrag();for(const id of pointers.keys())capture(id);
  }
  function down(e){
   if(settle!==null||(frame!==null&&!pointers.size))paint();
   if(e.pointerType!=='touch'&&e.button!==0)return;
   // Mobile browsers can retarget a tap to a nearby nameplate. Preserve
   // the district below the fingertip, but commit only after gesture checks.
   const pick=!pointers.size&&e.pointerType==='touch'&&(actions.realm||svg.hasAttribute?.('data-districts'))?
    svg.ownerDocument.elementFromPoint(e.clientX,e.clientY):null;
   touchedDistrict=pick?.dataset?.districtHit||pick?.dataset?.district;
   touchedRealm=actions.realm&&pick?.closest?.('.selectable-realm')?.dataset;
   if(!pointers.size){gestured=false;suppressUntil=0;}
   const current={x:e.clientX,y:e.clientY};pointers.set(e.pointerId,{origin:current,current,last:current,dragging:false});
   if(pointers.size>=2){startPinch();e.preventDefault();}
  }
  function move(e){
   const p=pointers.get(e.pointerId);if(!p)return;
   p.current={x:e.clientX,y:e.clientY};
   if(pointers.size>=2){
    const[a,b]=[...pointers.values()],center=local({x:(a.current.x+b.current.x)/2,y:(a.current.y+b.current.y)/2},inputRect());
    const distance=Math.max(1,Math.hypot(a.current.x-b.current.x,a.current.y-b.current.y));
    camera.zoomAt(pinch.zoom*distance/pinch.distance,center.x,center.y,pinch.anchor);e.preventDefault();requestPaint();return;
   }
   if(!p.dragging&&Math.hypot(p.current.x-p.origin.x,p.current.y-p.origin.y)<DRAG_THRESHOLD)return;
   if(!p.dragging){
    p.dragging=true;capture(e.pointerId);beginDrag();
   }
   e.preventDefault();
   camera.panPixels(p.current.x-p.last.x,p.current.y-p.last.y);p.last=p.current;requestPaint();
  }
  function finish(e){
   // Transferring implicit touch capture from a child to the SVG bubbles
   // a loss from that child. The pointer is still dragging on the map.
   if(e.type==='lostpointercapture'&&e.target!==svg)return;
   if(!pointers.has(e.pointerId))return;
   if(frame!==null||motion?.rect())paint();
   pointers.delete(e.pointerId);release(e.pointerId);pinch=null;
   if(pointers.size>=2)startPinch();
   else if(pointers.size===1){const p=[...pointers.values()][0];p.origin=p.last=p.current;p.dragging=gestured;}
   else{endDrag();if(gestured)suppressUntil=now()+700;}
  }
  function shouldSuppressClick(e){return e.detail!==0&&(gestured&&pointers.size>0||now()<suppressUntil);}
  const actions={};
  function click(e){
   if(shouldSuppressClick(e)){e.preventDefault();e.stopImmediatePropagation();return;}
   if(e.detail&&e.pointerType==='touch'){
    const id=touchedDistrict,realm=touchedRealm;
    touchedDistrict=touchedRealm=null;
    if(realm&&actions.realm){
     e.preventDefault();e.stopImmediatePropagation();
     actions.realm(realm.realmHit||realm.territory,realm.realmTitle);
     return;
    }
    if(id&&actions.district&&svg.hasAttribute('data-districts')){
     e.preventDefault();e.stopImmediatePropagation();actions.district(id);
    }else actions.tap?.(e);
   }
  }
  function zoomBy(factor,clientX,clientY,defer=false,bounds){
   if(!(factor>0)||!Number.isFinite(factor))return;
   const p=Number.isFinite(clientX)&&Number.isFinite(clientY)?local({x:clientX,y:clientY},bounds):{x:.5,y:.5};
   camera.zoomAt(camera.zoom*factor,p.x,p.y);if(defer)requestPaint();else paint();
  }
  function wheel(e){
   e.preventDefault();const r=inputRect(),delta=e.deltaY*(e.deltaMode===1?16:e.deltaMode===2?r.height:1);
   zoomBy(Math.exp(-clamp(delta,-240,240)*.0025),e.clientX,e.clientY,true,r);
  }
  function resizeCamera(){
   frameBounds=null;
   const moving=!!motion?.rect();
   if(moving)cancelFrame();
   const r=rect();
   if(r.width===size.width&&r.height===size.height)return moving||lastDensity!==win.devicePixelRatio;
   size=r;camera.resize(r.width,r.height);
   if(pointers.size>=2)startPinch();
   return true;
  }
  function resize(){if(resizeCamera())paint();}
  function listen(target,name,fn,options){target.addEventListener(name,fn,options);listeners.push(()=>target.removeEventListener(name,fn,options));}
  listen(svg,'pointerdown',down);listen(win,'pointermove',move,{passive:false});listen(win,'pointerup',finish);listen(win,'pointercancel',finish);listen(svg,'lostpointercapture',finish);
  listen(svg,'wheel',wheel,{passive:false});listen(svg,'click',click,true);
  const observer=typeof win.ResizeObserver==='function'?new win.ResizeObserver(resize):null;
  if(observer)observer.observe(svg);
  // A DPR change can leave the CSS viewport untouched (e.g. moving
  // the same window between two monitors).
  listen(win,'resize',resize);
  let media;
  function watchDensity(){
   media?.removeEventListener?.('change',densityChanged);
   media=win.matchMedia?.('(resolution: '+win.devicePixelRatio+'dppx)');
   media?.addEventListener?.('change',densityChanged);
  }
  function densityChanged(){if(!destroyed){watchDensity();resize();}}
  watchDensity();
  listeners.push(()=>media?.removeEventListener?.('change',densityChanged));
  paint();
  return {
   actions,snapshot:()=>camera.snapshot(),zoomBy,shouldSuppressClick,resize,
   fill(x,y){resizeCamera();camera.fill(x,y);paint();},
   focus(x,y,zoom=3){camera.focus(x,y,zoom);paint();},reset(){camera.reset();paint();},
   destroy(){destroyed=true;layers?.destroy();cancelFrame();for(const remove of listeners)remove();observer?.disconnect();for(const id of pointers.keys())release(id);pointers.clear();svg.classList.remove('dragging');}
  };
 }
 // Work in screen pixels. A hit box growing in world units would swallow
 // adjacent targets, especially in the central plains at overview zoom.
 function nearCities(points,x,y,scale,radius=19){
  return points.map(([id,cx,cy])=>({id,distance:Math.hypot(cx-x,cy-y)*scale}))
   .filter(p=>p.distance<=radius).sort((a,b)=>a.distance-b.distance).map(p=>p.id);
 }
 function bindPicker(nav,svg,points,choose,normalize,aliases=()=>new Map()){
  const doc=svg.ownerDocument,byId=id=>doc.getElementById(id);
  const picker=byId('map-picker'),query=byId('map-query'),list=byId('map-matches');
  const open=ids=>{
   const options=Array.from(byId('city-jump').options);
   const byValue=new Map(options.map(o=>[o.value,o])),extra=aliases();
   const rows=(ids?ids.map(id=>byValue.get(id)):options).filter(Boolean)
    .map(o=>({id:o.value,name:o.textContent,key:normalize(o.textContent+'|'+(extra.get(o.value)||'')),disabled:o.disabled}));
   const show=()=>{
    const key=normalize(query.value);
    const matches=rows.filter(row=>row.key.includes(key));
    list.replaceChildren(...matches.map(row=>{
     const button=doc.createElement('button');
     button.type='button';button.textContent=row.name;button.disabled=row.disabled;
     button.onclick=()=>{picker.close();choose(row.id,!!ids);};
     return button;
    }));
    list.scrollTop=0;byId('map-empty').hidden=!!matches.length;
   };
   byId('map-search-title').hidden=!!ids;byId('map-near-title').hidden=!ids;
   query.hidden=!!ids;query.value='';query.oninput=show;
   query.onkeydown=e=>{
    if(!e.isComposing&&e.key==='Enter'){e.preventDefault();list.querySelector('button:enabled')?.click();}
   };
   show();picker.showModal();
   (ids?list.querySelector('button:enabled'):query)?.focus();
  };
  picker.onkeydown=e=>{
   if(e.key==='Escape'&&!e.isComposing){
    e.preventDefault();e.stopPropagation();picker.close();
   }
  };
  byId('map-find').onclick=()=>open(null);
  byId('map-picker-close').onclick=()=>picker.close();
  nav.actions.tap=e=>{
   // The district itself is an exact touch target, even at overview zoom.
   if(svg.hasAttribute?.('data-districts'))return;
   if(e.target.closest('.selectable-realm,[data-map-wharf],[data-city-label],[data-road-sign],[data-disaster-city],[data-field-unit]'))return;
   const rect=svg.getBoundingClientRect(),box=svg.viewBox.baseVal;
   const scale=rect.width/box.width;
   if(scale*42>=38)return;
   const ids=nearCities(points,box.x+(e.clientX-rect.left)/scale,box.y+(e.clientY-rect.top)/scale,scale);
   if(!ids.length)return;
   e.stopImmediatePropagation();e.preventDefault();
   if(ids.length===1)choose(ids[0],true);else open(ids);
  };
 }
 const api={MIN_ZOOM,MAX_ZOOM,Camera,attach,sceneMotion,nearCities,bindPicker};
 if(typeof module==='object'&&module.exports)module.exports=api;
 if(root)root.MapNavigation=api;
})(typeof window==='object'?window:null);
