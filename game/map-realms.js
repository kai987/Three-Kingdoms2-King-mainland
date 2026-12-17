/* Map 2.1. Land catchments are a display convention. No travel or ownership rules. */
'use strict';
(function(root){
 function unpack({width,height,step,runs}){
  const costs=new Uint8Array(width*height);
  let end=0;
  for(const byte of atob(runs)){
   const code=byte.charCodeAt(0),start=end;
   end+=1+(code&63);
   costs.fill(code>>6,start,end);
  }
  if(end!==costs.length)throw Error('Map relief length mismatch');
  return {costs,width,height,step};
 }

 // A coastal icon may sit just outside the shoreline. Snap the seed only,
 // never the drawn castle, its hit target or the endpoints of roads.
 function seed(grid,x,y){
  const {costs,width,height,step}=grid;
  const col=Math.floor(x/step),row=Math.floor(y/step);
  let best=-1,distance=Infinity;
  for(let j=Math.max(0,row-3);j<=Math.min(height-1,row+3);j++){
   for(let i=Math.max(0,col-3);i<=Math.min(width-1,col+3);i++){
    const cell=j*width+i,d=(col-i)**2+(row-j)**2;
    if(costs[cell]&&d<distance){best=cell;distance=d;}
   }
  }
  return best;
 }

 // Multi-source shortest paths. Small integer costs permit distance buckets.
 // Only the active sites seed the map, including neutral and vacant sites.
 function partition(grid,sites){
  const {width,height,costs}=grid;
  const zones=new Uint16Array(costs.length),dist=new Uint32Array(costs.length).fill(0xffffffff);
  const buckets=[[]];
  sites.forEach(([,x,y],i)=>{
   const p=seed(grid,x,y);
   if(p<0||zones[p])throw Error('Ambiguous map seed: '+sites[i][0]);
   zones[p]=i+1;dist[p]=0;buckets[0].push(p);
  });
  function relax(p,q,step){
   if(!costs[q])return;
   const distance=dist[p]+step*(costs[p]+costs[q]);
   if(distance>=dist[q])return;
   dist[q]=distance;zones[q]=zones[p];
   (buckets[distance]??=[]).push(q);
  }
  for(let d=0;d<buckets.length;d++){
   if(!buckets[d])continue;
   for(const p of buckets[d]){
    if(d!==dist[p])continue;
    const x=p%width;
    if(x)relax(p,p-1,5);
    if(x+1<width)relax(p,p+1,5);
    for(const q of [p-width,p+width]){
     if(q<0||q>=height*width)continue;
     relax(p,q,5);
     // Do not connect land masses across diagonal water gaps.
     if(x&&costs[q]&&costs[p-1])relax(p,q-1,7);
     if(x+1<width&&costs[q]&&costs[p+1])relax(p,q+1,7);
    }
   }
  }
  return zones;
 }

 // Record each shared segment once. Opposite windings close the two regions
 // without extending their outlines onto the sea or into holes.
 function trace(grid,zones,count){
  const {width:w,height:h,step}=grid,stride=w+1;
  const sides=Array.from({length:count+1},()=>new Map()),edges=new Map();
  const x=v=>(v%stride)*step,y=v=>Math.floor(v/stride)*step;
  const move=v=>'M'+x(v)+' '+y(v);
  const line=(a,b)=>a%stride===b%stride?'V'+y(b):'H'+x(b);
  function add(id,a,b){
   if(!id)return;
   const links=sides[id];
   if(!links.has(a))links.set(a,[]);
   links.get(a).push(b);
  }
  function segment(a,b,start,end){
   add(a,start,end);add(b,end,start);
   if(!a||!b)return;
   const left=Math.min(a,b),right=Math.max(a,b),key=left*(count+1)+right;
   if(!edges.has(key))edges.set(key,{a:left-1,b:right-1,d:''});
   edges.get(key).d+=move(start)+line(start,end);
  }
  // Sweep along grid lines, combining collinear unit edges of the same pair.
  for(const vertical of [false,true]){
   const length=vertical?h:w,limit=vertical?w:h;
   for(let i=0;i<=limit;i++){
    let a=0,b=0,start=0;
    for(let j=0;j<=length;j++){
     const cell=vertical?j*w+i:i*w+j;
     const left=j<length&&i?zones[cell-(vertical?1:w)]:0;
     const right=j<length&&i<limit?zones[cell]:0;
     if(left===a&&right===b)continue;
     const v=vertical?j*stride+i:i*stride+j;
     if(a!==b)segment(a,b,vertical?start:v,vertical?v:start);
     a=left;b=right;start=v;
    }
   }
  }
  const paths=sides.slice(1).map(links=>{
   let d='';
   while(links.size){
    const first=links.keys().next().value;
    let v=first;
    d+=move(v);
    do{
     const next=links.get(v),to=next.pop();
     if(!next.length)links.delete(v);
     d+=line(v,to);v=to;
    }while(v!==first);
    d+='Z';
   }
   return d;
  });
  return {paths,edges:[...edges.values()]};
 }

 function geography(relief){
  let grid,key,result;
  return (sites,world)=>{
   const signature=JSON.stringify([world.x,world.y,world.width,world.height,sites]);
   if(signature===key)return result;
   grid??=unpack(relief);
   if(world.x||world.y||world.width!==grid.width*grid.step||world.height!==grid.height*grid.step)return null;
   const zones=partition(grid,sites);
   result=trace(grid,zones,sites.length);
   key=signature;
   return result;
  };
 }

 // Share a single headquarters index with the observer ledger. Older saves
 // lack the authoritative facilities table and use its historical fallback.
 function headquarters(game,catalog){
  const seats=new Map(),fixed=catalog.facilities?.headquarters;
  if(fixed){
   for(const [owner,id] of Object.entries(fixed)){
    if(owner!=='neutral'&&game.cities[id]?.owner===owner)seats.set(owner,id);
   }
   return seats;
  }
  for(const f of catalog.factions){
   if(f.id!=='neutral'&&game.cities[f.city]?.owner===f.id)seats.set(f.id,f.city);
  }
  const fallback=new Map(),tiers={giant:2,large:1};
  for(const city of Object.values(game.cities)){
   const {owner,id}=city;
   if(owner==='neutral'||seats.has(owner))continue;
   const leader=game.extension?.leaders?.[owner];
   if(leader!=null&&city.roster?.officer_ids?.includes(leader)){seats.set(owner,id);continue;}
   const rank=tiers[catalog.city_profiles?.[id]?.tier]||0,prev=fallback.get(owner);
   if(!prev||rank>prev.rank||(rank===prev.rank&&id.localeCompare(prev.id)<0))fallback.set(owner,{id,rank});
  }
  for(const [owner,{id}] of fallback)if(!seats.has(owner))seats.set(owner,id);
  return seats;
 }
 function contested(game){
  const targets=new Set();
  for(const m of game.extension?.travel?.marches||[]){
   if(m.kind!=='attack'||m.status==='returning'||m.supply?.retreat_requested)continue;
   if(game.player!=='observer'&&m.owner!==game.player)continue;
   if(game.cities[m.target]&&game.cities[m.target].owner!==m.owner)targets.add(m.target);
  }
  return targets;
 }
 function borders(edges,owners){
  let frontier='',internal='';
  for(const {a,b,d} of edges){
   if(owners[a]===owners[b])continue;
   if(owners[a]==='neutral'||owners[b]==='neutral')frontier+=d;
   else internal+=d;
  }
  return {frontier,internal};
 }

 const colour=(owner,catalog)=> {
  const value=catalog.faction_colors?.[owner]||catalog.map_presentation?.colors?.[owner];
  return owner==='neutral'?'#888d82':/^#[0-9a-f]{6}$/i.test(value)?value:'#ab9883';
 };
 const crown='<path d="M-10-5 -5-1 0-8 5-1 10-5 8 5H-8Z M-8 8H8" fill="#ffda69" stroke="#26160a" stroke-width="3" paint-order="stroke" stroke-linejoin="round"/>';
 const conflict='<circle r="10" fill="#982f20" stroke="#ffdd91" stroke-width="2"/><path d="M-5-5 5 5M5-5-5 5M-6 3-3 6M3 6 6 3" fill="none" stroke="white" stroke-width="2"/>';

 function paintAreas(group,mesh,sites,owners,colours,targets,escape){
  const {frontier,internal}=borders(mesh.edges,owners);
  const patches=[],hatching=[];
  mesh.paths.forEach((path,i)=>{
   const id=escape(sites[i][0]);
   patches.push(`<path data-territory="${id}" data-faction="${escape(owners[i])}" fill="${colours[i]}" d="${path}"/>`);
   if(targets.has(sites[i][0]))hatching.push(`<path data-disputed="${id}" fill="url(#realm-stripes)" d="${path}"/>`);
  });
  group.innerHTML=`<defs><pattern id="realm-stripes" width="12" height="12" patternUnits="userSpaceOnUse" patternTransform="rotate(38)">
    <rect width="5" height="12" fill="#ff4321" fill-opacity=".74"/><path d="M5 0V12" stroke="#ffdf9f" stroke-width="2"/>
   </pattern><path id="realm-border" d="${internal}"/></defs>
   <g class="realm-tints" shape-rendering="crispEdges">${patches.join('')}</g>${hatching.join('')}
   <path class="realm-frontier" d="${frontier}"/>
   <use class="realm-case" href="#realm-border"/><use class="realm-rim" href="#realm-border"/>`;
 }

 function create(relief){
  const geometry=geography(relief);
  let last,layer,marks,mesh,signature,enabled=true;
  function status({game,catalog,revision}){
   if(last?.game!==game||last?.catalog!==catalog||last?.revision!==revision){
    last={game,catalog,revision,seats:headquarters(game,catalog),targets:contested(game)};
   }
   return last;
  }
  function reset(){last=layer=marks=mesh=signature=null;enabled=true;}
  function paint(context){
   const {stage,game,catalog,world,active,position,escape}=context;
   const host=stage.querySelector('#realm-areas'),pins=stage.querySelector('#realm-marks');
   stage.dataset.realms='off';
   if(!host||!pins||!enabled)return;
   const {seats,targets}=status(context);
   const sites=active.map(c=>[c.id,...position(c)]);
   const shape=geometry(sites,world);
   if(!shape)return;
   const owners=sites.map(([id])=>game.cities[id].owner);
   const colours=owners.map(owner=>colour(owner,catalog));
   const key=JSON.stringify([owners,colours,[...seats],[...targets]]);
   if(mesh!==shape||key!==signature){
    // Build detached once. A date/focus-only scene replacement can reattach
    // the groups without parsing every border or projecting any grid cells.
    layer=host.cloneNode(false);marks=pins.cloneNode(false);
    paintAreas(layer,shape,sites,owners,colours,targets,escape);
    marks.innerHTML=sites.map(([id,x,y],i)=>{
     const base=seats.get(owners[i])===id;
     return (base?`<g data-headquarters="${escape(id)}" transform="translate(${x} ${y+3})">${crown}</g>`:'')+
      (targets.has(id)?`<g data-contested="${escape(id)}" transform="translate(${x+16} ${y-7})">${conflict}</g>`:'');
    }).join('');
    mesh=shape;signature=key;
   }
   if(host!==layer)host.replaceWith(layer);
   if(pins!==marks)pins.replaceWith(marks);
   stage.dataset.realms='on';
  }

  function list(context,city,t){
   const {game,catalog,active,owner,escape}=context;
   const {seats,targets}=status(context),groups=new Map();
   for(const {id} of active){
    const key=game.cities[id].owner;
    if(!groups.has(key))groups.set(key,[]);
    groups.get(key).push(id);
   }
   const icon=shape=>`<svg width="20" height="20" viewBox="-12 -12 24 24" aria-hidden="true">${shape}</svg>`;
   const base=t('本據','本拠'),battle=t('爭奪中','争奪中');
   const order=key=>key==='neutral'?2:key===game.player?0:1;
   const sections=[...groups].sort((a,b)=>order(a[0])-order(b[0])||b[1].length-a[1].length).map(([key,ids])=>{
    const neutral=key==='neutral',name=neutral?t('中立與空城','中立・空白地'):owner(ids[0]);
    const rows=ids.map(id=>{
     const hq=seats.get(key)===id,attack=targets.has(id);
     const tags=[hq?base:'',attack?battle:'',neutral?owner(id):''].filter(Boolean).join(' · ');
     return `<button type="button" data-locate="${escape(id)}"${hq?' data-seat':''}${attack?' data-conflict':''}><span>${escape(city(id))}</span><b>${escape(tags)}</b></button>`;
    });
    return `<section><h3><i style="background:${colour(key,catalog)}"></i>${escape(name)} · ${ids.length}</h3>${rows.join('')}</section>`;
   });
   return `<div class="realm-options">
    <div><button type="button" data-realm-toggle aria-pressed="${enabled}">${t('疆域著色','領域表示')}</button>
     <button type="button" data-only="seat" aria-pressed="false">${icon(crown)}${base} ${seats.size}</button>
     <button type="button" data-only="conflict" aria-pressed="false" ${targets.size?'':'disabled'}>${icon(conflict)}${battle} ${targets.size}</button></div>
    <p>${t('疆域依地形與城主推算。實線分隔勢力，虛線接中立地，斜紋標示可見的進攻目標。','地形と所属都市から推定。実線は勢力境界、破線は中立地との境、斜線は確認済みの攻撃目標です。')}</p>
   </div><div class="topic-rows realm-rows">${sections.join('')}</div>`;
  }
  function control(button,modal,context){
   if(button.hasAttribute('data-realm-toggle')){
    enabled=!enabled;
    button.setAttribute('aria-pressed',String(enabled));paint(context);
    return true;
   }
   const filter=button.dataset.only;
   if(!filter)return false;
   const rows=modal.querySelector('.realm-rows');
   rows.dataset.only=rows.dataset.only===filter?'':filter;
   for(const btn of modal.querySelectorAll('button[data-only]'))btn.setAttribute('aria-pressed',String(btn.dataset.only===rows.dataset.only));
   modal.scrollTop=0;
   return true;
  }
  return {status,paint,reset,list,control};
 }
 const api={unpack,seed,partition,trace,geography,headquarters,contested,borders,create};
 if(typeof module==='object'&&module.exports)module.exports=api;
 if(root)root.GameMapRealms=api;
})(typeof window==='object'?window:null);
