/* Map 3.15 — display survey, Chibi opening (208-10).
 * Keep the itinerary graph, construction dates, costs and saves in original
 * coordinates. Both cameras derive their map from the same geographic pins.
 * See docs/map-315.md for evidence, unresolved sites and period conventions. */
'use strict';
(function(root){
 const E=root.GameMapExtent;
 const round=p=>p.map(n=>+n.toFixed(3));
 const same=(a,b)=>a[0]===b[0]&&a[1]===b[1];
 const lerp=(a,b,t)=>a.map((v,i)=>v+(b[i]-v)*t);
 const dist=(a,b)=>Math.hypot(b[0]-a[0],b[1]-a[1]);
 const box=[1116,354,1208,427.5];
 const inside=(x,y)=>x>box[0]&&x<box[2]&&y>box[1]&&y<box[3];
 // Two monotone piecewise-affine shears register the painted banks to the
 // Eastern Han lower Yellow corridor. Inverse order gives an exact pullback
 // for the raster, terrain sampler and bridge mask, with no painted seam.
 function profile(x,points){
  for(let i=1;i<points.length;i++){
   const [l,a]=points[i-1],[r,b]=points[i];
   if(x>=l&&x<=r)return a+(b-a)*(x-l)/(r-l);
  }
  return 0;
 }
 const east=[[388,0],[394,4.5],[406,9],[418,6],[427.5,0]];
 const south=[[1126,0],[1146,4.5],[1156,-1],[1163,-4.8],
              [1172,-10.8],[1181,-12.8],[1196,-6],[1208,0]];
 function tent(v,lo,m,hi,d,back){
  if(v<=lo||v>=hi||!d)return v;
  const a=back?m+d:m,b=back?m:m+d;
  return v<=a?lo+(v-lo)*(b-lo)/(a-lo):hi-(hi-v)*(hi-b)/(hi-a);
 }
 function forward([x,y]){
  if(inside(x,y)){
   x=tent(x,1116,1138,1163,profile(y,east),false);
   y=tent(y,Math.max(354,389-2.5*Math.max(0,x-1137)),394,427.5,profile(x,south),false);
  }
  return [x,y];
 }
 function inverse(x,y){
  if(inside(x,y)){
   y=tent(y,Math.max(354,389-2.5*Math.max(0,x-1137)),394,427.5,profile(x,south),true);
   x=tent(x,1116,1138,1163,profile(y,east),true);
  }
  return [x,y];
 }

 // The opening anchors the survey. A conquest or the passage of a turn
 // must not move a town, transfer a port, or revive a retired commandery.
 function opening(scenario){
  const m=String(scenario?.scenario_id||scenario?.id||'').match(/(\d{3})-(\d{2})$/);
  const year=+(m?.[1]||scenario?.start_year||scenario?.year||208);
  const month=+(m?.[2]||scenario?.start_month||scenario?.month||1);
  return year*100+month;
 }
 function seats(date){
  const wei=date>=22011;
  // A trailing ～ indicates either an approximate time boundary or a
  // strategic representative of a divided commandery. See the source notes.
  return {
   yingchuan:wei?['許昌',113.96,34.02]:['陽翟',113.47,34.16],
   danyang:date<22101?['宛陵',118.74,30.95]:['建業～',118.80,32.06],
   lujiang:date<19601?['舒～',116.91,31.21]:
    date>=20907&&date<21406?['皖（爭奪期）～',116.57,30.63]:
    date>=28004?['六安～',116.5,31.75]:['皖～',116.57,30.63],
   jiangxia:['夏口～',114.30,30.55],
   jiangyang:[date<21301?'江陽縣～':'江陽～',105.43,28.89],
   yiyang:[date<22201?'章陵～':'安昌～',112.77,32],
   hepu:['合浦～',109.32,21.71],
   runan:wei?['新息～',114.74,32.34]:['平輿～',114.97,32.75],
   changshan:date>=26512?['真定～',114.50,38.12]:['元氏～',114.45,37.83],
   yunnan:date>=22510?['梇棟～',101.24,25.58]:['雲南縣～',100.75,25.41],
   changli:['昌黎～',121.23,41.51],
   linchuan:['臨汝～',116.36,27.98],
   beihai:['劇～',118.81,36.73]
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
  const records=seats(date),cities={},regional={},pins=new Map(),drifts=new Map();
  for(const [id,old] of Object.entries(atlas.cities)){
   const entry=records[id],point=E.fromBase(old);
   const target=entry?round(E.project(entry[1],entry[2])):point;
   const landed=dry(target,wet);
   const laea=same(point,landed)?old:round(E.equalArea(...E.inverse(landed)));
   regional[id]=laea;
   cities[id]=wide?landed:laea;
   const key=pair(asView(old));
   pins.set(key,cities[id]);
   drifts.set(key,dist(landed,point));
  }
  function terrain(p){
   const q=eq(p);
   if(!inside(...q))return p;
   const v=forward(q);
   return same(q,v)?p:local(round(v));
  }
  const lookup=p=>pins.get(pair(p))??terrain(p);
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
  function line(s){
   if(!s)return '';
   if(memo.has(s))return memo.get(s);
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
  const bridges={};
  for(const [id,b] of Object.entries(meta.bridges)){
   bridges[id]={...b,center:terrain(b.center),d:b.d.replace(numberPair,(_,x,y)=>pair(terrain([+x,+y])))};
  }
  const pier=p=>({'763 432':[710,426],'1089 406':[1067,403],'1145 427':[1105,409],'1093 397':[1064,397]})[pair(p)]||p;
  const chart=Object.freeze({...base,...base.layout(cities),regional,
   epoch:date,seat:id=>records[id]?.[0]||'',
   position:c=>cities[c.id]??base.position(c),
   point:p=>lookup(base.point(pier(p))),
   path:(d,to)=>adjust(base.path(d,to)),bed:d=>adjust(base.bed(d)),
   seaPath:(d,seen)=>adjust(base.seaPath(d,seen)),
   wharf(node){
    const sign=base.wharf({...node,position:pier(node.position)}),berth=terrain(sign.berth);
    return {...sign,berth,position:round(sign.position.map((v,i)=>v+berth[i]-sign.berth[i]))};
   }
  });
  return {chart,meta:{...meta,bridges,by_path}};
 }
 let current;
 function select(scenario){
  if(!E||!root.GameMapGeography||!root.GameMapGeoBridges)return;
  const date=opening(scenario);
  if(current?.chart===root.GameMapRegistration&&current.chart.epoch===date)return;
  E.select(E.active);
  current=build(date,root.GameMapRegistration,root.GameMapGeoBridges);
  root.GameMapRegistration=current.chart;
  root.GameMapGeoBridges=current.meta;
 }

 // Pull a small window of the original 8 px/unit painting. No re-encoding
 // of the entire atlas. A shared, lossless crop stays below routes, canals,
 // fog and overlays at every zoom level. CSP permits same-origin and data:.
 const paints=new Map();
 function repaint(image,wide,overview){
  const edge=box.flatMap((x,i)=>i%2?[]:[box[1],box[3]].map(y=>
   wide?[x,y]:E.equalArea(...E.inverse([x,y]))));
  const xs=edge.map(p=>p[0]),ys=edge.map(p=>p[1]);
  const left=Math.floor(Math.min(...xs))-1,top=Math.floor(Math.min(...ys))-1;
  const width=Math.ceil(Math.max(...xs))-left+1,height=Math.ceil(Math.max(...ys))-top+1;
  const canvas=root.document.createElement('canvas');
  const factor=overview?image.naturalWidth/E.width:8;
  const x0=overview?0:936-.125,y0=overview?0:300-.125;
  const ox=Math.floor((box[0]-x0)*factor)-2,oy=Math.floor((box[1]-y0)*factor)-2;
  const w=Math.ceil((box[2]-box[0])*factor)+5,h=Math.ceil((box[3]-box[1])*factor)+5;
  canvas.width=w;canvas.height=h;
  const ctx=canvas.getContext('2d');
  ctx.drawImage(image,-ox,-oy);
  const src=ctx.getImageData(0,0,w,h).data;
  canvas.width=width*8;canvas.height=height*8;
  const pixels=ctx.createImageData(canvas.width,canvas.height),out=pixels.data;
  for(let row=0,i=0;row<canvas.height;row++){
   for(let col=0;col<canvas.width;col++,i+=4){
    const u=left+(col+.5)/8,v=top+(row+.5)/8;
    const [x,y]=wide?[u,v]:E.fromBase([u,v]);
    if(!inside(x,y))continue;
    const [a,b]=inverse(x,y);
    const px=(a-x0)*factor-ox-.5,py=(b-y0)*factor-oy-.5;
    const dx=px-Math.floor(px),dy=py-Math.floor(py);
    const at=4*(Math.floor(py)*w+Math.floor(px)),next=at+4*w;
    for(let k=0;k<3;k++){
     out[i+k]=(1-dy)*((1-dx)*src[at+k]+dx*src[at+k+4])+
                  dy*((1-dx)*src[next+k]+dx*src[next+k+4]);
    }
    // Feather the unmoved fringe at tile and overview resolutions.
    out[i+3]=255*Math.min(1,Math.max(Math.hypot(a-x,b-y)*2,
     Math.min(x-box[0],box[2]-x,y-box[1],box[3]-y)/3));
   }
  }
  ctx.putImageData(pixels,0,0);
  return {x:left,y:top,width,height,href:canvas.toDataURL('image/png')};
 }
 async function paint(wide){
  let overview=false;
  const image=new root.Image();
  const stamp=root.document.querySelector('script[data-detail]')?.dataset.detail;
  const path='/assets/map-detail/eqc-3-1.webp';
  image.src=(root.GamePaths?.asset(path)??path)+(stamp?'?v='+stamp:'');
  try{await image.decode();}
  catch{
   overview=true;
   image.src=E.asset();
   await image.decode();
  }
  return repaint(image,wide,overview);
 }
 function attach(svg,anchor,wide=E.active){
  if(!anchor||!root.Image||!root.document||!svg?.insertBefore)return;
  if(!paints.has(wide))paints.set(wide,paint(wide));
  const node=svg.ownerDocument.createElementNS(svg.namespaceURI,'image');
  node.setAttribute('data-chibi','pending');
  node.setAttribute('pointer-events','none');
  node.setAttribute('aria-hidden','true');
  node.setAttribute('preserveAspectRatio','none');
  anchor.parentNode.insertBefore(node,anchor.nextSibling);
  paints.get(wide).then(attrs=>{
   for(const [key,value] of Object.entries(attrs))node.setAttribute(key,value);
   node.setAttribute('data-chibi','208');
  }).catch(error=>{
   paints.delete(wide);
   node.remove();
   root.console?.warn('Map 3.15: could not decode historical river crop',error);
  });
 }
 root.GameMapChronology=Object.freeze({select,opening,seats,forward,inverse,attach});
})(globalThis);
