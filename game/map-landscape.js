/* Map 2.7. Paint the current snapshot. No simulation, timers or random draws. */
'use strict';
(function(root){
 const seasons=['spring','summer','autumn','winter'];
 const season=month=>Math.floor(((month+9)%12)/3);
 const version=root?.document?.currentScript?.getAttribute('data-seasons');
 const suffix=/^[a-f0-9]{64}$/i.test(version||'')?'?v='+version:'';
 const asset=(file,query=suffix)=>(root?.GamePaths?.asset('/assets/map-'+file)||'/assets/map-'+file)+query;
 const palette={wei:'#2467ac',shu:'#318345',wu:'#c44632',neutral:'#c3b9a0'};
 function pigment(owner,accent){
  if(palette[owner])return palette[owner];
  if(!/^#[0-9a-f]{6}$/i.test(accent))return '#927452';
  // Reserve extremes of the original RGB palette for flags and small marks.
  return '#'+accent.slice(1).match(/../g).map((c,i)=>
   Math.round(parseInt(c,16)*.72+[35,31,25][i]).toString(16).padStart(2,'0')).join('');
 }

 const tiers={normal:['普通城','通常都市'],large:['大城','大都市'],giant:['巨城','巨大都市'],
  outpost:['邊塞據點','辺境拠点'],site:['未築城','未築城']};
 function tier(profile){
  if(profile?.kind==='frontier_outpost')return 'outpost';
  return ['large','giant'].includes(profile?.tier)?profile.tier:'normal';
 }
 function tierName(key,ja){return tiers[key][ja?1:0];}
 function legend(ja){
  return '<div class="fort-key">'+['normal','large','giant','outpost'].map(key=>
   `<span><svg viewBox="-21 -20 42 38" width="66" height="58" aria-hidden="true" focusable="false">
     <use href="#fort-${key}"/></svg>${tierName(key,ja)}</span>`).join('')+'</div>';
 }

 // The dimensions are in world units, independent of the 42-unit hit box.
 // One texture per tier, reused by the map, cover, ledger and legend.
 // A small gate behind its opaque centre keeps the marker legible while loading.
 const towns={normal:[29,19],large:[36,27],giant:[42,31],outpost:[32,23]};
 const fortHash=root?.document?.currentScript?.getAttribute('data-forts');
 const fortSuffix=/^[a-f0-9]{64}$/i.test(fortHash||'')?'?v='+fortHash:'';
 const paintings=Object.entries(towns).map(([key,[w,h]])=>{
  const src=asset('fort-'+key+'.webp',fortSuffix);
  return `<g id="fort-${key}">
   <ellipse cx="0" cy="${h*.21}" rx="${w*.43}" ry="${h*.27}" fill="#35230f" opacity=".44"/>
   <path d="M-6 4V-1L0-4 6-1V4L1 5V2H-1V5Z" fill="#e6bd77" stroke="#432a18" stroke-width=".8"/>
   <image class="fort-art" x="${-w/2}" y="${1-h/2}" width="${w}" height="${h}" href="${src}"/>
  </g>`;
 }).join('');
 const castles=`${paintings}
 <g id="castle-outline-pixels" shape-rendering="geometricPrecision">
  <path d="M7-4V-17" stroke="#40271a" stroke-width="1.35"/>
  <path d="M7-4V-17" stroke="#ffe0a2" stroke-width=".7"/>
  <circle cx="7" cy="-17.2" r=".78" fill="#ffdf8d"/>
  <path d="M7.3-16Q11-17 13-14L16-13 14-11 15-8Q11-10 7.3-9Z" stroke="#d6b76f" stroke-width=".55"/>
 </g>
 <g id="castle-fill-pixels" shape-rendering="geometricPrecision">
  <path d="M8-15.3Q10.5-16 12.5-13.6L15-13 13-11.3 14-9Q11.1-10.6 8-9.9Z"/>
  <path d="M8-15.3Q10.5-16 12.5-13.6L15-13 13-11.3 14-9Q11.1-10.6 8-9.9Z" fill="currentColor" fill-opacity=".8"/>
  <path d="M8-15.3Q10.5-16 12.5-13.6L15-13 12-13Q10.2-15 8-14Z" fill="#ffdf9c" fill-opacity=".47"/>
  <path d="M8-11.4Q10-12 12-10.8L14-9Q11.1-10.6 8-9.9Z" fill="#311e16" fill-opacity=".47"/>
  <path d="M10.4-14.5L12-12.5 10.4-10.9 8.9-12.9Z" fill="#fff0ad" stroke="#6b4622" stroke-width=".3"/>
 </g>`;

 // Only observed effects are mapped. A risk, a past receipt and a future
 // weather forecast do not count as an occurrence. Use one index per draw.
 const episodes={sanfu:'drought',swarm:'locust',famine:'blight',jianan:'illness',luoyang:'illness',chibi:'illness'};
 const causes={shaking:'quake',aftershock:'quake',liquefaction:'quake',debris:'slide',
   spread:'fire',outburst:'flood',backwater:'flood',breach:'flood'};
 const ink={
  quake:['#452814','M-38-23l14 6 2 7 11 1 6 9 13 4 7 9 15 4 7 8M15 13l-1 9 7 7M-22-10l-9 3-7-2'],
  slide:['#734526','M-36-9l18-13 14 11M9 10l8-6 12 5 6 8M16 21l7-4 6 4'],
  drought:['#d29232','M-36 6l10 4 4 11 10-2 8 8M-26 10l3-13-7-7 5-11M15-18l2 14 13 5 8-7M30 1l-5 10 4 8'],
  flood:['#138ec0','M-41 4q5-4 10 0t10 0M-31 15q6-5 12 0t12 0M8 19q5-4 10 0t10 0M17-8q6-4 12 0t12 0'],
  fire:['#f46619','M-27 10q-9-6-3-16 0 6 4 5-3-5 4-14-1 7 4 11Q-14 9-27 10M20 4q-6-4 1-13 0 5 3 5l2-6q7 13-6 14'],
  illness:['#85649e','M-40 2q6-6 15-4t12-3M-27 14q6-5 14-3M9 17q6-5 18-3M18-8q6-5 17-4'],
  dust:['#ca8f41','M-45 1q13-5 26-3M-35 11q12-6 22-4M5 18l22-5q12-4 4-8M15-4l25-7'],
  typhoon:['#5d98b0','M-27 15C-59-2-5-31 24-15M-16 19C16 32 59 5 28-13'],
  locust:['#a48b27','M-37-9l5 2 4-3M-27 2l4 2 5-4M-24 13l4 2 4-3M18-6l5 2 4-4M26 8l4 3 4-4M10 19l4 2 5-4'],
  cold:['#8bbdde','M-43 0l17-6q9-5 1-8M12 14l22-6q8-3 2-7'],
  hail:['#b5d6d7','M-33 1l4-6M-24 9l4-7M-15 17l4-5M18-4l5-8M21 9l5-8M29 13l3-6'],
  snow:['#f2faff','M-36-4h4m-2-2v4M-26 12h6m-3-3v6M11 16h6m-3-3v6M21-7h6m-3-3v6M30 6h5m-2-3v6'],
  frost:['#bdd9ed','M-28 9l8-14m-10 4 12 6m35 8 9-16m-12 2 14 9'],
  blight:['#9e6728','M-33 0l12 7m-6 2 12 6M11 17l12-4M18-4l14-5']
 };
 const similar={lake:'flood',tsunami:'flood'};
 function project(active,position,weather,reports){
  const joined=new Map((reports||[]).map(row=>[row.id,row]));
  const sites=[];
  for(const city of active){
   const id=city.id,row=joined.get(id),snow=weather?.regions?.[weather.cities?.[id]?.climate_region_id];
   const effects=new Map();
   const add=(kind,value=2)=>{
    kind=causes[kind]||kind;
    if((ink[kind]||similar[kind])&&value>0)effects.set(kind,Math.max(effects.get(kind)||0,Math.min(3,value)));
   };
   const depth=snow?.depth||0,severity=snow?.severity||0;
   if(depth||severity)add('snow',Math.max(severity,Math.min(3,1+2*depth/(snow.depth_limit||30))));
   if(row){
    for(const [kind,n] of Object.entries(row.regional?.hits||{}))add(kind,n);
    for(const cause of row.now?.causes||[])add(cause,row.now.degree||2);
    if(row.chronicle?.active)add(episodes[row.chronicle.episode]);
    if(row.regional?.carry||row.regional?.total_crop===100)add('blight',row.regional.total_crop===100?3:1);
   }
   if(effects.size)sites.push({id,xy:position(city),depth,severity,effects:[...effects]});
  }
  return sites;
 }
 function paint(month,sites,escape){
  const key=seasons[season(month)],used=new Set(),marks=[];
  for(const {id,xy:[x,y],depth,severity,effects} of sites){
   const parts=effects.map(([kind,level],i)=>{
    const type=similar[kind]||kind;used.add(type);
    const scale=(.76+.16*level).toFixed(2);
    return `<use data-impact="${kind}" href="#land-${type}" opacity="${(.5+.16*level).toFixed(2)}" transform="rotate(${i*27}) scale(${scale})"/>`;
   });
   marks.push(`<g data-footprint="${escape(id)}" data-depth="${depth}" data-severity="${severity}" transform="translate(${x} ${y})">${parts.join('')}</g>`);
  }
  const defs=[...used].map(type=>{
   const [tone,d]=ink[type],fire=type==='fire';
   return `<radialGradient id="wash-${type}"><stop stop-color="${tone}"/><stop offset=".53" stop-color="${tone}" stop-opacity=".69"/><stop offset="1" stop-color="${tone}" stop-opacity="0"/></radialGradient>
    <g id="land-${type}"><ellipse rx="53" ry="37" fill="url(#wash-${type})"/>
     <path d="${d}" stroke="${['quake','slide','locust','drought','blight'].includes(type)?'#542e18':fire?'#ffdc74':'#ecfaff'}" stroke-linejoin="round" stroke-linecap="round" stroke-width="1.7" fill="${fire?'#c3320d':'none'}" opacity=".84"/></g>`;
  }).join('');
  return `<g id="map-landscape" data-season="${key}" aria-hidden="true" pointer-events="none">
   <image href="${asset(key+'.webp')}" width="1352" height="1024"/>
   ${marks.length?`<defs>${defs}<mask id="land-stencil" maskUnits="userSpaceOnUse" x="0" y="0" width="1352" height="1024"><image width="1352" height="1024" href="${asset('land.png')}"/></mask></defs>
    <g mask="url(#land-stencil)" class="land-impacts">${marks.join('')}</g>`:''}</g>`;
 }
 const api={season,pigment,project,paint,castles,tier,tierName,legend,seasonName:month=>'春夏秋冬'[season(month)]};
 if(typeof module==='object'&&module.exports)module.exports=api;
 if(root)root.GameMapLandscape=api;
})(typeof window==='object'?window:null);
