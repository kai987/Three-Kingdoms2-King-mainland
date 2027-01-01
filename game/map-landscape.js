/* Map 2.7. Paint the current snapshot. No simulation, timers or random draws. */
'use strict';
(function(root){
 const seasons=['spring','summer','autumn','winter'];
 const season=month=>Math.floor(((month+9)%12)/3);
 // The overview and its tile window must use the same edition. Legacy
 // callers without a date still resolve the original autumn pack.
 function gisDirectory(month){
  const key=seasons[season(Number(month))];
  return !month||!key||key==='autumn'?'':key+'/';
 }
 const version=root?.document?.currentScript?.getAttribute('data-seasons');
 const suffix=/^[a-f0-9]{64}$/i.test(version||'')?'?v='+version:'';
 const gisVersion=root?.document?.currentScript?.getAttribute('data-gis');
 const gisSuffix=/^[a-f0-9]{64}$/.test(gisVersion||'')?'?v='+gisVersion:'';
 const script=root?.document?.currentScript;
 const shared=JSON.parse(script?.getAttribute('data-shared-tiles')||'{}');
 const worker=script?.getAttribute('data-map-cache');
 // Only generated, versioned Pages builds opt in. The development
 // server, inspection pages and browsers with storage disabled still
 // use ordinary same-origin image URLs.
 if(gisSuffix&&/^[a-f0-9]{64}$/.test(worker||'')&&root.isSecureContext){
  try{
   const url=new URL('map-cache-sw.js?v='+worker,script.src);
   root.navigator.serviceWorker?.register(url.href,{scope:new URL('.',url).href,updateViaCache:'none'}).catch(()=>{});
  }catch{/* Blocked service workers must not block the map. */}
 }
 const asset=(file,query=suffix)=>(root?.GamePaths?.asset('/assets/map-'+file)||'/assets/map-'+file)+query;
 // Final flag and territory pigments. The legacy castle-mask swatches still
 // live in the catalog. Subduing them a second time collapsed distinct hues.
 // Values are fixed per faction across all openings, projections and saves.
 const palette=Object.freeze({
  wei:'#2467ac',shu:'#318345',wu:'#c44632',neutral:'#c3b9a0',
  bao_xin:'#441d5f',bian_zhang:'#9c6a9d',cao_zhang:'#0d5734',ding_yuan:'#238a41',
  dong_zhuo:'#0b95e8',gao_gan:'#0ba7a3',goguryeo:'#1211a0',gongsun:'#190005',
  gongsun_zan:'#770b0b',han:'#9c0b84',han_fu:'#cf180b',han_sui:'#9114f8',
  han_xuan:'#9a73f7',hua_xin:'#2198ab',jin_xuan:'#14a7a2',kong_rong:'#b9c30b',
  kong_zhou:'#946553',li_jue:'#f80b76',liu_biao:'#d7f70e',liu_dai:'#59510b',
  liu_du:'#e68910',liu_yan:'#0bf0cc',liu_you:'#2c2dee',liu_yu:'#a08e0c',
  liu_zhang:'#0bf0cc',lu_xing:'#f0a42e',lubu:'#bbe0f8',ma_teng:'#f30bf6',
  nanman:'#1cc6b5',qiao_mao:'#0bae0b',shi_xie:'#620bb0',song_jian:'#f8d28d',
  sun_jian:'#d65e86',tao_qian:'#0bbcb4',wang_kuang:'#f28126',wang_lang:'#915baf',
  wu_ju:'#0b96f3',wuhuan:'#0b3533',xu_gong:'#a77519',yellow_turban:'#f1fb18',
  yuan_shang:'#f890cc',yuan_shao:'#f890cc',yuan_shu:'#bf76f8',yuan_tan:'#a48d6a',
  yuan_xi:'#9c699e',yuan_yi:'#0b0bfe',zang_ba:'#a47d0b',zhang_chao:'#c30ba3',
  zhang_chun:'#876ba4',zhang_ji:'#0b580b',zhang_lu:'#0bc00b',zhang_miao:'#0bf40b',
  zhang_xiu:'#0b580b',zhang_yang:'#86246d',zhao_fan:'#f85bb1'
 });
 function pigment(owner,accent){
  if(Object.hasOwn(palette,owner))return palette[owner];
  if(!/^#[0-9a-f]{6}$/i.test(accent))return '#927452';
  // Custom factions outside the published scenarios retain their catalog tint.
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
 const gisTowns={normal:[24,24],large:[30,30],giant:[36,36],outpost:[18,18]};
 const fortHash=root?.document?.currentScript?.getAttribute('data-forts');
 const fortSuffix=/^[a-f0-9]{64}$/i.test(fortHash||'')?'?v='+fortHash:'';
 const marineStamp=root?.document?.currentScript?.getAttribute('data-marine');
 const marine=file=>asset(file,/^[a-f0-9]{64}$/.test(marineStamp||'')?'?v='+marineStamp:'');
 // The same road centre lines carry a sunlit, mottled earth surface in
 // close view. Keep the pattern in map units so it stays fixed on pan.
 const earth=`<pattern id="road-earth" patternUnits="userSpaceOnUse" width="8" height="6">
   <rect width="8" height="6" fill="#d5b580" fill-opacity=".94"/>
   <path d="M0 1L3 0 6 1 8 3 4 2 2 3ZM2 4L5 5 8 4 6 6 3 5Z" fill="#efcf99" opacity=".72"/>
   <path d="M0 3l2-.2m1 1l.45-.14M5 1h1.4M6 4l.8-.2M1 5l.65.08M3 1.1l.4.1" stroke="#96734e" opacity=".7" stroke-width=".18"/>
   <path d="M1 2l1.4-.1M3 3h.8M5 4l2 .6M4 1l.7-.2" stroke="#fff0b7" stroke-width=".13"/>
  </pattern>
  <linearGradient id="ridge-air" x2="0%" y2="100%">
   <stop stop-color="#96bada" stop-opacity=".34"/>
   <stop offset=".31" stop-color="#abc6dc" stop-opacity=".17"/>
   <stop offset=".69" stop-color="#bfdae5" stop-opacity=".04"/>
   <stop offset="1" stop-color="#cee2ec" stop-opacity="0"/>
  </linearGradient>`;
 const paintings=(gis=false)=>Object.entries(gis?gisTowns:towns).map(([key,[w,h]])=>{
  const src=gis?asset('426/'+key+'.webp',gisSuffix):asset('fort-'+key+'.webp',fortSuffix);
  return `<g id="fort-${key}">
   <path d="M-6 4V-1L0-4 6-1V4L1 5V2H-1V5Z" fill="#e6bd77" stroke="#432a18" stroke-width=".8"/>
   <image class="fort-art" x="${-w/2}" y="${(gis?0:1)-h/2}" width="${w}" height="${h}" href="${src}"/>
  </g>`;
 }).join('');
 // A lance, a red knot and a gold-edged field with trailing silk.
 // All three views reuse the same cloth. Only the commander's seal varies.
 const cloth='M5.7-25.5C11-27.4 15.5-23.4 21-24.7L20.3-9.3C14.8-8 11-12.1 5.7-10Z';
 const standards=`
 <g id="castle-outline-pixels" shape-rendering="geometricPrecision" stroke="#361d10" stroke-linejoin="round">
  <path d="M5-4V-28" stroke-width="2.2"/><path d="M5-4V-28" stroke="#efbf69" stroke-width="1"/>
  <path d="M5-32.2L6.55-28.5 5-27 3.45-28.5Z" fill="#ffdf85" stroke-width=".7"/>
  <path d="M5-27Q1-27 1-22L3-24 2.8-22 5-25" fill="#d92e16" stroke-width=".55"/>
  <path d="M18-24.4Q22-25.7 25-23L22-22.8 24-21Q21-22.5 18-21ZM19-18Q22-19 24-16L21-16.6 23-14 19-15ZM19-12.8Q22-13 24-9L21.6-10 23-7 18-10Z" fill="currentColor" stroke-width="1"/>
  <path d="${cloth}" fill="none" stroke-width="2"/>
 </g>
 <g id="castle-fill-pixels" shape-rendering="geometricPrecision">
  <path class="banner-silk" d="${cloth}" fill="currentColor" stroke="#ffda85" stroke-width=".82" stroke-linejoin="round"/>
  <path d="M6.9-24.2Q9-25.1 13-24T19.7-23.4L19.2-10.5Q17-10.1 13-11.1T6.9-11.6Z" fill="none" stroke="#401909" stroke-opacity=".7" stroke-width=".55"/>
  <path d="M7.1-24Q8.5-24.8 10.6-24L9.3-12.4 7-12Z" fill="#fff4cb" opacity=".26"/>
  <path d="M15-23L18.3-22.5 17.6-10.8 14.3-11.5Z" fill="#351106" opacity=".2"/>
  <path d="M4-26.4H6.8M4.2-10H6.4" stroke="#f5ba54" stroke-width="1"/>
 </g>`;
 // Founding belongs to a faction, succession only changes its captain.
 function standard(faction,date){
  const [mark,year,month]=faction?.standard||[];
  return mark&&((date?.year||0)*12+(date?.month||1)>=year*12+month)?mark:faction?.captain||'';
 }
 function insignia(name,position=''){
  // Only translate the glyph, never an entire name as a UI phrase (金 → 資金).
  const first=/^\p{Script=Han}/u.exec(name||'')?.[0];
  const mark=first&&(root?.GameI18n?.traditional?.(first)||first);
  if(!mark)return '';
  return `<text class="banner-mark"${position} data-l10n-literal="" dx="13.1" dy="-13.5" text-anchor="middle" font-family="var(--ui)" font-weight="900" font-size="10.8" fill="#fff3c0" stroke="#361909" stroke-width="1" paint-order="stroke" aria-hidden="true">${mark}</text>`;
 }
 function banner(colour,name){
  return `<svg class="realm-banner" viewBox="0 -33 26 31" width="27" height="32" color="${colour}" aria-hidden="true">
   <use href="#castle-outline-pixels"/><use href="#castle-fill-pixels"/>${insignia(name)}</svg>`;
 }
 // Restore a legible standard independently of the smaller wall. Keep
 // the pole planted on the roof, even for compact island garrisons.
 function flagScale(scale,detail){
  return (detail?.395:.805)/scale;
 }
 // Square GIS paintings already encode the relative town sizes. The
 // rectangular legacy paintings need their original tier-specific margins.
 function wallFit(tier,gis=false){
  return gis?1:({normal:.87,large:.93,giant:.98}[tier]??1);
 }
 function miniature(tier,gis=false){
  if(gis&&tier!=='site')return .6;
  return tier==='giant'?.94:tier==='large'?.86:.8;
 }
 function outpostScale(){return .75;}
 function frame(key,x,y,gis=false){
  const [w,h]=key==='site'?[18,18]:(gis?gisTowns:towns)[key];
  const scale=key==='outpost'?outpostScale():1;
  return [x-w*scale/2-1,y+(gis||key==='site'?0:scale)-h*scale/2-1,w*scale+2,h*scale+2];
 }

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
   const local=weather?.local_climate?.[id];
   const depth=local?0:snow?.depth||0,severity=local?local.snow:snow?.severity||0;
   if(depth||severity)add('snow',Math.max(severity,Math.min(3,1+2*depth/(snow?.depth_limit||30))));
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
  const wide=globalThis.GameMapExtent?.active?globalThis.GameMapExtent:null;
  const layer=wide?.asset??asset,width=wide?.width??1352,height=wide?.height??1024;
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
   ${marks.length?`<defs>${defs}<mask id="land-stencil" maskUnits="userSpaceOnUse" x="0" y="0" width="${width}" height="${height}"><image width="${width}" height="${height}" href="${layer('land.png')}"/></mask></defs>
    <g mask="url(#land-stencil)" class="land-impacts">${marks.join('')}</g>`:''}</g>`;
 }
 // Widths in survey units. Do not stretch hulls to fit short reaches.
 const vessels={
  'merchant-river':['river-boat',3.6,262/384],
  'guard-river':['river-guard',4.65,320/400],
  'merchant-sea':['sea-junk',6,373/416],
  'guard-sea':['sea-tower',7.8,394/448]
 };
 function craft(id){
  const [file,,h]=vessels[id];
  return `<g id="${id}">
   <ellipse cy="-.035" rx=".395" ry=".047" fill="#0d383c" opacity=".58"/>
   <path d="M-.67.025Q-.25.074.32.012M-.54-.006Q-.24.04-.05.016" fill="none" stroke="#d9efdf" stroke-width=".014" opacity=".79"/>
   <image data-oil="${id}" data-court="${marine(file+'.webp')}" href="${marine(file+'.webp')}" x="-.5" y="${.032-h}" width="1" height="${h}" preserveAspectRatio="xMidYMax meet"/>
  </g>`;
 }
 // Scenic escorts and traders use permitted reaches only. They carry no
 // ownership, combat values, click targets or simulated movements.
 function paintShipping(svg,layer){
  const used=new Set(),boats=[];
  for(const reach of svg.querySelectorAll('.river-lane,.coastal-lane')){
   if(reach.dataset?.iceState==='3')continue;
   const length=reach.getTotalLength();
   if(length<24)continue;
   const {x,y}=reach.getPointAtLength(length*.53);
   const u=Math.floor(x/12),v=Math.floor(y/12);
   if(used.has(u+','+v))continue;
   for(let i=u-1;i<=u+1;i++)for(let j=v-1;j<=v+1;j++)used.add(i+','+j);
   const mode=reach.classList.contains('coastal-lane')?'sea':'river';
   // Stable by chart cell, so an unrelated canal opening or discovery
   // cannot swap a merchant for a guard on the other side of the map.
   const role=((u*37)^(v*41))%3===0?'guard':'merchant';
   const key=role+'-'+mode,size=vessels[key][1];
   const lead=reach.getPointAtLength(length*.53+1);
   const flip=lead.x<x?-1:1;
   boats.push(`<use href="#${key}" data-vessel="${mode}" transform="translate(${x} ${y}) scale(${size*flip} ${size})" data-vessel-role="${role}" data-shipping-section="${reach.dataset?.waterSection||reach.dataset?.riverReach||''}"/>`);
  }
  layer.innerHTML='<defs>'+Object.keys(vessels).map(craft).join('')+'</defs>'+boats.join('');
  root?.GameCampaignUI?.syncArt?.(layer);
 }
 // Resample by arc length, not by vertex count. The symmetric stencil
 // gives the same bend traversed in reverse. Endpoints and forks are fixed.
 function trail(points,clearance){
  const at=[0];
  for(let i=1;i<points.length;i++)
   at.push(at[i-1]+Math.hypot(points[i][0]-points[i-1][0],points[i][1]-points[i-1][1]));
  const end=at.at(-1),n=Math.ceil(end/2.6);
  if(n<2)return 'L'+points.at(-1).join(' ');
  let edge=1;
  const track=[points[0]];
  for(let i=1;i<n;i++){
   const t=end*i/n;
   while(at[edge]<t)edge++;
   const f=(t-at[edge-1])/(at[edge]-at[edge-1]);
   track.push(points[edge-1].map((v,k)=>v+(points[edge][k]-v)*f));
  }
  track.push(points.at(-1));
  const bend=track.map(([x,y],i)=>{
   if(!i||i===n)return [x,y];
   const [a,b]=track[i-1],[c,d]=track[i+1];
   const len=Math.hypot(c-a,d-b)||1;
   const nx=(d-b)/len,ny=(a-c)/len;
   const wave=(u,v)=>2.55*Math.sin(.18*u+.106*v)+1.04*Math.sin(.39*u-.31*v)+.3*Math.sin(.76*u+.55*v);
   const offset=nx*wave(x,y)+ny*wave(y,-x);
   const k=clearance(x,y)*Math.min(1,i*.55,(n-i)*.55);
   return [x+k*(nx*offset+(a+c-2*x)*.23),y+k*(ny*offset+(b+d-2*y)*.23)];
  });
  const pair=p=>p.map(x=>+x.toFixed(3)).join(' ');
  let line='';
  for(let i=1;i<n;i++){
   const mid=bend[i].map((v,j)=>(v+bend[i+1][j])/2);
   line+='Q'+pair(bend[i])+' '+pair(i===n-1?bend[n]:mid);
  }
  return line;
 }
 // Different surveys of one road can have extra vertices. Index only points
 // on the very same line (the chart uses thousandths). Crossings do not join.
 function splitOverlaps(roads){
  const lines=new Map();
  function edge(a,b){
   const [x,y]=a,[u,v]=b;
   let dx=Math.round(u*1000)-Math.round(x*1000),dy=Math.round(v*1000)-Math.round(y*1000);
   let m=Math.abs(dx),n=Math.abs(dy);
   while(n)[m,n]=[n,m%n];
   const sign=dx<0||(!dx&&dy<0)?-1:1;
   dx=sign*dx/m;dy=sign*dy/m;
   return dx+','+dy+','+(dx*Math.round(y*1000)-dy*Math.round(x*1000));
  }
  for(const road of roads)for(const part of road.parts){
   for(let i=1;i<part.length;i++){
    const a=part[i-1],b=part[i];
    if(a===b)continue;
    const key=edge(a,b);
    if(!lines.has(key))lines.set(key,new Set());
    lines.get(key).add(a).add(b);
   }
  }
  // Sort a line once, even when many connections share the same axis.
  for(const [key,points] of lines){
   const sorted=[...points].sort(([x,y],[u,v])=>x-u||y-v);
   lines.set(key,{sorted,index:new Map(sorted.map((p,i)=>[p,i]))});
  }
  const used=new Set(),seen=new Set(),forks=new Set();
  for(const road of roads){
   const paths=[];
   for(const part of road.parts){
    let path;
    for(let i=1;i<part.length;i++){
     const a=part[i-1],b=part[i];
     if(a===b)continue;
     const {sorted,index}=lines.get(edge(a,b));
     const first=index.get(a),last=index.get(b),step=Math.sign(last-first);
     for(let j=first;j!==last;j+=step){
      const p=sorted[j],q=sorted[j+step];
      const key=step>0?p+':'+q:q+':'+p;
      if(used.has(key))path=null;
      else{
       used.add(key);
       if(!path)paths.push(path=[p]);
       path.push(q);
      }
     }
    }
   }
   road.parts=paths;
   for(const path of paths)for(const point of path){
    if(seen.has(point))forks.add(point);
    seen.add(point);
   }
  }
  return forks;
 }
 // Walk two exits at equal distance from an existing junction. A shared
 // approach must stay within one road width for a sustained run. Stop before
 // a bridge or the next junction. Never redirect an unrelated nearby road.
 function commonApproach(a,b,clearance,field){
  const distance=(p,q)=>Math.hypot(p[0]-q[0],p[1]-q[1]);
  function walker(path){
   let i=1,start=0,end=distance(path[0],path[1]);
   return t=>{
    while(t>=end&&i+1<path.length){
     start=end;
     end+=distance(path[i],path[i+1]);
     i++;
    }
    const p=path[i-1],q=path[i];
    return {i,end,last:i===path.length-1,point:p.map((v,k)=>v+(q[k]-v)*(t-start)/(end-start))};
   };
  }
  const left=walker(a),right=walker(b);
  let best;
  for(let t=0;;){
   const p=left(t),q=right(t);
   const gap=distance(p.point,q.point);
   // A bridge may end at the common origin. Leave its deck untouched.
   const protectedBank=Math.min(clearance(...p.point),clearance(...q.point))<.25;
   if(field){
    // A wider common stem is safe only on the same dry valley floor.
    // The gap must open gradually. Preserve separate banks and passes.
    if(gap>Math.min(3.6,.42*t+.4)||!field.corridor(p.point,q.point))break;
    if(protectedBank&&t>1.5&&gap>.35)break;
   }else if(gap>2||protectedBank&&gap>.15)break;
   if(t===p.end||t===q.end){
    if(a.at(-1)===b.at(-1)&&p.last&&q.last&&Math.abs(p.end-q.end)<=2)return {whole:true};
    break;
   }
   if(field){
    if(!protectedBank&&t>=6&&p.end-t>.9&&q.end-t>Math.max(2,gap*1.25)){
     const reach=Math.max(4,gap*1.8);
     const tail=q.end-t>reach+1?b[q.i].map((v,k)=>+(q.point[k]+(v-q.point[k])*reach/(q.end-t)).toFixed(3)):null;
     if(field.dryJoin(p.point,q.point,tail||b[q.i],clearance))best={p,q,tail};
    }
   }else if(!protectedBank&&t>=7&&p.end-t>=(p.last?3:.6)&&q.end-t>=(q.last?3:.6))best={p,q};
   // Test every vertex as well as the intervening ground along long edges.
   t=Math.min(t+1,p.end,q.end);
  }
  return best;
 }
 function joinApproaches(roads,clearance,field){
  const vertices=new Map();
  for(const road of roads){
   road.parts=road.parts.map(part=>part.map(pair=>{
    const p=pair.split(' ').map(v=>+Number(v).toFixed(3)),key=p.join();
    if(!vertices.has(key))vertices.set(key,p);
    return vertices.get(key);
   }));
  }
  const forks=splitOverlaps(roads),exits=new Map();
  for(const road of roads){
   const runs=[];
   for(const path of road.parts){
    let start=0;
    const group=[];
    runs.push(group);
    for(let i=1;i<path.length;i++){
     if(i!==path.length-1&&!forks.has(path[i]))continue;
     const run=path.slice(start,i+1);
     group.push(run);
     start=i;
     if(road.directed||run[0]===run.at(-1))continue;
     for(const end of [run[0],run.at(-1)]){
      if(!exits.has(end))exits.set(end,[]);
      exits.get(end).push(run);
     }
    }
   }
   road.parts=runs;
  }
  // A new fork is an anchor too. Never trim through it from the far end.
  const alive=(run,end)=>run.length>1&&(run[0]===end||run.at(-1)===end);
  function orient(run,end){
   const path=run[0]===end?run:[...run].reverse();
   const next=path.findIndex((p,i)=>i&&forks.has(p));
   return next>0?path.slice(0,next+1):path;
  }
  for(const [end,runs] of exits){
   for(let j=1;j<runs.length;j++){
    const branch=runs[j];
    for(let i=0;i<j&&alive(branch,end);i++){
     const main=runs[i];
     if(!alive(main,end))continue;
     const a=orient(main,end),b=orient(branch,end);
     const match=commonApproach(a,b,clearance)||(field&&commonApproach(a,b,clearance,field));
     if(!match)continue;
     if(match.whole){
      branch.splice(branch[0]===end?0:branch.length-b.length+1,b.length-1);
      continue;
     }
     const {p,q}=match;
     const fork=p.point.map(x=>+x.toFixed(3));
     const at=main[0]===end?p.i:main.length-p.i;
     const anchor=a[p.i-1].join()===fork.join()?a[p.i-1]:fork;
     if(anchor===fork)main.splice(at,0,anchor);
     forks.add(anchor);
     const count=q.i+(b[q.i].join()===anchor.join()?1:0);
     const start=branch[0]===end;
     const join=match.tail?[anchor,match.tail]:[anchor];
     branch.splice(start?0:branch.length-count,count,...(start?join:join.reverse()));
    }
   }
  }
  for(const road of roads){
   const parts=[];
   for(const group of road.parts){
    let path;
    for(const run of group){
     if(run.length<2)continue;
     if(path?.at(-1)===run[0])path.push(...run.slice(1));
     else parts.push(path=run);
    }
   }
   road.parts=parts.map(run=>run.map(p=>p.join(' ')));
  }
  return new Set([...forks].map(p=>p.join(' ')));
 }
 // Each SVG owns its paths. A change of projection, scenario or road set
 // creates a fresh SVG. Panning, zooming and switching topics reuse it.
 const networks=new WeakMap();
 function prepareRoads(svg,local=true){
  if(svg.dataset?.gis)return;
  let network=networks.get(svg);
  if(!network){
   network=roadNetwork(svg);
   networks.set(svg,network);
  }
  if(network.painted||!local&&!network.layer)return;
  network.painted=true;
  network.detail=paintTrails(svg,network);
 }
 function roadNetwork(svg){
  const roads=new Map(),decks=new Map(),towns=[],lanes=[],approaches=[];
  const waterPaths='.river-lane,.coastal-lane,[data-work-channel]';
  for(const path of svg.querySelectorAll('#map-land-geometry,path.road-line,path.road-underlay,.city-hit[data-road-town],'+waterPaths)){
   if(path.dataset?.roadTown){
    if(path.querySelector('.fort-walls')){
     const values=path.dataset.roadTown.split(' ').map(Number);
     towns.push([values.slice(0,2),values.slice(2),path.dataset.city]);
    }
    continue;
   }
   const d=path.getAttribute('d');
   // Surveyed approaches already end at a specific jetty. The city-road
   // merger would otherwise prune these degree-one vertices as dead ends.
   if(path.parentNode?.hasAttribute?.('data-harbour-road')){
    if(d&&path.classList.contains('road-line'))approaches.push(d);
    continue;
   }
   if(path.matches?.(waterPaths)){if(d)lanes.push(d);continue}
   if(!d||!/^[ML0-9. -]+$/.test(d))continue;
   if(!roads.has(d)){
    const parts=d.slice(1).split('M').map(part=>part.split('L'));
    roads.set(d,{parts,nodes:[],directed:!!path.parentNode?.dataset?.oneway});
   }
   roads.get(d).nodes.push(path);
  }
  const sites=[];
  for(const span of svg.querySelectorAll('[data-river-bridge]>path:first-child')){
   const d=span.getAttribute('d');
   sites.push(d);
   for(const pair of d.matchAll(/(-?[\d.]+) (-?[\d.]+)/g)){
    const x=+pair[1],y=+pair[2],u=Math.floor(x/8),v=Math.floor(y/8);
    for(let i=u-1;i<=u+1;i++)for(let j=v-1;j<=v+1;j++){
     const key=i+':'+j;
     if(!decks.has(key))decks.set(key,[]);
     decks.get(key).push([x,y]);
    }
   }
  }
  function clearance(x,y){
   let sq=36;
   const near=decks.get(Math.floor(x/8)+':'+Math.floor(y/8));
   if(near)for(const [a,b] of near)sq=Math.min(sq,(x-a)**2+(y-b)**2);
   return Math.max(0,(Math.sqrt(sq)-1.8)/4.2);
  }
  const field=root?.GameRoadFit?.survey(svg.dataset?.projection);
  const forks=joinApproaches([...roads.values()],clearance,field);
  for(const [original,{parts,nodes}] of roads){
   const line=parts.map(part=>'M'+part.join('L')).join('');
   if(line===original)continue;
   for(const node of nodes){
    if(line)node.setAttribute('d',line);
    else node.parentNode?.remove();
   }
   if(!line)roads.delete(original);
  }
  const layer=root?.GameBridgeFit&&root.GameBridgeBanks&&svg.querySelector?.('#bridge-layer');
  const marked=layer&&root.GameBridgeFit.registered(sites);
  return {roads,forks,clearance,field,layer,marked,towns,lanes,approaches};
 }
 function paintTrails(svg,{roads,forks,clearance,field,layer,marked,towns,lanes,approaches}){
  const fitted=[];
  const delta=layer&&svg.querySelector('#d22-412')&&root.GameD22;
  const banks=layer&&field&&root.GameBridgeFit.banks(svg.dataset.projection);
  const water=delta&&banks?delta.banks(banks):banks;
  for(const {parts,nodes,directed} of roads.values()){
   let stroke='';
   for(const part of parts){
    stroke+='M'+part[0];
    let segment=[part[0].split(' ').map(Number)];
    for(let i=1;i<part.length;i++){
     const point=part[i].split(' ').map(Number);
     segment.push(point);
     if(i===part.length-1||forks.has(part[i])){
      const line=field?root.GameRoadFit.fit(segment,field,clearance):trail(segment,clearance);
      stroke+=water?root.GameBridgeFit.align(segment[0],line,water,field):line;
      segment=[point];
     }
    }
   }
   fitted.push({d:stroke,directed,nodes});
  }
  const planner=root?.GameRoadFit;
  const {trails:planned,stops}=water?planner.share(fitted,field,water,forks,null,{detail:true}):{trails:fitted.map(t=>t.d)};
  let trails=planned;
  if(water&&planner.landings){
   const shared=new Set(),directed=new Set();
   for(const [i,row] of fitted.entries()){
    if(row.directed)directed.add(i);
    if(row.nodes.some(n=>n.parentNode?.hasAttribute?.('data-shared-junction')))shared.add(i);
   }
   const context={sites:towns,cities:towns.map(v=>v[0]),shared,directed,original:forks,water:lanes};
   const linked=planner.gates(planner.landings(planned,water,context),water,field,context);
   trails=planner.cityRoads(linked,water,field,context);
  }
  for(const [i,{nodes}] of fitted.entries()){
   const stroke=trails[i];
   for(const node of nodes){
    // Set the path on the definition itself. Both trunk <use> elements and
    // all topic layers keep their styles but share the very same geometry.
    node.style.setProperty('--trail','path("'+stroke+'")');
    if(node.id==='map-land-geometry')node.style.setProperty('d','var(--trail)');
    else node.setAttribute('data-trail','');
   }
  }
  if(layer){
   trails.push(...approaches);
   const spans=root.GameBridgeFit.paint(layer,svg.dataset.projection,trails,marked,stops,water||undefined);
   if(delta&&water)delta.landings(layer,trails,water);
   return root.GameRoadside?.prepare(svg,trails,spans);
  }
 }
 // The overview remains visible under slow or missing tiles.
 // A pan within a tile set reuses the tile nodes.
 const stamp=root?.document?.currentScript?.getAttribute('data-detail');
 const detailSuffix=/^[a-f0-9]{64}$/.test(stamp||'')?'?v='+stamp:'';
 const tileWindows=new WeakMap();
 // Each source texel may cover at most 1.15 output pixels, up to the
 // original 16 px/unit. A small return band prevents repeated swaps at
 // a boundary without skipping a required upgrade.
 const detailLevels=[3,4,6,8,12,16],smallWindowLevels=[2,4,6,8,12,16],atlasLevels=[.5,1,2,3];
 const tileFolder={4:'d4/',6:'d6/',8:'mid/',12:'d12/',16:''};
 const atlasStates=new WeakMap();
 function surveySource(month,level,i,j){
  const season=gisDirectory(month);
  if(level<=3){
   const url=asset('426/'+season+'world.webp',gisSuffix);
   return level===3?url:root.GamePaths.overview(url,level);
  }
  const file=tileFolder[level]+season+'eqc-'+i+'-'+j+'.webp';
  return asset('426/'+(shared[file]||file),gisSuffix);
 }
 function matchLevel(levels,pixels,current){
  for(let i=0;i<levels.length-1;i++){
   const level=levels[i];
   if(pixels<=level*1.15){
    if(current===levels[i+1]&&pixels>level*1.13)return current;
    return level;
   }
  }
  return levels.at(-1);
 }
 function gisTileDensity(svg,scale,previous){
  const dpr=root?.devicePixelRatio||1;
  const pixels=root?.GameMapLayers?.terrainDensity?.(svg.viewBox.baseVal,scale,dpr,svg)??scale*dpr;
  // Bound the worst pan position by viewport size, independent of x/y.
  // A 4 px tile is 626 x 602 including gutters. The window must stay
  // smaller than the 30/41 MP plate it replaces, even at a grid crossing.
  const {width,height}=svg.viewBox.baseVal;
  const cells=(Math.ceil(width/156)+1)*(Math.ceil(height/150)+1);
  const local=cells<=(svg.dataset.rim?84:64);
  const tier=matchLevel(local?smallWindowLevels:detailLevels,pixels,previous);
  // The SVG samples the overview at screen resolution. When the padded
  // canvas would show less than its 3 px of detail, keep these local
  // images on that same SVG plane. Other layers can still use WebGL.
  const direct=local&&pixels<3&&scale*dpr>pixels&&matchLevel(smallWindowLevels,scale*dpr,previous)>=4;
  return {density:direct?4:tier<4?0:tier,direct,pixels};
 }
 // The overview is displayed by SVG, so use its device-pixel footprint.
 // Never request a full 6K plate underneath the visible detail tiles.
 function overview(svg,scale,tiled){
  let state=atlasStates.get(svg);
  if(!state){
   const base=svg.querySelector(':scope > image[data-atlas]');
   if(!base?.dataset?.atlas)return;
   state={base,level:0,template:base.cloneNode(false)};
   atlasStates.set(svg,state);
  }
  if(state.failed)return;
  const level=tiled?(state.level||1):matchLevel(atlasLevels,scale*(root?.devicePixelRatio||1),state.level);
  if(level===state.pending?.level)return;
  if(state.pending){
   state.pending.base.remove();
   state.pending=null;
  }
  if(level===state.level)return;
  // Never detach a visible overview while its replacement is loading.
  // A reversal, a failed fetch or a late event must leave the live plate intact.
  function commit(base){
   state.previous=state.level<3?{level:state.level,base:state.base}:null;
   if(state.pending)state.base.remove();
   else state.base.replaceWith(base);
   state.base=base;
   state.level=level;
   state.pending=null;
  }
  if(state.previous?.level===level)return commit(state.previous.base);
  const base=state.level?state.template.cloneNode(false):state.base;
  const src=base.dataset.atlas;
  if(state.level){
   state.pending={base,level};
   base.addEventListener('load',()=>{
    if(state.pending?.base===base)commit(base);
   },{once:true});
   state.base.after(base);
  }else state.level=level;
  base.addEventListener('error',()=>{
   if(state.pending?.base===base){
    state.pending=null;
    base.remove();
    return;
   }
   if(state.base!==base||level===3)return;
   state.failed=true;
   state.level=3;
   base.setAttribute('href',src);
  },{once:true});
  base.setAttribute('href',level===3?src:root?.GamePaths?.overview?.(src,level)??src.replace('/map-426/','/map-426/atlas'+(2*level)+'/'));
 }
 // During a sustained inward zoom, spend the next level only on cells
 // that will still be visible near the focus. A direct jump keeps the
 // normal density. No adjacent cells are fetched speculatively.
 function zoomWindow(svg,previous,box,scale,pixels,density,season){
  const zoom=Number(svg.dataset.zoom),{x,y,width,height}=box;
  const cx=x+width/2,cy=y+height/2,dpr=root?.devicePixelRatio||1;
  const last=previous?.zoomWindow;
  const same=last&&last.season===season&&last.dpr===dpr&&
   Math.abs(width*scale-last.width)<.1&&Math.abs(height*scale-last.height)<.1;
  const selected=same?last.selected:new Set();
  const inward=same&&zoom>last.zoom&&zoom<=last.zoom*1.5&&
   Math.abs(cx-last.cx)<width*.12&&Math.abs(cy-last.cy)<height*.12;
  const rising=inward||!!(same&&zoom===last.zoom&&cx===last.cx&&cy===last.cy&&last.rising);
  if(inward&&last.rising&&previous.density<density&&(density===6||density===12)&&
     pixels*32/zoom>density*1.15&&!root?.navigator?.connection?.saveData){
   const factor=zoom/(density===6?Math.min(32,zoom*1.5):32);
   const x0=Math.floor((cx-width*factor/2)/156),x1=Math.ceil((cx+width*factor/2)/156);
   const y0=Math.floor((cy-height*factor/2)/150),y1=Math.ceil((cy+height*factor/2)/150);
   if((x1-x0)*(y1-y0)<=(density===6?6:4)){
    for(let j=y0;j<y1;j++)for(let i=x0;i<x1;i++)selected.add(density+':'+i+':'+j);
   }
  }
  return {zoom,cx,cy,season,dpr,width:width*scale,height:height*scale,rising,selected};
 }
 function detail(svg,scale){
  const layer=svg?.querySelector?.('#map-detail');
  if(!layer)return;
  // Atmospheric perspective follows the camera, below routes, labels and
  // city hits. The near two thirds retain the original local contrast.
  const horizon=svg.querySelector('#map-horizon');
  if(horizon){
   const {x,y,width,height}=svg.viewBox.baseVal;
   const depth=Math.min(1,Math.max(0,(scale-3.5)/4));
   const transform=depth ? `translate(${x} ${y}) scale(${width} ${height*.35*depth})` : 'scale(0)';
   if(horizon.getAttribute('transform')!==transform)horizon.setAttribute('transform',transform);
  }
  if(svg.dataset.gis&&svg.dataset.projection==='laea'&&root.GameLambert){
   const ships=svg.querySelector('#merchant-shipping');
   if(scale>=3.5&&ships&&!ships.firstChild)paintShipping(svg,ships);
   root.GameLambert.paint(svg,layer,scale);
   return;
  }
  const previous=tileWindows.get(layer);
  const {density,direct,pixels}=svg.dataset.gis?gisTileDensity(svg,scale,previous?.density):{density:scale>=3.5?8:0};
  if(svg.dataset.gis){
   layer.toggleAttribute('data-direct',direct);
   overview(svg,scale,density);
  }
  if(!density){
   networks.get(svg)?.detail?.(scale);
   tileWindows.delete(layer);
   if(layer.firstChild)layer.replaceChildren();
   return;
  }
  const ships=svg.querySelector('#merchant-shipping');
  if(ships&&!ships.firstChild)paintShipping(svg,ships);
  const projection=svg.dataset.projection;
  const [w,h,count]=svg.dataset.gis?[156,150,12]:projection==='eqc'?[312,300,6]:[338,256,4];
  const {x,y,width,height}=svg.viewBox.baseVal;
  const min=svg.dataset.rim?-2:0;
  const left=Math.max(min,Math.floor(x/w)),right=Math.min(count,Math.ceil((x+width)/w));
  const top=Math.max(min,Math.floor(y/h)),bottom=Math.min(count,Math.ceil((y+height)/h));
  const season=svg.dataset.gis?gisDirectory(svg.dataset.mapMonth):'';
  const directory=svg.dataset.gis?tileFolder[density]+season:'';
  const next=svg.dataset.gis?zoomWindow(svg,previous,svg.viewBox.baseVal,scale,pixels,density,season):null;
  // Horizon and overlay updates remain live during a pan. A failed image
  // removes its node, so the next frame must reconcile the window again.
  if(previous&&previous.directory===directory&&previous.projection===projection&&previous.count===count&&
     previous.left===left&&previous.top===top&&previous.right===right&&previous.bottom===bottom&&
     layer.children.length===previous.size&&previous.zoomWindow?.selected===next?.selected){
   previous.zoomWindow=next;
   networks.get(svg)?.detail?.(scale);
   return;
  }
  const tiles=new Map();
  for(let j=top;j<bottom;j++){
   for(let i=left;i<right;i++){
    const level=next?.selected.has(density+':'+i+':'+j)?(density===6?8:16):density;
    tiles.set(projection+'-'+i+'-'+j,[i*w,j*h,level,svg.dataset.gis?tileFolder[level]+season:'']);
   }
  }
  for(const image of Array.from(layer.children)){
   const tile=tiles.get(image.dataset.tile);
   if(tile&&image.dataset.sourceDirectory===tile[3])tiles.delete(image.dataset.tile);
   else image.remove();
  }
  for(const [key,[u,v,level,sourceDirectory]] of tiles){
   const image=svg.ownerDocument.createElementNS(svg.namespaceURI,'image');
   image.dataset.tile=key;
   image.dataset.sourceDirectory=sourceDirectory;
   const pad=1/level;
   for(const [attr,value] of Object.entries({x:u-pad,y:v-pad,width:w+2*pad,height:h+2*pad}))image.setAttribute(attr,value);
   // The overview stays underneath until decoding finishes. Retry a
   // transient miss once, only while this tile belongs to the live view.
   const file=sourceDirectory+key+'.webp';
   const url=svg.dataset.gis?asset('426/'+(shared[file]||file),gisSuffix):asset('detail/'+key+'.webp',detailSuffix);
   image.addEventListener('error',()=>{
    if(image.parentNode!==layer)return;
    image.addEventListener('error',()=>image.remove(),{once:true});
    image.setAttribute('href',url+(url.includes('?')?'&':'?')+'retry=1');
   },{once:true});
   image.addEventListener('load',()=>{image.dataset.ready='1'},{once:true});
   // Roadside overlays sample source pixels on a canvas.
   if(url.startsWith('https://'))image.setAttribute('crossorigin','anonymous');
   image.setAttribute('href',url);
   layer.append(image);
  }
  tileWindows.set(layer,{zoomWindow:next,density,directory,projection,count,left,right,top,bottom,size:layer.children.length});
  networks.get(svg)?.detail?.(scale);
 }
 // A display preference shared by the chooser and the campaign. It must
 // not reconstruct the realm mesh or touch selection, orders or the camera.
 const washKey='three-kingdoms-realm-colour';
 let coloured=true;
 try{coloured=root?.localStorage?.getItem(washKey)!=='off';}catch{/* Session only. */}
 function bindColour(svg,tools){
  if(!svg?.toggleAttribute)return;
  let button=tools?.querySelector('#map-realm-colour');
  if(tools&&!button){
   button=tools.ownerDocument.createElement('button');
   button.type='button';
   button.id='map-realm-colour';
   button.textContent='勢力色';
   button.setAttribute('aria-controls','realm-areas');
   tools.prepend(button);
   button.onclick=()=>{
    coloured=!coloured;
    apply();
    try{root.localStorage.setItem(washKey,coloured?'on':'off');}catch{/* Session only. */}
   };
  }
  function apply(){
   svg.toggleAttribute('data-no-realm-colour',!coloured);
   button?.setAttribute('aria-pressed',String(coloured));
  }
  apply();
 }
 // Fixed world coordinates for all zoom levels. One atlas is shared by
 // both projections. Clip each window before painting ports and canals.
 function estuaries(projection){
  const art=root?.GameEstuaries;
  if(!art)return '';
  const {width,height,scale,hash}=art;
  const url=asset('estuaries.webp','?v='+hash);
  const windows=art[projection==='eqc'?'eqc':'laea'].map(([x,y,w,h,u,v])=>
   `<svg x="${x/scale}" y="${y/scale}" width="${w/scale}" height="${h/scale}" viewBox="${u} ${v} ${w} ${h}" overflow="hidden"><use href="#estuary-atlas"/></svg>`);
  return `<g id="map-estuaries" pointer-events="none" aria-hidden="true"><defs><image id="estuary-atlas" href="${url}" width="${width}" height="${height}"/></defs>${windows.join('')}</g>`;
 }
 // The painted plan is symmetric about its gate. Project both sides
 // together into a shallow southwest-facing view, keeping the pin fixed.
 const localTowns=root?.RegionalArt?.townSymbols()||'';
 const castles=earth+paintings()+localTowns+standards;
 const gisCastles=earth+paintings(true)+localTowns+standards;
 const api={surveySource,paintShipping,gisSuffix,gisDirectory,gisCastles,estuaries,marine,prepareRoads,bindColour,detail,season,pigment,project,paint,castles,banner,standard,insignia,flagScale,wallFit,miniature,outpostScale,frame,tier,tierName,legend,seasonName:month=>'春夏秋冬'[season(month)]};
 if(typeof module==='object'&&module.exports)module.exports=api;
 if(root)root.GameMapLandscape=api;
})(typeof window==='object'?window:null);
