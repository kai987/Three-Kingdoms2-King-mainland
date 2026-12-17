/* Map 2.6. Paint the current snapshot. No simulation, timers or random draws. */
'use strict';
(function(root){
 const seasons=['spring','summer','autumn','winter'];
 const season=month=>Math.floor(((month+9)%12)/3);
 const version=root?.document?.currentScript?.getAttribute('data-seasons');
 const suffix=/^[a-f0-9]{64}$/i.test(version||'')?'?v='+version:'';
 const asset=file=>(root?.GamePaths?.asset('/assets/map-'+file)||'/assets/map-'+file)+suffix;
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
   `<span><svg viewBox="-21 -20 42 38" width="44" height="40" aria-hidden="true" focusable="false">
     <use href="#fort-${key}"/></svg>${tierName(key,ja)}</span>`).join('')+'</div>';
 }

 // The architecture follows the current profile. Keep the two faction colours
 // on the separate edge and field of the banner in every view.
 const castles=`
 <linearGradient id="tile-glaze" x2="0" y2="1">
  <stop stop-color="#567875"/><stop offset=".7" stop-color="#233e40"/><stop offset="1" stop-color="#10252d"/>
 </linearGradient>
 <g id="watch-tower" stroke="#392e20" stroke-linejoin="round" stroke-width=".41">
  <path d="M-1.7 1V-1.9H1.7V1Z" fill="#fae1a9"/>
  <path d="M-.35 1V-1.7H1.7V1Z" fill="#8b6040"/>
  <path d="M-3-2.3Q-1.4-2 -.55-4L.8-4Q1.5-2 3-2.3L.55-.9-3-2.1Z" fill="url(#tile-glaze)"/>
  <path d="M-2.9-2.3L.5-1.1 2.9-2.3" fill="none" stroke="#eec988"/>
 </g>
 <g id="fort-normal" stroke-linejoin="round" stroke="#423220" stroke-width=".75">
  <path d="M-12 3L-2-3 12 1 12 6 2 12-12 8Z" fill="#382617" opacity=".62"/>
  <path d="M-12 2L-2-4 12 0 2 6Z" fill="#a47b50"/>
  <path d="M-5 3V-2L2-4 5-2V4Z" fill="#e4bd86"/>
  <path d="M-7-2Q-4-2-3-5L2-6Q3-4 7-4L1-.5Z" fill="#364e50"/>
  <path d="M-7-2L1-.5 7-4" fill="none" stroke="#f0c782"/>
  <path d="M-12 2L2 6V11L-12 7Z" fill="#c5ae88"/>
  <path d="M2 6L12 0V5L2 11Z" fill="#86745b"/>
  <path d="M-12 2L2 6 12 0" stroke="#f0dfb3" stroke-width="1.4" fill="none"/>
  <path d="M-7 8V5Q-5 3.7-3 6V9Z" fill="#372317"/>
  <use href="#watch-tower" x="-5" y="3.6"/>
 </g>
 <g id="fort-outpost" stroke="#3e281a" stroke-width=".9" stroke-linejoin="round">
  <path d="M-12 3L-3-2 11 2V7L1 12-12 8Z" fill="#75502c"/>
  <path d="M-12 1V8M-9 2V9M-6 3V10M-3 4V11M0 5V12M3 4V11M6 3V10M9 1V8" stroke="#e3b472" stroke-width="1.6"/>
  <path d="M-5 5L-4-9H3L5 5M-5 4L3-8M4 4L-3-8" fill="none" stroke-width="2"/>
  <path d="M-6-5V-10H5V-5Z" fill="#d58b43"/>
  <path d="M-8-10L-1-16 7-10Z" fill="#4c4240" stroke="#f4d696"/>
 </g>
 <g id="fort-large" shape-rendering="geometricPrecision">
  <path d="M-16 3L-3-5 16 2 14 7 3 14-16 8Z" fill="#332210" opacity=".6"/>
  <path d="M-15 3L-3-5 15 0 3 9Z" fill="#c1a77b" stroke="#3f3427" stroke-width="1.6"/>
  <path d="M-13 3L-4-3 12 1 3 7Z" fill="#79573b"/>
  <g stroke="#342821" stroke-width=".62" stroke-linejoin="round">
   <path d="M-6.6 3V-2L.3-4 6-2V3L.3 5Z" fill="#eaa863"/>
   <path d="M.3 5V-1L6-2V3Z" fill="#713921"/>
   <path d="M-9-3Q-6-2-4-6L2-7Q4-3 8-4L1 0Z" fill="url(#tile-glaze)"/>
   <path d="M-5-5V-8H3V-5Z" fill="#efbb74"/>
   <path d="M-7.5-7.9Q-4-7-3-11L.5-11Q2-8.5 5-9L1-6Z" fill="url(#tile-glaze)"/>
   <path d="M-3.7-11.2L.5-11M-7-7.9L1-6.4 4.7-9M-8.6-3L.8-.4 7.7-4" stroke="#f9d481" fill="none"/>
   <path d="M-15 2L3 7 3 12-15 7Z" fill="#d7c79d"/>
   <path d="M3 7L15-1 15 4 3 12Z" fill="#77664e"/>
   <path d="M-15 2L3 7 15-1" fill="none" stroke="#fff0c3" stroke-width="1.5"/>
   <path d="M-15 2L3 7 15-1" fill="none" stroke="#675337" stroke-dasharray="1.1 1.7"/>
   <path d="M-8 8V5.5Q-6 3.5-4 6.5V10Z" fill="#342212"/>
  </g>
  <use href="#watch-tower" x="-13" y="2"/><use href="#watch-tower" x="3" y="6"/>
  <use href="#watch-tower" x="13" y="-.6"/><use href="#watch-tower" x="-6" y="4"/>
 </g>
 <g id="fort-giant" stroke-linejoin="round">
  <path d="M-20 6L-6-6 19-1V7L4 17-20 11Z" fill="#30271a" opacity=".7"/>
  <path d="M-19 5L-5-5 19 0V6L4 16-19 10Z" fill="#bd9352" stroke="#49331c" stroke-width="1.2"/>
  <path d="M4 10L19 0V6L4 16Z" fill="#7e542c"/>
  <path d="M-19 5L4 11 19 0" fill="none" stroke="#ffe59b" stroke-width="2"/>
  <path d="M-19 5L4 11 19 0" fill="none" stroke="#895430" stroke-dasharray="1 2"/>
  <use href="#fort-large" y="-2"/>
  <use href="#watch-tower" x="-17" y="5"/><use href="#watch-tower" x="16" y="2"/>
  <use href="#watch-tower" x="4" y="11"/>
  <path d="M-10 12V7L-4 9V14Z" fill="#a84929" stroke="#55351b"/>
  <path d="M-9 12V10Q-7 8-5 11V13Z" fill="#302219"/>
  <path d="M-13 6Q-9 6-8 3L-5 4Q-4 7-1 9L-6 9Z" fill="#b57820" stroke="#ffde8a" stroke-width=".85"/>
  <path d="M-6-10V-14H3V-10L-1-9Z" fill="#bb4720" stroke="#593213"/>
  <path d="M-10-14Q-6-13-4-17L1-17Q2-15 6-15L1-12ZM-9-9L-4-12H2L6-10L0-7Z" fill="#db8f28" stroke="#674413"/>
  <path d="M-10-14L1-12 6-15M-9-9L0-7 6-10M-4-17H1" fill="none" stroke="#ffe39d" stroke-width="1.2"/>
 </g>
 <g id="castle-outline-pixels" shape-rendering="geometricPrecision">
  <path d="M7-1V-17" stroke="#40271a" stroke-width="1.6"/>
  <path d="M7-1V-17" stroke="#ffe0a2" stroke-width=".7"/>
  <circle cx="7" cy="-17.2" r=".78" fill="#ffdf8d"/>
  <path d="M7.3-16Q11-17 13-14L16-13 14-11 15-8Q11-10 7.3-9Z" stroke="#d6b76f" stroke-width=".55"/>
 </g>
 <g id="castle-fill-pixels" shape-rendering="geometricPrecision">
  <path d="M8-15.3Q10.5-16 12.5-13.6L15-13 13-11.3 14-9Q11.1-10.6 8-9.9Z"/>
  <path d="M8-15.3Q10.5-16 12.5-13.6L15-13 13-11.3 14-9Q11.1-10.6 8-9.9Z" fill="currentColor" fill-opacity=".8"/>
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
