/* Map 4.0 opt-in study. Presentation only. One painting in the EQC world;
   roads, port actions and city hit areas still use the live campaign survey. */
'use strict';
(function(root){
 if(!root||new URLSearchParams(root.location.search).get('map4')!=='d22')return;
 const tile={left:1092,top:300,right:1248,bottom:450,width:1279,height:1230};
 const scenario='mainland208-10',ns='http://www.w3.org/2000/svg';
 const inside=(x,y)=>x>=tile.left&&x<tile.right&&y>=tile.top&&y<tile.bottom;
 const target={x:1169,y:378,zoom:22};
 const sessions=new WeakMap();
 let enabled=true,clean=false,cache,failed=false,first=true;
 const stats={decodes:0,paints:0,scenes:0};
 function artwork(){
  if(cache)return cache;
  cache=(async()=>{
   const image=new Image();
   image.src=root.GamePaths?.asset('/assets/map-d22.png')||'/assets/map-d22.png';
   stats.decodes++;
   await image.decode();
   if(image.naturalWidth!==tile.width||image.naturalHeight!==tile.height)throw Error('Unexpected map size');
   const canvas=document.createElement('canvas');
   canvas.width=tile.width;canvas.height=tile.height;
   const ctx=canvas.getContext('2d');
   if(!ctx)throw Error('No Canvas 2D');
   ctx.drawImage(image,0,0);stats.paints++;
   // Feather the outer margin into the unmodified neighbouring tiles.
   ctx.globalCompositeOperation='destination-in';
   for(const horizontal of [true,false]){
    const g=ctx.createLinearGradient(0,0,horizontal?tile.width:0,horizontal?0:tile.height);
    for(const [t,a] of [[0,0],[.014,.5],[.031,1],[.969,1],[.986,.5],[1,0]])g.addColorStop(t,'rgba(0,0,0,'+a+')');
    ctx.fillStyle=g;ctx.fillRect(0,0,tile.width,tile.height);
   }
   return canvas;
  })().catch(()=>{failed=true;return null;});
  return cache;
 }
 function bind(svg,{opening,fullWorld,date,action,focus,refresh}){
  if(!fullWorld||opening!==scenario||date.year!==208||date.month!==10||svg.dataset.projection!=='eqc')return;
  const active=sessions.get(svg);
  if(active)return active;
  const doc=svg.ownerDocument;
  const tag=(name,attrs)=>{const el=doc.createElementNS(ns,name);
   for(const [key,value] of Object.entries(attrs))el.setAttribute(key,value);return el;};
  const {left,top,right,bottom,width,height}=tile;
  const canvasLayer=tag('foreignObject',{id:'map-canvas',width,height,'pointer-events':'none','aria-hidden':'true',
   transform:'translate('+left+' '+top+') scale('+((right-left)/width)+' '+((bottom-top)/height)+')'});
  svg.querySelector('#map-horizon').before(canvasLayer);
  const clip=tag('clipPath',{id:'map-surround'});
  clip.append(tag('path',{'clip-rule':'evenodd',d:'M0 0H1872V1800H0Z M1092 300H1248V450H1092Z'}));
  svg.querySelector('defs').append(clip);
  // Tag once per new scene. Never move a hit target, change a path or
  // rescan the city collection in the drag loop.
  for(const town of svg.querySelectorAll('.city-hit[data-road-town]')){
   const [x,y,cx,cy]=town.dataset.roadTown.split(' ').map(Number);
   if(inside(x,y)){
    town.setAttribute('data-painted-town','');
    if(!inside(cx,cy))town.setAttribute('data-edge-town','');
   }
  }
  stats.scenes++;
  const viewport=doc.createElement('div');
  viewport.className='map-viewport';svg.before(viewport);viewport.append(svg);
  const panel=doc.createElement('div');
  panel.className='map-study';
  function tool(id,label,tip,fn){
   const el=doc.createElement('button');
   el.type='button';el.id=id;el.textContent=label;el.title=tip;el.setAttribute('aria-controls','world-map');
   el.onclick=fn;panel.append(el);return el;
  }
  const mode=tool('map-version','4.0','切換原版與 Canvas',()=>{enabled=!enabled;refresh();});
  tool('map-d22','D2-2','回到燕趙齊魯',()=>focus(target));
  const view=tool('map-art','原畫','暫隱旗幟、城名與勢力色',()=>{clean=!clean;update();});
  if(!action)viewport.after(panel);
  let pending=false,ready=false,state='';
  function update(){
   mode.textContent=failed?'原版':enabled?pending?'載入中':'4.0':'3.26';
   mode.disabled=failed;
   mode.setAttribute('aria-pressed',String(enabled&&!failed));
   view.setAttribute('aria-pressed',String(clean));
   view.disabled=!state;
   svg.toggleAttribute('data-map-art',!!state&&clean&&!action);
  }
  function draw(scale){
   const box=svg.viewBox.baseVal,r=box.x+box.width,b=box.y+box.height;
   const visible=enabled&&!failed&&scale>=1.25&&box.x<right&&r>left&&box.y<bottom&&b>top;
   if(visible&&!ready&&!pending){
    pending=true;update();
    artwork().then(canvas=>{
     if(!svg.isConnected)return;
     pending=false;
     if(canvas){canvasLayer.append(canvas);ready=true;}
     update();refresh();
    });
   }
   const next=visible&&ready?(box.x>=left+5&&r<=right-5&&box.y>=top+5&&b<=bottom-5?'full':'edge'):'';
   if(next!==state){
    state=next;
    if(state)svg.dataset.d22=state;else delete svg.dataset.d22;
    update();
   }
   return state==='full';
  }
  update();
  // Transform the complete rendered scene, including its SVG interaction layer.
  // Rebase when we leave the cached margin, and settle before the next hit test.
  let bounds=null;
  const motion={
   active:()=>!!state,
   rect:()=>bounds,
   move(box,w,h){
    if(!state)return false;
    const anchor=svg.viewBox.baseVal;
    const s=anchor.width/box.width,dx=(anchor.x-box.x)*w/box.width,dy=(anchor.y-box.y)*h/box.height;
    const over=.27*s;
    if(s>1.34||dx>w*over||dy>h*over||dx+w*(s+over)<w||dy+h*(s+over)<h)return false;
    if(state==='full'&&(box.x<left+5||box.y<top+5||box.x+box.width>right-5||box.y+box.height>bottom-5))return false;
    if(!bounds){
     bounds=svg.getBoundingClientRect();
     viewport.classList.add('moving');
    }
    svg.style.transform='translate3d('+dx+'px,'+dy+'px,0) scale('+s+')';
    return true;
   },
   reset(){
    if(!bounds)return;
    bounds=null;
    svg.style.removeProperty('transform');viewport.classList.remove('moving');
   }
  };
  const api={draw,motion,initial:first&&!action?target:null};
  if(!action)first=false;
  sessions.set(svg,api);
  return api;
 }
 root.GameMapCanvas={scenario,bind,stats:()=>({...stats})};
})(typeof window==='object'?window:null);
