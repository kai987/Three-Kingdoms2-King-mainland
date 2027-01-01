/* Map 3.17 — display survey, Chibi opening (208-10).
 * Keep the itinerary graph, construction dates, costs and saves in original
 * coordinates. Both cameras derive their map from the same geographic pins.
 * See docs/verification/map-317/README.md for evidence, unresolved sites and period conventions. */
'use strict';
(function(root){
 const E=root.GameMapExtent;
 const round=p=>p.map(n=>+n.toFixed(3));
 const same=(a,b)=>a[0]===b[0]&&a[1]===b[1];
 const lerp=(a,b,t)=>a.map((v,i)=>v+(b[i]-v)*t);
 const dist=(a,b)=>Math.hypot(b[0]-a[0],b[1]-a[1]);
 // The opening anchors the survey. A conquest or the passage of a turn
 // must not move a town, transfer a port, or revive a retired commandery.
 function opening(scenario){
  const m=String(scenario?.scenario_id||scenario?.id||'').match(/(\d{3})-(\d{2})(?:-[a-z]+)?$/);
  const year=+(m?.[1]||scenario?.start_year||scenario?.year||208);
  const month=+(m?.[2]||scenario?.start_month||scenario?.month||1);
  return year*100+month;
 }
 function seats(date){
  const wei=date>=22011,jin=date>=26512;
  // A trailing ～ indicates either an approximate time boundary or a
  // strategic representative of a divided commandery. See the source notes.
  return {
   // First pair: historical reference. Optional second pair: a dry road
   // landing on the right side of a river widened by the cartographer.
   lean:date<26512?['臨濟～',117.74,37.13]:['高苑～',117.80,36.90],
   badong:[date<22201||date>=28001?'魚復～':'永安～',109.57,31.05,109.53,31.14],
   jianping:date<26001?['巫縣～',109.84,31.28]:['巫城～',109.89,31.07,109.94,31.16],
   bajun:['江州～',106.56,29.56,106.38,29.55],
   xiangyang:['襄陽～',112.14,32.01,112.06,31.96],
   yingchuan:wei?['許昌',113.96,34.02]:['陽翟',113.47,34.16],
   danyang:date<22101?['宛陵',118.74,30.95]:['建業～',118.80,32.06],
   // In 279-11 the playable Lujiang is still Wu's Wan, across the
   // frontier from Jin's Lu'an. A dynasty boundary alone cannot move it.
   lujiang:date<19601?['舒～',116.91,31.21]:
    date>=20906&&date<21406?['皖（爭奪期）～',116.57,30.63]:
    date>=28004?['舒～',116.91,31.21]:jin?['皖（吳）～',116.57,30.63]:['皖～',116.57,30.63],
   // 209-06 is the only opening giving Jiangxia to Wei. From 224 the
   // Wu seat shares Wuchang. Keep the Xia-kou garrison as the playable
   // node (the final two optional coordinates), and date the atlas seat.
   jiangxia:date<20801?['西陵～',114.80,30.85]:
    date===20906?['石陽～',113.60,30.77]:
    date>=22401?['武昌～',114.89,30.40,114.31,30.57]:['沙羨（夏口）～',114.31,30.57],
   jiangyang:[date<21301?'江陽縣～':'江陽～',105.43,28.89],
   yiyang:[date<22201?'章陵～':'安昌～',112.77,32],
   hepu:['合浦～',109.32,21.71],
   runan:wei?['新息～',114.74,32.34]:['平輿～',114.97,32.75],
   changshan:date>=26512?['真定～',114.50,38.12,114.49769231,38.088]:['元氏～',114.45,37.83],
   yunnan:date>=22510?['梇棟～',101.24,25.58]:['雲南縣～',100.75,25.41],
   changli:['昌黎～',121.23,41.51],
   linchuan:['臨汝～',116.36,27.98],
   // The two gazetteer snapshots bound the transfer, not its exact year.
   beihai:date<23201?['劇～',118.81,36.73]:['平壽～',119.07,36.62],
   zhangwu:date>=21501&&date<25001||jin?['東平舒～',116.6219,38.6959]:['章武縣～',117.3127,38.2804],
   yiyang_runan:wei?['西陽～',114.806,32.0565]:['弋陽～',114.9973,32.1693],
   zangke:jin?['萬壽～',107.50,27.15]:['故且蘭～',107.7555,26.8016],
   nanguang:[date>=23801&&date<26201?'南廣～':'南廣縣～',104.2479,28.0755],
   gaoliang:[date>=22001?'高涼～':'高涼縣～',111.9639,22.0718],
   anding:['臨涇～',107.34,35.36],
   cangwu:['廣信～',111.31,23.49],
   rinan:['西捲～',107.11,16.82],
   // Xuwen on the mainland, with an independent island garrison. The
   // cross-strait connection must remain usable in both directions.
   zhuya:date>=24201?['徐聞（僑治）～',110.1565,20.2611,110.35,19.97]:['島上據點～',110.35,19.97],
   // A campaign slot survives the withdrawal of a border administration.
   // Never move the entire frontier to a relocated county in the interior.
   shuofang:[date<21501?'臨戎～':date<23501?'朔方故地～':'朔方（復置）～',107.065,40.521],
   shangjun:[date<21501?'膚施～':'上郡故地～',109.75,38.05],
   dingxiang:[date<21501?'善無～':'定襄故地～',112.32,40.08]
  };
 }
 // Dry registration for icons on exaggerated channels or miniature islands.
 // Keep historical coordinates distinct from this sub-symbol display offset.
 function dry(point,water){
  if(!water(...point))return point;
  for(let r=.25;r<=4;r+=.25){
   for(let j=0;j<24;j++){
    const a=j*Math.PI/12;
    const [x,y]=round([point[0]+r*Math.cos(a),point[1]+r*Math.sin(a)]);
    if(!water(x,y)&&!water(x-.32,y)&&!water(x+.32,y)&&!water(x,y-.32)&&!water(x,y+.32))return [x,y];
   }
  }
  return point;
 }

 // Search within a short corridor of the new approach. Station spacing
 // is in map units, not screen pixels. Retain the old inter-city trunk.
 function approach(a,b,field,wet){
  const length=dist(a,b);
  if(length<5||!field)return [a,b];
  const steps=Math.ceil(length/2.5),nx=(a[1]-b[1])/length,ny=(b[0]-a[0])/length;
  let layer=[{p:a,d:0,score:0}];
  for(let i=1;i<=steps;i++){
   const [x,y]=lerp(a,b,i/steps),r=Math.min(i*2,(steps-i)*2,8),next=[];
   for(let d=-r;d<=r;d++){
    const p=i===steps?b:round([x+nx*d,y+ny*d]);
    const price=field.cost(p)+.085*d*d+(wet(...p)?10:0);
    let score=Infinity,prev;
    for(const from of layer){
     if(Math.abs(d-from.d)>2)continue;
     const mid=lerp(from.p,p,.5);
     const total=from.score+price+.78*(d-from.d)**2+
      field.cost(mid)*.55+(wet(...mid)?8:0);
     if(total<score){score=total;prev=from;}
    }
    next.push({p,d,score,prev});
   }
   layer=next;
  }
  const path=[];
  for(let via=layer[0];via;via=via.prev)path.push(via.p);
  return path.reverse();
 }
 const numberPair=/(-?[\d.]+) (-?[\d.]+)/g;
 const pair=p=>p.join(' ');
 const coords=s=>s.split(' ').map(Number);

 function build(date,base,meta){
  const wide=E.active,atlas=root.GameMapGeography;
  const eq=p=>wide?p:E.fromBase(p);
  const local=p=>wide?p:round(E.equalArea(...E.inverse(p)));
  const asView=p=>wide?E.fromBase(p):p;
  const field=root.GameRoadField&&root.GameRoadFit?.survey('eqc');
  const wet=root.GameBridgeBanks&&root.GameBridgeFit?root.GameBridgeFit.banks('eqc'):()=>false;
  const records=seats(date),cities={},regional={},sites={},pins=new Map(),drifts=new Map();
  for(const [id,old] of Object.entries(atlas.cities)){
   const entry=records[id],point=E.fromBase(old);
   const target=entry?round(E.project(...entry.slice(-2))):point;
   const landed=dry(target,wet);
   const laea=same(point,landed)?old:round(E.equalArea(...E.inverse(landed)));
   regional[id]=laea;
   cities[id]=wide?landed:laea;
   const fit=root.GameFortSites?.[id+':'+landed.join(',')];
   sites[id]=fit?local(fit.slice(0,2)):cities[id];
   const key=pair(asView(old));
   pins.set(key,cities[id]);
   drifts.set(key,dist(landed,point));
  }
  for(const [id,[xy,seat,old]] of Object.entries(root.GameSurveyView?.farms?.sites??{})){
   regional[id]=round(E.equalArea(...E.inverse(xy)));
   cities[id]=sites[id]=local(xy);
   records[id]=[seat];
   pins.set(pair(base.point(old)),cities[id]);
  }
  // Two unchanged sea-waypoint IDs are present on both the coastal and
  // regional charts. Use the offshore survey on either side of the seam.
  for(const [old,next] of [[[1005,445],[1001,445]],[[943,263],[935,255]]])
   pins.set(pair(asView(old)),asView(next));
  // Ship lanes already follow the new master. Move only the dry approach
  // and sign for each transfer to exactly the same registered berth.
  for(const key of ['825 273:873 245','873 245:932 218','932 218:964 199']){
   const old=atlas.paths[key].at(-1),next=root.GameRiverCurves[key].at(-1);
   const name=pair(asView(old));
   pins.set(name,asView(next));
   drifts.set(name,dist(E.fromBase(old),E.fromBase(next)));
  }
  // The two marine legs already start at the registered Han-era
  // estuary. Snap the harbour lookup without running a dry-road search.
  const delta='964 199:995 187';
  if(root.GameRiverCurves?.[delta])pins.set(pair(asView(atlas.paths[delta].at(-1))),
   asView(root.GameRiverCurves[delta].at(-1)));
  const outbound='995 187:1017 177',outer=root.GameWorldChart?.coast?.[outbound];
  if(outer)pins.set(pair(asView(atlas.paths[outbound].at(-1))),asView(outer.at(-1)));
  const lookup=p=>pins.get(pair(p))??p;
  const direct=s=>pair(lookup(coords(s)));
  // A fork is shared by three or more neighbours. Never erase one while
  // trimming a shifted road. Count the actual painted segments only once.
  const graph=new Map();
  function add(a,b){
   if(!graph.has(a))graph.set(a,new Set());
   graph.get(a).add(b);
  }
  for(const line of Object.values({...atlas.paths,...root.GameLandChart?.paths})){
   let last;
   for(const point of line){
    const k=pair(asView(point));
    if(last&&last!==k){add(last,k);add(k,last);}
    last=k;
   }
  }
  function clip(points,amount){
   if(amount<3)return 0;
   let i=0;
   while(i+1<points.length-1){
    const k=points[i+1];
    if(pins.has(k)||graph.get(k)?.size>2||dist(eq(coords(points[0])),eq(coords(k)))>amount*1.25)break;
    i++;
   }
   return i;
  }
  // Cache reverse travel against the very same polyline, including the
  // tie-breaks of the terrain search. Long roads can move at both ends.
  const memo=new Map();
  // The old Huai estuary is a river leg inside two coastal routes.
  // Its final sea waypoint was missing from the painted river key. Use
  // the common trunk to the tidal flats, then join the offshore lane.
  const estuary=atlas.paths['996 379:1069 359'];
  const mouth=estuary&&[...estuary.slice(0,-1),[906.692,323.231],
   [912.04,323.305],[923.052,327.168],[937.28,332.84]].map(p=>pair(asView(p)));
  function line(s){
   if(!s)return '';
   if(memo.has(s))return memo.get(s);
   if(mouth&&s.startsWith('M'+mouth[0]+'L')&&s.endsWith('L'+mouth.at(-1)))return 'M'+mouth.join('L');
   if(mouth&&s.startsWith('M'+mouth.at(-1)+'L')&&s.endsWith('L'+mouth[0]))return 'M'+mouth.slice().reverse().join('L');
   if(!/^M[-\d. ]+(L[-\d. ]+)+$/.test(s))
    return s.replace(numberPair,matched=>direct(matched));
   const raw=s.slice(1).split('L'),first=raw[0],last=raw.at(-1);
   const reverse=first>last;
   if(reverse)raw.reverse();
   const a=drifts.get(raw[0])||0,b=drifts.get(raw.at(-1))||0;
   let ps;
   if(a>=3||b>=3){
    const l=clip(raw,a),r=clip(raw.slice().reverse(),b);
    const mid=raw.slice(1+l,raw.length-1-r).map(k=>lookup(coords(k)));
    const from=lookup(coords(raw[0])),to=lookup(coords(raw.at(-1)));
    const join=(u,v)=>approach(eq(u),eq(v),field,wet).slice(1,-1).map(local);
    ps=[from,...(a>=3||!mid.length?join(from,mid[0]||to):[]),...mid,
        ...(mid.length&&b>=3?join(mid.at(-1),to):[]),to].map(pair);
   }else ps=raw.map(direct);
   ps=ps.filter((k,i)=>!i||k!==ps[i-1]);
   if(ps.length===1)ps.push(ps[0]);
   if(reverse)ps.reverse();
   const out='M'+ps.join('L');
   if(memo.size>=4096)memo.clear();
   memo.set(s,out);
   return out;
  }
  const adjust=d=>d?d.split(/(?=M)/).map(line).join(''):d;
  const by_path={};
  for(const [d,ids] of Object.entries(meta.by_path)){
   const key=adjust(d);
   by_path[key]=[...new Set([...(by_path[key]||[]),...ids])];
  }
  const pier=p=>({'763 432':[710,426],'1089 406':[1067,403],'1145 427':[1105,409],'1093 397':[1064,397]})[pair(p)]||p;
  // The survey drives routes. Only the artwork, labels and hit cells
  // use these offsets. Build the spatial index once per opening/projection.
  const adjusted={positions:sites,hitPolygon:base.layout(sites).hitPolygon};
  const chart=Object.freeze({...base,hitPolygon:adjusted.hitPolygon,regional,
   markers:(active,point,profiles)=>base.markers(active,point,profiles,adjusted),
   epoch:date,seat(id){
    const entry=records[id];
    if(entry?.length===5){
     if(id==='jiangxia')return '夏口（郡治武昌）';
     if(id==='zhuya')return '島上據點（僑治徐聞）';
    }
    return entry?.[0]||'';
   },
   position:c=>cities[c.id]??base.position(c),
   point:p=>lookup(base.point(pier(p))),
   path:(d,to)=>adjust(base.path(d,to)),bed:d=>adjust(base.bed(d)),
   seaPath:(d,seen)=>adjust(base.seaPath(d,seen)),
   wharf(node){
    const sign=base.wharf({...node,position:pier(node.position)}),berth=lookup(sign.berth);
    return {...sign,berth,position:round(sign.position.map((v,i)=>v+berth[i]-sign.berth[i]))};
   }
  });
  return {chart:root.GameHarbours?.register(chart,wide)??chart,meta:{...meta,by_path}};
 }
 // Dated GIS registrations retain the transport layer for repeated previews.
 // The per-layer key still checks route order, active sites and discoveries.
 const surveys=new Map();
 let current;
 function select(scenario,expanded=false,legacyStation=false,priorGuangxin=false,priorBohai=priorGuangxin,priorSouth=false,priorOutlets=false){
  if(!E||!root.GameMapGeography||!root.GameMapGeoBridges)return;
  const date=opening(scenario);
  if(current?.chart===root.GameMapRegistration&&current.chart.epoch===date&&(!current.chart.gis||(current.chart.gis.expanded===expanded&&!!current.chart.gis.legacyStation===legacyStation&&!!current.chart.gis.priorGuangxin===priorGuangxin&&!!current.chart.gis.priorBohai===priorBohai&&!!current.chart.gis.priorSouth===priorSouth&&!!current.chart.gis.priorOutlets===priorOutlets)))return;
  E.select(E.active);
  const base=root.GameMapRegistration,key=date+':'+Number(expanded)+':'+Number(legacyStation)+':'+Number(priorGuangxin)+':'+Number(priorBohai)+':'+Number(priorSouth)+':'+Number(priorOutlets);
  const saved=surveys.get(key);
  const chart=saved&&saved.base===base&&saved.gis===root.GameGIS&&saved.rim===root.GameRimDistricts
    ?saved.chart:root.GameGIS?.register(base,date,expanded,legacyStation,priorGuangxin,priorBohai,priorSouth,priorOutlets);
  if(chart){
   surveys.delete(key);
   if(surveys.size>=3)surveys.delete(surveys.keys().next().value);
   surveys.set(key,{base,gis:root.GameGIS,rim:root.GameRimDistricts,chart});
  }
  current=chart?{chart,meta:root.GameMapGeoBridges}:build(date,root.GameMapRegistration,root.GameMapGeoBridges);
  root.GameMapRegistration=current.chart;
  root.GameMapGeoBridges=current.meta;
 }

 root.GameMapChronology=Object.freeze({select,opening,seats});
})(globalThis);
