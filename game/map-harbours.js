/* Registered shipping and last-mile approaches. The campaign still owns
 * permissions, discoveries, time, cargo, transfers and canal openings. */
'use strict';
(function(root){
 const baseline=root.GameHarbourData;
 if(!baseline)return;
 const pair=p=>p.join(' ');
 // Project once per dated chart. Reverse voyages reuse the exact vertices.
 // No rendered visibility or ownership is stored in this cache.
 function register(base,wide){
  const delta=wide&&base.epoch===20810&&root.GameD22?.enabled?root.GameD22:null;
  const data=delta?delta.register(baseline):baseline;
  const lines=new Map(),roads=new Map();
  const project=wide?p=>p:([x,y])=>root.GameMapExtent.equalArea(72+x/26,50-y/30).map(v=>+v.toFixed(3));
  function road(key){
   const alias=data.roads[key];
   if(typeof alias==='string')key=alias;
   if(roads.has(key))return roads.get(key);
   const rows=data.roads[key];
   if(!rows)return;
   const id=key.split('@')[0],pos=base.position({id});
   const eq=wide?pos:root.GameMapExtent.fromBase(pos);
   const points=rows[eq.join()]??rows[Object.keys(rows).find(k=>{
    const [a,b]=k.split(',').map(Number);
    return Math.hypot(a-eq[0],b-eq[1])<.02;
   })];
   if(!points)return;
   const ps=points.map(project);
   const item={key,id,position:ps.at(-1),start:ps[0],points:ps,d:'M'+ps.map(pair).join('L')};
   roads.set(key,item);
   return item;
  }
  function line(a,b,arriving,to){
   const k=a+':'+b,r=b+':'+a;
   // At Qinghe the legacy city and pier were the same coordinate.
   // Direction must come from the adjoining leg or the preview target.
   if(a===b&&data.approaches[k]){
    const entry=road(data.approaches[k]);
    if(!entry)return;
    if(!lines.has(k))lines.set(k,'M'+entry.points.map(pair).reverse().join('L'));
    return (to?entry.id===to:arriving)?lines.get(k):entry.d;
   }
   if(lines.has(k))return lines.get(k);
   const raw=data.lanes[k]??data.lanes[r];
   const port=data.approaches[k]??data.approaches[r];
   if(!raw&&!port)return;
   const ps=raw?raw.map(project):road(port)?.points;
   if(!ps)return;
   const forward=!!(data.lanes[k]||data.approaches[k]);
   const values=ps.map(pair);
   lines.set(forward?k:r,'M'+values.join('L'));
   lines.set(forward?r:k,'M'+values.reverse().join('L'));
   return lines.get(k);
  }
  function lookup(piece,arriving=false,to){
   const match=/^M([-\d.]+) ([-\d.]+).*[L ]([-\d.]+) ([-\d.]+)$/.exec(piece);
   if(match)return line([+match[1],+match[2]].join(),[+match[3],+match[4]].join(),arriving,to);
  }
  // Leave ordinary road registration together: its fork rules use adjacent
  // strokes. A multimodal itinerary includes its own explicit M for each leg.
  function path(d,to){
   if(!d)return base.path(d,to);
   const parts=d.split(/(?=M)/),found=parts.map((s,i)=>lookup(s,i>0,to));
   if(!found.some(Boolean))return base.path(d,to);
   return parts.map((s,i)=>found[i]??base.path(s,to)).join('');
  }
  return Object.freeze({...base,path,harbourRoad:road,delta,
   seaPath(d,seen){
    const full=lookup(d);
    if(!full)return base.seaPath(d,seen);
    return seen?base.uniqueSegments(full,seen,'coast:'):full;
   },
   wharf(n){
    const entry=road(n.anchor+'@'+n.position);
    return entry?{...n,position:entry.position,berth:entry.position,harbour:entry.key}:base.wharf(n);
   }
  });
 }
 // One stamp per real landing, even when several itineraries use it.
 function scene(chart,paintRoad){
  const entries=new Map();
  function approach(route,i){
   const ps=route.draw[i].points;
   const entry=chart.harbourRoad((i?route.to:route.from)+'@'+(i?ps[0]:ps.at(-1)));
   if(!entry)return null;
   if(entries.has(entry.key))return '';
   const mode=route.draw[i?i-1:1].mode;
   entries.set(entry.key,{...entry,mode});
   const d=paintRoad(entry.d);
   if(!d)return '';
   return '<g data-access-road="'+route.from+'-'+route.to+'-'+i+'" data-harbour-road="'+entry.key+'"><path class="road-underlay" d="'+d+'"/><path class="road-line" d="'+d+'"/></g>';
  }
  function icons(){
   return '<g id="harbours" pointer-events="none" aria-hidden="true">'+symbols+[...entries.values()].map(({key,position,start,mode})=>{
    const [x,y]=position,sea=mode==='sea';
    const space=Math.hypot(x-start[0],y-start[1]);
    const width=(sea?9.6:6.4)*Math.max(.56,Math.min(1,space/8));
    const flip=start[0]<x?1:-1;
    return `<use data-port-kind="${mode}" data-landing="${key}" href="#quay-${mode}" transform="translate(${x} ${y}) scale(${width*flip/100} ${width/100})"/>`;
   }).join('')+'</g>';
  }
  return {approach,icons,entries};
 }
 // Isometric tiled roofs, timber piles, stone abutment and a low cargo skiff.
 const symbols=`<defs>
 <linearGradient id="quay-tile" x2="0" y2="1"><stop stop-color="#b2ad8a"/><stop offset=".24" stop-color="#777960"/><stop offset="1" stop-color="#353c37"/></linearGradient>
 <linearGradient id="quay-oak" x2=".2" y2="1"><stop stop-color="#f3d190"/><stop offset="1" stop-color="#946033"/></linearGradient>
 <pattern id="quay-plank" width="5" height="6" patternUnits="userSpaceOnUse" patternTransform="skewY(19)"><rect width="5" height="6" fill="#c68d54"/><path d="M.5 0V6" stroke="#69401e" stroke-width="1"/><path d="M2 0V6" stroke="#efc07c" stroke-width=".85"/></pattern>
 <g id="pier-post" stroke="#412b18" stroke-width="1.2"><path d="M-2 0v12l2 1 2-1V0" fill="#875534"/><ellipse rx="2.3" ry="1.5" fill="#f1c985"/></g>
 <g id="quay-hall" stroke="#492e1c" stroke-linejoin="round" stroke-width="1.2">
 <path d="M-20-16L9-10 20-15V-1L9 5-20-2Z" fill="#af6534"/>
 <path d="M-19-14L8-8V3L-19-3Z" fill="#edd194"/>
 <path d="M-14-11L-6-9V0L-14-2ZM-2-8L4-7V2L-2 1Z" fill="#54351b"/>
 <path d="M-20-15V-2M8-11V4M18-15V-1" stroke="#934025" stroke-width="2.5"/>
 <path d="M-24-16Q-16-17-8-30L13-25Q17-19 25-18L10-10Z" fill="url(#quay-tile)"/>
 <path d="M13-25L10-10 25-18Q18-18 13-25Z" fill="#595641"/>
 <path d="M-19-16L-7-28M-14-15L-4-27M-9-14L-1-26M-4-13L2-25M1-12L6-25M6-12L10-24" stroke="#ccc3a1" stroke-width=".9" opacity=".72"/>
 <path d="M-11-32Q-7-29 0-28L11-26 15-28M-25-18L-21-15 9-9 25-17" fill="none" stroke="#d49c57" stroke-width="2"/>
 </g>
 <g id="quay-base">
 <ellipse cx="2" cy="11" rx="45" ry="12" fill="#11281d" opacity=".46"/>
 <path d="M-45 8L3 24 47 9V3L-45 1Z" fill="#684224" stroke="#48391e" stroke-width="2"/>
 <path d="M-46 1L-10-15 47 3 4 19Z" fill="url(#quay-plank)" stroke="#593921" stroke-width="2"/>
 <path d="M-45 3L4 19 47 3" stroke="#f4cc86" stroke-width="2.4" fill="none"/>
 <use href="#pier-post" x="-42" y="0"/><use href="#pier-post" x="-21" y="7"/><use href="#pier-post" x="4" y="14"/><use href="#pier-post" x="25" y="7"/><use href="#pier-post" x="45" y="0"/>
 <path d="M-36 0L-9-11 10-2-14 8Z" fill="#6a4629"/>
 <path d="M3 28q13 2 25-6m-61-7 15 5" stroke="#b6dbcc" stroke-width="1.4" fill="none"/>
 </g>
 <g id="quay-skiff" stroke="#42291c" stroke-width="1.6"><path d="M0 0Q3 10 11 10L31 2 38-8 25-3 8 1Z" fill="url(#quay-oak)"/><path d="M4 3L30-4 20-6 0 0Z" fill="#6a4326"/><path d="M12 2l10-4" stroke="#dbb46c" stroke-width="3"/></g>
 <g id="quay-river"><use href="#quay-base"/><use href="#quay-hall" x="-13" y="-3"/>
 <path d="M14 0V-26" stroke="#462a14" stroke-width="2.5"/><path d="M14-25l15 3-6 4 5 4-14-2Z" fill="#e1b659" stroke="#5e3516"/>
 <use href="#quay-skiff" x="12" y="16"/></g>
 <g id="quay-sea"><use href="#quay-base"/><use href="#quay-hall" transform="translate(-13,-7) scale(1.18)"/>
 <use href="#quay-hall" transform="translate(17,0) scale(.84)"/>
 <path d="M9-21V-53" stroke="#432f1a" stroke-width="2.4"/><path d="M9-51q10 4 24 0l-7 7 6 5q-14 4-23 0Z" fill="#bd4627" stroke="#602817"/><path d="M11-49l13 1" stroke="#f7ca77" stroke-width="1.7"/>
 <use href="#quay-skiff" x="12" y="16"/><path d="M30 12V-20" stroke="#573415" stroke-width="1.8"/>
 <path d="M31-18Q43-10 43 3L31 7Z" fill="url(#quay-oak)" stroke="#583218"/><path d="M31-10l7-2m-7 7 10-3m-10 9 11-4" stroke="#855129" fill="none"/>
 </g></defs>`;
 root.GameHarbours=Object.freeze({register,scene,symbols});
})(globalThis);
