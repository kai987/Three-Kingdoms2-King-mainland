/* Map 2.1. The route compiler also samples these catchments for transit checks. */
'use strict';
(function(root){
 function decode(width,height,runs){
  const costs=new Uint8Array(width*height);
  let end=0;
  for(const byte of atob(runs)){
   const code=byte.charCodeAt(0),start=end;
   end+=1+(code&63);
   costs.fill(code>>6,start,end);
  }
  if(end!==costs.length)throw Error('Map relief length mismatch');
  return costs;
 }
 function unpack({width,height,step,runs}){
  const grid={costs:decode(width,height,runs),width,height,step};
  globalThis.GameMapRegistration?.applyDivides(grid);
  // Separate the edge of the playable marches from a real coastline.
  if(grid.cellKm2)grid.physical=decode(width,height,globalThis.GameMapGeography.land);
  // Do not fill the former delta with district colour. The route
  // compiler's original geography stays intact.
  if(grid.physical)for(const p of globalThis.GameTidalCells||[])grid.physical[p]=grid.costs[p]=0;
  if(grid.physical)for(const p of globalThis.GameMapExtent?.isthmus||[])grid.physical[p]=grid.costs[p]=1;
  return grid;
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
 function partition(grid,sites,hints){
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
   // Only the display mesh supplies a reference. Inactive districts,
   // uncovered land and all route calculations keep their terrain costs.
   const mismatch=hints?.[q]&&hints[q]!==zones[p];
   const distance=dist[p]+step*(costs[p]+costs[q]+(mismatch?10:0));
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
  const terrain=grid.physical||grid.costs;
  // Sentinel for open land beyond the playable frontier. It has no owner,
  // area, outline of its own or effect on the underlying distance field.
  const exterior=count+1;
  const zone=p=>zones[p]||(!grid.costs[p]&&terrain[p]?exterior:0);
  const sides=Array.from({length:count+1},()=>new Map()),edges=new Map();
  const x=v=>(v%stride)*step+(grid.ox||0),y=v=>Math.floor(v/stride)*step+(grid.oy||0);
  const move=v=>'M'+x(v)+' '+y(v);
  const line=(a,b)=>grid.atlas?'L'+x(b)+' '+y(b):a%stride===b%stride?'V'+y(b):'H'+x(b);
  function add(id,a,b,d){
   if(!id||id===exterior)return;
   const links=sides[id];
   if(!links.has(a))links.set(a,[]);
   links.get(a).push({to:b,d});
  }
  function segment(a,b,start,end){
   // Water and open land share the same outside marker. Neither is a
   // district, so a coastline must not become a neighbour or a province.
   a ||= exterior;
   b ||= exterior;
   if(a===b)return;
   const left=Math.min(a,b),right=Math.max(a,b),key=left*(count+1)+right;
   if(!edges.has(key))edges.set(key,{a:left-1,b:right-1,segments:[]});
   edges.get(key).segments.push(a===left?[start,end]:[end,start]);
  }
  // Sweep along grid lines, combining collinear unit edges of the same pair.
  for(const vertical of [false,true]){
   const length=vertical?h:w,limit=vertical?w:h;
   for(let i=0;i<=limit;i++){
    let a=0,b=0,start=0;
    for(let j=0;j<=length;j++){
     const cell=vertical?j*w+i:i*w+j;
     const left=j<length&&i?zone(cell-(vertical?1:w)):0;
     const right=j<length&&i<limit?zone(cell):0;
     if(left===a&&right===b)continue;
     const v=vertical?j*stride+i:i*stride+j;
     if(a!==b)segment(a,b,vertical?start:v,vertical?v:start);
     a=left;b=right;start=v;
    }
   }
  }
  // A single chain supplies the visible rim and both adjacent colour fills.
  // Endpoints and multi-way junctions stay fixed. Never smooth the area grid.
  // Eighths and their midpoints are exact in binary, including reversed
  // traversal. Decimal tenths produced inconsistent scan-line ties.
  const point=v=>[x(v),y(v)],round=v=>Math.round(v*8)/8;
  function knots(nodes,rim){
   const result=[point(nodes[0])],last=nodes.length-1;
   // Full-cell corner rounding can cut a coastal pin out of a tiny island.
   // Retain the same cell area and shared path, with a much smaller inset.
   const islet=grid.atlas&&last<=10&&nodes[0]===nodes[last];
   for(let i=1;i<last;i++){
    const v=nodes[i],[cx,cy]=point(v);
    if(rim){
     // Symmetric moving average along the common boundary. Ease into fixed
     // junctions, limit corner cutting and round to identical binary knots.
     const radius=Math.min(i,last-i,6);
     if(radius===6&&i%2)continue;
     const relax=(coord,c)=>{
      let total=0;
      for(let j=-radius;j<=radius;j++)total+=coord(nodes[i+j])*(radius+1-Math.abs(j));
      return round(c+Math.max(-2.5,Math.min(2.5,total/(radius+1)**2-c)));
     };
     result.push([relax(x,cx),relax(y,cy)]);
     continue;
    }
    const col=v%stride,row=Math.floor(v/stride);
    let shore=false,river=false;
    for(let j=row-2;!grid.exclusive&&j<row+2&&!shore;j++)for(let k=col-2;k<col+2;k++){
     const cost=k>=0&&k<w&&j>=0&&j<h?terrain[j*w+k]:0;
     if(!cost){shore=true;break;}
     if(cost===3)river=true;
    }
    if(grid.exclusive||shore){
     // A symmetric binomial filter cancels alternating grid steps. Keep
     // controls inside their half-cell even on a one-cell neck or island.
     const radius=Math.min(2,i,last-i);
     const smooth=(coord,c)=>{
      const near=coord(nodes[i-1])+coord(nodes[i+1]);
      const mean=radius===1?(near+2*c)/4:
       (coord(nodes[i-2])+4*near+6*c+coord(nodes[i+2]))/16;
      const cap=islet?step/16:step*3/8;
      return round(c+Math.max(-cap,Math.min(cap,mean-c)));
     };
     result.push([smooth(x,cx),smooth(y,cy)]);
     continue;
    }
    const spacing=grid.atlas?5:2;
    if((i-1)%spacing&&i<last-1)continue;
    const radius=Math.min(grid.atlas?10:4,i,last-i);
    let a=0,b=0;
    for(let j=-radius;j<=radius;j++){
     const weight=radius+1-Math.abs(j);
     a+=x(nodes[i+j])*weight;b+=y(nodes[i+j])*weight;
    }
    a/=(radius+1)**2;b/=(radius+1)**2;
    // Continuous displacement in world coordinates. The same bend crosses
    // tile boundaries and persists through save/load and changes of owner.
    const span=grid.atlas?16:5,cap=grid.atlas?2.5:3;
    const strength=Math.min(1,i/span,(last-i)/span)*(river ? .22 : grid.atlas ? .85 : 1);
    const dx=strength*(1.74*Math.sin(cy*.124+cx*.043)+.93*Math.sin(cy*.245-cx*.097)+.52*Math.cos(cy*.44+cx*.22)+.33*Math.sin(cy*.77-cx*.38));
    const dy=strength*(1.72*Math.cos(cx*.129-cy*.027)+.91*Math.sin(cx*.267+cy*.092)+.54*Math.sin(cx*.43-cy*.21)+.31*Math.cos(cx*.74+cy*.24));
    const limit=n=>Math.min(cap,Math.max(-cap,n));
    result.push([round(cx+limit(a-cx+dx)),round(cy+limit(b-cy+dy))]);
   }
   result.push(point(nodes[last]));
   return result;
  }
  function curve(points){
   let d='';
   for(let i=1;i<points.length-1;i++){
    const [u,v]=points[i],[a,b]=points[i+1];
    const end=i===points.length-2;
    d+='Q'+u+' '+v+' '+(end?a:(u+a)/2)+' '+(end?b:(v+b)/2);
   }
   return d;
  }
  function link({a,b,segments}){
   const next=new Map(),degree=new Map(),done=new Set();
   for(const e of segments){
    next.set(e[0],e);
    for(const v of e)degree.set(v,(degree.get(v)||0)+1);
   }
   let d='';
   function follow(edge){
    if(done.has(edge))return;
    const start=edge[0],chain=[start];
    let end=start;
    while(edge&&!done.has(edge)){
     done.add(edge);
     const [p,q]=edge,delta=Math.sign(q-p)*(x(p)===x(q)?stride:1);
     for(let v=p;v!==q;v+=delta)chain.push(v+delta);
     end=q;edge=degree.get(q)===2?next.get(q):null;
    }
    const rim=grid.rim?.has(a+1)||grid.rim?.has(b+1);
    const straight=!rim&&chain.length<=4&&segments.length===1;
    const pts=straight?null:knots(chain,rim);
    const forward=pts&&pts.length>2?curve(pts):line(start,end);
    const backward=pts&&pts.length>2?curve(pts.reverse()):line(end,start);
    add(a+1,start,end,forward);add(b+1,end,start,backward);
    d+=move(start)+forward;
   }
   for(const e of segments)if(degree.get(e[0])!==2)follow(e);
   for(const e of segments)follow(e);
   return {a,b,d};
  }
  // Reuse the exact fill curves, including detached islands and inner rings.
  // The ownership filter runs later so annexation never retraces the grid.
  const shared=[],outer=[];
  for(const pair of edges.values()){
   const edge=link(pair);
   (edge.b<count?shared:outer).push(edge);
  }
  const paths=sides.slice(1).map(links=>{
   let d='';
   while(links.size){
    const first=links.keys().next().value;
    let v=first;
    d+=move(v);
    do{
     const next=links.get(v),part=next.pop();
     if(!next.length)links.delete(v);
     d+=part.d;v=part.to;
    }while(v!==first);
    d+='Z';
   }
   return d;
  });
  return {paths,edges:shared,outer};
 }

 // Scale the artistic sheet by the same regional control bands as
 // build_regional_relief.py. Never count open sea or inland water.
 function landAreas(grid,zones,sites){
  const {width,height,step,costs}=grid;
  const totals=new Float64Array(sites.length);
  if(grid.cellKm2){
   // Lambert azimuthal equal area. Divides raise movement costs only.
   for(let i=0;i<zones.length;i++)if(zones[i]&&costs[i]!==3)totals[zones[i]-1]++;
   return new Map(sites.map(([id],i)=>[id,Math.round(totals[i]*grid.cellKm2)]));
  }
  // Approximate degrees of longitude per band. The south is stretched
  // horizontally, and Taiwan, Hainan and Luzon have their own scales.
  const bands=[[0,42.6,93.8,109,116.8,128.4],[320,34.85,98.7,109.4,117.2,128.2],
   [660,25.6,99,108.8,116.2,125.8],[1024,17.1,98.2,108.6,117.9,127]];
  const xs=[0,520,950,1352],rad=Math.PI/180;
  for(let row=0;row<height;row++){
   const y=(row+.5)*step,k=bands.findIndex(b=>b[0]>y),a=bands[k-1],b=bands[k];
   const t=(y-a[0])/(b[0]-a[0]),lat=a[1]+t*(b[1]-a[1]);
   const unit=(6371.009*rad*step)**2*Math.cos(lat*rad);
   const scales=xs.slice(1).map((x,i)=>unit*(a[1]-b[1])/(b[0]-a[0])*
    ((a[i+3]-a[i+2])*(1-t)+(b[i+3]-b[i+2])*t)/(x-xs[i]));
   for(let col=0;col<width;col++){
    const p=row*width+col,id=zones[p];
    if(!id||costs[p]===3)continue;
    const x=(col+.5)*step;
    totals[id-1]+=x>=526&&x<670&&y>=835?unit/(42*44):
     x>=1074&&x<1200&&y>=884?unit/(25*26):
     x>=1124&&x<1196&&y>=642&&y<790?unit/(32*35):scales[x<520?0:x<950?1:2];
   }
  }
  return new Map(sites.map(([id],i)=>[id,Math.round(totals[i])]));
 }

 // The historical sheet is registered on the native equal-area lattice.
 // Resolve stable seat identifiers before applying a scenario's active mask.
 function surveyHints(grid,sites,source=globalThis.GameMapAdministration){
  if(!grid.cellKm2||!source)return null;
  if(grid.width!==source.width||grid.height!==source.height||grid.step!==source.step)
   throw Error('District reference grid mismatch');
  const active=new Map(sites.map(([id],i)=>[id,i+1]));
  const codes=[0,...source.ids.map(id=>active.get(id)||0)];
  const hints=new Uint16Array(grid.costs.length);
  const runs=atob(source.runs);
  let p=0;
  for(let i=0;i<runs.length;i+=2){
   const end=p+runs.charCodeAt(i),code=runs.charCodeAt(i+1);
   if(codes[code]===undefined||end===p)throw Error('Invalid district reference');
   hints.fill(codes[code],p,end);p=end;
  }
  if(p!==hints.length)throw Error('District reference length mismatch');
  return hints;
 }

 function provinceLines(edges,names){
  let path='';
  for(const {a,b,d} of edges)if(names[a]&&names[b]&&names[a]!==names[b])path+=d;
  return path;
 }

 // A diagonal step in the terrain search or resampling at a frontier can
 // leave slivers detached from the district seat. Work only on the display
 // partition, never the transit partition. Keep true offshore islands.
 function joinFragments(grid,zones,sites,coreCount=sites.length){
  const {width:w,step}=grid,offsets=[-1,1,-w,w];
  const seen=new Uint8Array(zones.length),queue=new Int32Array(zones.length);
  let end=0;
  for(const [i,[,x,y]] of sites.entries()){
   const p=Math.floor(y/step)*w+Math.floor(x/step);
   if(zones[p]===i+1){seen[p]=1;queue[end++]=p;}
  }
  // Remove one-cell spurs with a clear majority across their shared edges.
  // Never move a seat, move land into water or edit the compiled atlas runs.
  for(let p=w;p<zones.length-w;p++){
   const id=zones[p];
   if(!id||id>coreCount||seen[p]||p%w===0||p%w===w-1)continue;
   const l=zones[p-1],r=zones[p+1],t=zones[p-w],b=zones[p+w];
   const vote=l===r&&(l===t||l===b)?l:t===b&&(t===l||t===r)?t:0;
   if(vote)zones[p]=vote;
  }
  for(let head=0;head<end;head++){
   const p=queue[head],x=p%w;
   for(const d of offsets){
    if((!x&&d===-1)||(x===w-1&&d===1))continue;
    const q=p+d;
    if(!seen[q]&&zones[q]===zones[p]){seen[q]=1;queue[end++]=q;}
   }
  }
  // Grow from anchored neighbours only. Unreachable islands retain their
  // existing assignment. No propagation across open sea or blank terrain.
  for(let head=0;head<end;head++){
   const p=queue[head],x=p%w;
   for(const d of offsets){
    if((!x&&d===-1)||(x===w-1&&d===1))continue;
    const q=p+d;
    if(!seen[q]&&zones[q]&&zones[q]<=coreCount){
     zones[q]=zones[p];seen[q]=1;queue[end++]=q;
    }
   }
  }
 }

 // The shoreline mask has tiny closed voids after rasterisation. Bridge
 // these for SVG ink only. They must never contribute area or carry orders.
 function districtTrace(grid,zones,count){
  const w=grid.width,ink=zones.slice(),limit=8;
  const pixels=new Set();
  for(let p=w;p<zones.length-w;p++){
   if(ink[p]||!ink[p-1]||!ink[p-w])continue;
   pixels.clear();pixels.add(p);
   for(const q of pixels){
    const x=q%w;
    if(!x||x===w-1||q<w||q>=ink.length-w||pixels.size>limit){pixels.clear();break;}
    for(const n of [q-1,q+1,q-w,q+w])if(!ink[n])pixels.add(n);
   }
   for(const q of pixels)ink[q]=ink[p-1];
  }
  return trace({...grid,exclusive:true},ink,count);
 }

 // Reproject each mainland cell lookup once per relief grid. A single
 // zone per cell feeds borders, fill, names and population in full-world mode.
 function worldLookup(grid,extent){
  const pixels=new Int32Array(936*900).fill(-1);
  for(let y=0;y<900;y++)for(let x=0;x<936;x++){
   const [u,v]=extent.equalArea(72+(2*x+1)/26,50-(2*y+1)/30);
   const i=Math.floor(u/grid.step),j=Math.floor(v/grid.step);
   if(i>=0&&i<grid.width&&j>=0&&j<grid.height)pixels[y*936+x]=j*grid.width+i;
  }
  return pixels;
 }
 // Apply a dated county join only while the parent still holds that county.
 // Older saves may lack a donor or have already opened the separate seat.
 function countyJoins(sites,zones,divisions){
  const epoch=globalThis.GameMapRegistration.epoch;
  const codes=new Map(sites.map(([id],i)=>[id,i+1]));
  for(const [child,parent,dates,donors,runs] of divisions){
   const code=codes.get(parent);
   if(!code||codes.has(child)||!dates.includes(epoch))continue;
   const from=donors.map(id=>codes.get(id));
   if(from.includes(undefined))continue;
   // Do not apply a partial correction to an unrecognised custom partition.
   let valid=true;
   for(let i=0;i<runs.length&&valid;i+=2){
    for(let p=runs[i];p<runs[i+1];p++){
     if(!from.includes(zones[p])){valid=false;break;}
    }
   }
   if(valid)for(let i=0;i<runs.length;i+=2)zones.fill(code,runs[i],runs[i+1]);
  }
 }

 function worldDistricts(sites,core,lookup,districts,coreCount,survey){
  const step=2;
  let width=936,height=900;
  let costs=new Uint8Array(lookup.length),zones=new Uint16Array(lookup.length);
  for(let p=0;p<lookup.length;p++){
   const q=lookup[p];
   if(q>=0){zones[p]=core.zones[q];costs[p]=core.grid.costs[q];}
  }
  sites.forEach(([id],i)=>{
   const runs=districts[id];if(!runs)return;
   for(let j=0;j<runs.length;j+=2){
    const start=runs[j],end=runs[j+1];
    zones.fill(i+1,start,end);
    costs.fill(1,start,end);
   }
  });
  let grid={width,height,step,costs,atlas:true,exclusive:true};
  // Surface corrections must never turn an unassigned cell into district terrain.
  const {water=[],dry=[]}=globalThis.GameWorldChart;
  for(const [runs,cost] of [[water,3],[dry,1],[survey?.wet??[],3]]){
   for(let j=0;j<runs.length;j+=2){
    for(let p=runs[j];p<runs[j+1];p++)if(costs[p])costs[p]=cost;
   }
  }
  const atlas=globalThis.GameRimDistricts;
  const cut=atlas?sites.findIndex(([id])=>atlas.runs[id]):-1;
  joinFragments(grid,zones,cut<0?sites:sites.slice(0,cut),coreCount);
  if(survey)countyJoins(sites,zones,survey.divisions);
  if(cut>=0){
   // Translate existing cells without resampling the mainland.
   const pad=old=>{
    const next=new old.constructor(1092*1050);
    for(let y=0;y<height;y++)next.set(old.subarray(y*width,(y+1)*width),(y+150)*1092+156);
    return next;
   };
   costs=pad(costs);zones=pad(zones);
   width=1092;height=1050;
   const rim=new Set();
   sites.forEach(([id],i)=>{
    const runs=atlas.runs[id];if(!runs)return;
    rim.add(i+1);
    for(let j=0;j<runs.length;j+=2){
     zones.fill(i+1,runs[j],runs[j+1]);costs.fill(1,runs[j],runs[j+1]);
    }
   });
   for(let j=0;j<atlas.wet.length;j+=2)costs.fill(3,atlas.wet[j],atlas.wet[j+1]);
   // Additional regions use the same padded grid on custom dates too.
   sites.forEach(([id],i)=>{
    const runs=id==='zhouhu'?globalThis.GameZhouhu?.runs:globalThis.GameIndia?.shapes[id]?.[2]??globalThis.GameSilkRoad?.shapes[id]?.[2];
    if(!runs)return;
    rim.add(i+1);
    for(const [start,end] of runs){
     zones.fill(i+1,start,end);
     if(id==='zhouhu')costs.fill(1,start,end);
    }
   });
   grid={...grid,width,height,costs,ox:-312,oy:-300,rim};
  }
  const totals=new Float64Array(sites.length);
  for(let row=0;row<height;row++){
   const km2=111.195**2*4/(26*30)*Math.cos((50-((grid.oy||0)+2*row+1)/30)*Math.PI/180);
   for(let p=row*width;p<(row+1)*width;p++)if(zones[p]&&costs[p]!==3)totals[zones[p]-1]+=km2;
  }
  const areas=new Map(sites.map(([id],i)=>[id,Math.round(totals[i])]));
  const provinces=sites.map(([id])=>globalThis.GameMapAdministration?.provinces[id]??id);
  const mesh=districtTrace(grid,zones,sites.length);
  return {...mesh,areas,grid,zones,provinces,provincePath:provinceLines(mesh.edges,provinces)};
 }

 // Build the dated atlas once, even for the mainland campaign. Use the
 // same neighbouring districts when joining fragments and smoothing coasts.
 function campaignAtlas(grid,lookup,extent,records,ids,chart,rim,atlas,epoch){
  const regional=globalThis.GameMapGeography.cities;
  const sites=ids.map(id=>[id,...(records[id]?.[0]??extent.fromBase(regional[id]))]);
  for(const id of Object.keys(chart.districts))sites.push([id,...records[id][0]]);
  if(rim)for(const id of Object.keys(rim.runs))sites.push([id,...extent.project(...rim.sites[id])]);
  const index=new Map(sites.map(([id],i)=>[id,i]));
  const shared=atlas&&globalThis.GameSurveyView?.districts(atlas,epoch,[...index.keys()]);
  if(shared){
   const provinces=sites.map(([id])=>globalThis.GameMapAdministration?.provinces[id]??id);
   return {mesh:{...shared,provinces,provincePath:provinceLines(shared.edges,provinces)},index,sites};
  }
  // Custom rosters may have no published mosaic. Never seed an offshore
  // island in the mainland relief. Preserve the original district codes.
  const mainland=sites.slice(0,ids.length).filter(([id])=>id!=='zhouhu'&&!globalThis.GameIndia?.sites[id]&&!globalThis.GameSilkRoad?.sites[id]);
  const survey=mainland
   .map(([id,x,y])=>[id,...(records[id]?extent.equalArea(...extent.inverse([x,y])):regional[id])]);
  const zones=partition(grid,survey,surveyHints(grid,survey));
  joinFragments(grid,zones,survey);
  if(mainland.length!==ids.length){
   const codes=[0,...mainland.map(([id])=>index.get(id)+1)];
   for(let p=0;p<zones.length;p++)zones[p]=codes[zones[p]];
  }
  // Dated GIS contours belong to the display atlas. The undated route
  // compiler continues to use the frozen road and coast survey.
  const boundaries=globalThis.GameMapAdministration?.survey;
  const mesh=worldDistricts(sites,{grid,zones},lookup(),boundaries?.frontier??chart.districts,ids.length,boundaries);
  return {mesh,index,sites};
 }

 // Expose only playable ids. A shared edge facing an omitted neighbour is
 // now an outside border, with exactly the curve used by the full atlas.
 function visibleDistricts({mesh,index},ids){
  const order=ids.map(id=>index.get(id));
  const codes=new Uint16Array(index.size+1);
  order.forEach((n,i)=>{codes[n+1]=i+1;});
  const edges=[],outer=[];
  for(const {a,b,d,ink} of mesh.edges){
   const u=codes[a+1],v=codes[b+1];
   if(u&&v)edges.push({a:u-1,b:v-1,d,ink});
   else if(u||v)outer.push({a:(u||v)-1,b:ids.length,d,ink});
  }
  for(const edge of mesh.outer)if(codes[edge.a+1])outer.push({...edge,a:codes[edge.a+1]-1,b:ids.length});
  const zones=new Uint16Array(mesh.zones.length);
  for(let p=0;p<zones.length;p++)zones[p]=codes[mesh.zones[p]];
  const provinces=order.map(i=>mesh.provinces[i]);
  const colours=districtColours(mesh);
  return {grid:mesh.grid,zones,edges,outer,provinces,provincePath:provinceLines(edges,provinces),
   hitPaths:mesh.hitPaths&&order.map(i=>mesh.hitPaths[i]),
   paths:order.map(i=>mesh.paths[i]),areas:new Map(ids.map(id=>[id,mesh.areas.get(id)])),
   colours:order.map(i=>colours[i])};
 }

 function projectedDistricts(mesh,survey,convert,projectAnchor){
  const edge=e=>({...e,d:convert(e.d),ink:e.ink&&{
   land:convert(e.ink.land),water:e.ink.water.map(p=>({...p,d:convert(p.d)}))
  }});
  return {...mesh,survey,projectAnchor,provincePath:convert(mesh.provincePath),paths:mesh.paths.map(convert),
   hitPaths:mesh.hitPaths?.map(convert),edges:mesh.edges.map(edge),outer:mesh.outer.map(edge)};
 }

 function campaignView(entry,ids,extent,wide){
  const same=sites=>sites?.length===ids.length&&ids.every((id,i)=>sites[i][0]===id);
  // Switching to the complete atlas must not evict the mainland view.
  if(wide&&same(entry.sites))return entry.mesh;
  if(!same(entry.visible)){
   entry.view=visibleDistricts(entry,ids);
   entry.visible=ids.map(id=>entry.sites[entry.index.get(id)]);
   entry.local=null;
  }
  if(wide)return entry.view;
  // The regional camera changes coordinates only. Land area and label
  // placement still use the atlas grid. Its curves use absolute M/L/Q/C.
  if(!entry.local){
   const local=xy=>extent.equalArea(...extent.inverse(xy)).map(n=>+n.toFixed(3));
   const convert=d=>d.replace(/(-?[\d.]+) (-?[\d.]+)/g,(_,x,y)=>local([+x,+y]).join(' '));
   entry.local=projectedDistricts(entry.view,entry.visible,convert,local);
  }
  return entry.local;
 }

 function geography(relief){
  // Keep only the three most recent immutable partitions. The cost raster,
  // projection and district tables are static assets, unlike live ownership.
  const meshes=new Map();
  function cached(key,build){
   let entry=meshes.get(key);
   if(entry)meshes.delete(key);
   else{
    entry=build();
    if(meshes.size>=3)meshes.delete(meshes.keys().next().value);
   }
   meshes.set(key,entry);
   return entry;
  }
  let grid,lookup,projection,chart,rim,admin,gis,atlas,curves,coasts;
  return (sites,world)=>{
   const extent=world.projection==='eqc'&&globalThis.GameMapExtent;
   grid??=unpack(relief);
   if(!extent&&(world.x||world.y||world.width!==grid.width*grid.step||world.height!==grid.height*grid.step))return null;
   if(projection!==globalThis.GameMapExtent||chart!==globalThis.GameWorldChart||rim!==globalThis.GameRimDistricts||
      admin!==globalThis.GameMapAdministration||gis!==globalThis.GameGISData||atlas!==globalThis.GameMapSurvey||
      curves!==globalThis.GameBorderCurves||coasts!==globalThis.GameCoasts){
    meshes.clear();lookup=null;projection=globalThis.GameMapExtent;chart=globalThis.GameWorldChart;
    rim=globalThis.GameRimDistricts;admin=globalThis.GameMapAdministration;gis=globalThis.GameGISData;atlas=globalThis.GameMapSurvey;
    curves=globalThis.GameBorderCurves;coasts=globalThis.GameCoasts;
   }
   const epoch=globalThis.GameMapRegistration?.epoch;
   const records=globalThis.GameGIS&&gis?.dates[epoch]?.sites;
   // A visible subset still uses the complete dated mosaic. Only unknown
   // seats (custom catalogs) require a new terrain partition.
   if(records&&chart?.districts){
    const ids=sites.map(([id])=>id);
    const edition=atlas?.dates[epoch];
    const farmSites=globalThis.GameSurveyView?.farms?.sites??{};
    const extras=ids.filter(id=>Object.hasOwn(farmSites,id));
    const original=extras.length?ids.filter(id=>!Object.hasOwn(farmSites,id)):ids;
    const registered=edition&&original.every(id=>Object.hasOwn(edition,id));
    const coreIds=keys=>keys.filter(id=>!chart.districts[id]&&!rim?.runs[id]);
    const custom=registered?null:coreIds(original);
    const key=registered&&!extras.length?epoch:JSON.stringify([epoch,custom,extras]);
    const entry=cached(key,()=>{
     // A founding can change the roster mid-campaign (e.g. Ruyin in
     // 222). Reuse the first matching survey for the districts alone.
     // Keep the opening's pins, headquarters and roads. Resolve once per
     // roster, not per redraw or change of owner.
     let date=epoch,core=custom??coreIds(Object.keys(edition));
     if(custom&&atlas){
      const live=new Set(custom);
      for(const id of ['zhouhu',...Object.keys(globalThis.GameIndia?.sites??{}),...Object.keys(globalThis.GameSilkRoad?.sites??{})])if(edition?.[id]!=null)live.add(id);
      for(const [stamp,row] of Object.entries(atlas.dates)){
       if(+stamp<=epoch)continue;
       const keys=coreIds(Object.keys(row));
       if(keys.length!==live.size||!keys.every(id=>live.has(id)))continue;
       date=+stamp;core=keys;break;
      }
     }
     const legacyLookup=()=>lookup??=worldLookup(grid,projection);
     return campaignAtlas(grid,legacyLookup,projection,extras.length?{...records,...farmSites}:records,
      core.concat(extras),chart,rim,atlas,date);
    });
    return campaignView(entry,ids,projection,extent);
   }
   // Standalone terrain tools and undated legacy maps have no GIS survey.
   const districts=extent&&chart?.districts;
   const cut=districts?sites.findIndex(([id])=>districts[id]):-1;
   const coreSites=cut<0?sites:sites.slice(0,cut);
   const regional=globalThis.GameMapRegistration?.regional??globalThis.GameMapGeography?.cities;
   const survey=extent?coreSites.map(([id])=>[id,...regional[id]]):coreSites;
   const entry=cached(JSON.stringify(survey),()=>{
    const zones=partition(grid,survey,surveyHints(grid,survey));
    if(grid.cellKm2)joinFragments(grid,zones,survey);
    const mesh=grid.cellKm2?districtTrace(grid,zones,survey.length):trace(grid,zones,survey.length);
    const provinces=survey.map(([id])=>admin?.provinces[id]);
    return {core:{...mesh,zones,grid,areas:landAreas(grid,zones,survey),provinces,
     provincePath:provinceLines(mesh.edges,provinces)}};
   });
   const {core}=entry;
   if(!extent)return core;
   if(cut>=0){
    // Expanded districts trace their own outlines. Convert the base SVG
    // paths only when the projected core itself is requested.
    const extra=JSON.stringify(sites.slice(cut));
    if(entry.extra!==extra){
     lookup??=worldLookup(grid,extent);
     entry.expanded=worldDistricts(sites,core,lookup,districts,cut);
     entry.extra=extra;
    }
    return entry.expanded;
   }
   entry.wide??=projectedDistricts(core,survey,extent.convert,extent.fromBase);
   return entry.wide;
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
 function borders(edges,owners,outer=[]){
  let frontier='',internal='';
  for(const {a,b,d} of edges){
   if(owners[a]===owners[b])continue;
   if(owners[a]==='neutral'||owners[b]==='neutral')frontier+=d;
   else internal+=d;
  }
  for(const {a,d} of outer)if(owners[a]&&owners[a]!=='neutral')frontier+=d;
  return {frontier,internal};
 }

 // Label each connected holding separately. Ownership includes inland water,
 // but the centre of the text must be dry. A wide rectangle can fit between
 // county seats even where the old square-clearance test failed.
 function titleSites({grid,zones,areas},sites,owners,names=[],seats=null){
  const {width:w,height:h,step,ox=0,oy=0}=grid;
  const byOwner=new Map(),code=new Uint16Array(sites.length+1);
  sites.forEach((_,i)=>{
   const side=owners[i];
   if(!side||side==='neutral')return;
   if(!byOwner.has(side))byOwner.set(side,byOwner.size+1);
   code[i+1]=byOwner.get(side);
  });
  if(!byOwner.size)return [];
  const region=new Int32Array(zones.length),queue=new Int32Array(zones.length);
  const groups=[null],blocked=new Uint8Array(zones.length);
  // Distribute each surveyed district's land area across its dry title bins.
  // A large, sparsely settled district must not count as just one city.
  const mass=new Float64Array(code.length);
  for(let p=0;p<zones.length;p++){
   const zone=zones[p];
   region[p]=-code[zone];
   if(zone&&grid.costs[p]!==3)mass[zone]++;
  }
  for(let i=1;i<mass.length;i++)if(mass[i])mass[i]=(areas?.get(sites[i-1][0])||mass[i]*step*step*12)/mass[i];
  function visit(k,side,n){
   if(region[k]===side){region[k]=groups.length;queue[n++]=k;}
   return n;
  }
  // A district can span multiple land masses. Allocate its surveyed area
  // to each connected part before choosing the centre and local font size.
  for(let p=0;p<region.length;p++){
   const side=region[p];
   if(side<0){
    const i=zones[p]-1;
    let n=visit(p,side,0),sx=0,sy=0,total=0;
    for(let j=0;j<n;j++){
     const k=queue[j],col=k%w;
     if(grid.costs[k]!==3){
      const weight=mass[zones[k]];
      sx+=weight*(col+.5);sy+=weight*(Math.floor(k/w)+.5);total+=weight;
     }
     if(col)n=visit(k-1,side,n);
     if(col+1<w)n=visit(k+1,side,n);
     if(k>=w)n=visit(k-w,side,n);
     if(k+w<region.length)n=visit(k+w,side,n);
    }
    groups.push({i,count:0,area:Math.round(total*1000)/1000,cols:Math.max(2,[...(names[i]||'')].length),
     x:total?sx/total:0,y:total?sy/total:0,cells:n});
   }
  }
  for(const [i,[,u,v]] of sites.entries()){
   const x=(u-ox)/step,y=(v-oy)/step,p=Math.floor(y)*w+Math.floor(x);
   const g=groups[region[p]];
   if(g&&code[i+1]===code[g.i+1]){
    g.count++;
    // Prefer a clear title, but do not lose the only fitting rectangle
    // on a small island. A connected part has at most one headquarters.
    if(seats?.get(owners[i])===sites[i][0])g.capital={x,y};
   }
   // At the overview scale even large realms use miniature forts. Reserving
   // close-up flag sizes here displaced whole titles into the hinterland.
   const small=g&&g.cells*step*step<5800;
   const [left,right,up,down]=grid.ox==null?[9,11,15,8]:small?[3,4,6,3]:[2,2,4,2];
   const a=Math.max(0,Math.floor(x-left/step)),b=Math.min(w,Math.ceil(x+right/step));
   for(let row=Math.max(0,Math.floor(y-up/step));row<Math.min(h,Math.ceil(y+down/step));row++)
    blocked.fill(1,row*w+a,row*w+b);
  }
  const ordinaryMax=50,largeLength=1.30,largeBreadth=1.25;
  for(let i=1;i<groups.length;i++){
   const g=groups[i];
   if(!g.area)continue;
   g.target=Math.floor(Math.min(72,8+Math.sqrt(g.area)*.032));
   g.preferred=g.target*(g.target>ordinaryMax ? .90 : .72);
  }
  // A large title also needs room for the overview's visual scale. Keep
  // the ordinary fit in narrow gaps instead of shrinking other realms.
  function fit(g,length,breadth){
   const normal=Math.min(length/(g.cols*1.09),breadth/1.17)*step;
   if(g.target<=ordinaryMax||normal<=ordinaryMax)return Math.min(g.target,Math.floor(normal));
   const large=Math.min(length/(g.cols*largeLength),breadth/largeBreadth)*step;
   return Math.max(ordinaryMax,Math.min(g.target,Math.floor(large)));
  }
  // Project the land centroid onto the range of legal text centres.
  // A full-size fit at the centroid always wins. Let the font shrink a
  // little before pushing it away, but keep a legible minimum in tight areas.
  function consider(g,left,right,top,bottom,size,vertical){
   const penalty=1.3*(g.target-size)+6*Math.max(0,g.preferred-size)+(vertical?5:0);
   if(g.best&&penalty>=g.best.score)return;
   const length=g.cols*(size>ordinaryMax?largeLength:1.09),breadth=size>ordinaryMax?largeBreadth:1.17;
   const half=size/(2*step),dx=half*(vertical?breadth:length),dy=half*(vertical?length:breadth);
   let cx=Math.max(left+dx,Math.min(g.x,right-dx));
   let cy=Math.max(top+dy,Math.min(g.y,bottom-dy));
   if(grid.costs[Math.floor(cy)*w+Math.floor(cx)]===3){
    // For a river under the centre, check the immediately adjacent dry
    // bins before accepting the centre of a more distant clear rectangle.
    const x=Math.floor(cx),y=Math.floor(cy);
    cx=(left+right)/2;cy=(top+bottom)/2;
    let closest=grid.costs[Math.floor(cy)*w+Math.floor(cx)]===3?Infinity:(cx-g.x)**2+(cy-g.y)**2;
    for(let b=y-1;b<=y+1;b++)for(let a=x-1;a<=x+1;a++){
     if(a+.5<left+dx||a+.5>right-dx||b+.5<top+dy||b+.5>bottom-dy||grid.costs[b*w+a]===3)continue;
     const d=(a+.5-g.x)**2+(b+.5-g.y)**2;
     if(d<closest){closest=d;cx=a+.5;cy=b+.5;}
    }
    if(!Number.isFinite(closest))return;
   }
   const distance=step*Math.hypot(cx-g.x,cy-g.y);
   const cap=g.capital;
   const crowded=cap&&cx+dx>cap.x-19/step&&cx-dx<cap.x+10/step&&
    cy+dy>cap.y-19/step&&cy-dy<cap.y+6/step;
   const score=distance+penalty+(crowded?26:0);
   if(!g.best||score<g.best.score)g.best={i:g.i,x:ox+cx*step,y:oy+cy*step,
    size,area:g.area,score,vertical};
  }
  // Enumerate maximal clear rectangles in linear time with a monotone stack.
  const heights=new Int32Array(w),stack=new Int32Array(w);
  for(let y=0;y<h;y++){
   let n=0,start=0;
   for(let x=0;x<=w;x++){
    const p=y*w+x,id=x===w?0:region[p],g=groups[id];
    const height=g&&!blocked[p]?1+(y&&region[p-w]===id?heights[x]:0):0;
    const change=x>0&&region[p-1]!==id;
    while(n&&(change||heights[stack[n-1]]>=height)){
     const top=stack[--n],rows=heights[top],lo=n?stack[n-1]+1:start;
     const group=groups[region[y*w+top]];
     if(group.best?.score===0)continue;
     const width=x-lo,horizontal=fit(group,width,rows);
     if(horizontal>=8)consider(group,lo,x,y+1-rows,y+1,horizontal,false);
     if(grid.ox!=null&&horizontal<8&&rows>width){
      const upright=fit(group,rows,width);
      if(upright>=8)consider(group,lo,x,y+1-rows,y+1,upright,true);
     }
    }
    if(change)start=x;
    if(x<w){
     heights[x]=height;
     if(height)stack[n++]=x;
     else start=x+1;
    }
   }
  }
  return groups.slice(1).filter(g=>g.area&&g.best&&(g.count>=2||grid.ox!=null)).map(g=>g.best);
 }
 // A province is a cartographic grouping of autonomous seats. It can
 // never issue orders, acquire a headquarters, or enter faction diplomacy.
 const authorities={
  court:['朝廷直轄','朝廷直轄'],official:['地方漢官','地方の漢官'],
  volunteer:['地方義軍','地方義勇軍'],yellow:['黃巾占領區','黄巾占領地'],
  tribe:['獨立部族','独立部族']
 };
 function authority(catalog,id,owner){
  const history=catalog?.city_history;
  const seat=history?.[id]?.authority_184;
  if(seat&&seat.owner===owner)return seat.kind;
  if(history?.henan?.authority_184){
   if(id==='xiyu'&&owner==='han')return 'official';
   if(owner==='south_xiongnu'||owner?.startsWith('realm_'))return 'tribe';
  }
  return '';
 }
 function districtOwner(catalog,id,owner){
  const seat=catalog?.city_history?.[id]?.authority_184;
  return owner==='neutral'&&seat?.owner===owner&&seat.region?'district:'+seat.region:owner;
 }
 const prefectureTints={'幽州':'#618eab','冀州':'#729b8a','青州':'#59928e','徐州':'#799e81',
  '兗州':'#819f90','豫州':'#718dab','并州':'#768fa0','涼州':'#6e9a97','荊州':'#528783',
  '揚州':'#699989','益州':'#6484a1','交趾':'#719e96','朱崖':'#b38063','夷洲':'#b38063'};
 const colour=(owner,catalog)=> {
  if(owner?.startsWith('district:'))return prefectureTints[owner.slice(9)]||'#769389';
  const value=catalog.faction_colors?.[owner]||catalog.map_presentation?.colors?.[owner];
  if(root?.GameMapLandscape)return root.GameMapLandscape.pigment(owner,value);
  return owner==='neutral'?'#888d82':/^#[0-9a-f]{6}$/i.test(value)?value:'#ab9883';
 };
 // Shared by the map and the 20px legend. No per-city SVG paint servers.
 const crown=`<g stroke-linejoin="round" stroke-linecap="round">
  <path fill="#bd711f" stroke="#251409" stroke-width="2.3" d="M-8 8L-9 1-10.7-5.4-6.6-3.5-5.2-7.3-2.8-7.9 0-10.7 2.8-7.9 5.2-7.3 6.6-3.5 10.7-5.4 9 1 8 8Q0 10-8 8Z"/>
  <path fill="#f4c363" d="M-8 7Q0 6 8 7V8Q0 9.6-8 8Z"/>
  <path fill="#672216" stroke="#ffe49a" stroke-width="1.3" d="M-6.6 1-5-6.5Q0-9.3 5-6.5L6.6 1Z"/>
  <path fill="#f4b73f" d="M-10.8-5.4Q-4.8-4.1-2 1L-8.5 2ZM10.8-5.4Q4.8-4.1 2 1L8.5 2ZM-2.2-7.8 0-10.4 2.2-7.8 1.2.3H-1.2Z"/>
  <path fill="#a95816" d="M0-10.4 2.2-7.8 1.2.3H0ZM-10-4.5-3 .6-7 1ZM10-4.5 3 .6 7 1Z"/>
  <path fill="none" stroke="#fff2bb" stroke-width="1.3" d="M-10-5Q-5-3.4-3 .5M10-5Q5-3.4 3 .5M0-9.3V-4"/>
  <path fill="#ffe294" stroke="#532609" stroke-width="1" d="M-9 1Q0-2 9 1L8.3 8Q0 6 -8.3 8Z"/>
  <path fill="#b66a21" d="M-8.2 7Q0 5.2 8.2 7V8Q0 6-8.2 8Z"/>
  <path fill="#fff2bb" d="M-8.5 1.2Q0-1.5 8.5 1.2L8.3 2Q0 .2-8.3 2Z"/>
  <path fill="#9b2919" d="M-7.3 2.3Q0 .4 7.3 2.3L7 5.6Q0 4-7 5.6Z"/>
  <path fill="#ffe49a" d="M-6.6 4-5.6 3-4.6 4-5.6 5ZM6.6 4 5.6 3 4.6 4 5.6 5Z"/>
  <path fill="#116459" stroke="#ffdf86" stroke-width="1.6" d="M0-1 3.5 3 0 7-3.5 3Z"/>
  <path fill="#38a08a" d="M0 .4 2.4 3 0 5.6Z"/>
  <path fill="#c6fff1" d="M0 .4 1.4 2.2-1.6 3Z"/>
 </g>`;
 const conflict='<circle r="10" fill="#982f20" stroke="#ffdd91" stroke-width="2"/><path d="M-5-5 5 5M5-5-5 5M-6 3-3 6M3 6 6 3" fill="none" stroke="white" stroke-width="2"/>';

 function outlines(mesh,owners){
  return borders(mesh.edges,owners,mesh.outer);
 }
 // Cut the faint underlays only on actual faction borders. The same
 // city and province lines must reappear when both banks change hands.
 const shoreInk=new WeakMap();
 function borderInk(mesh,owners){
  const cached=shoreInk.get(mesh);
  if(cached&&cached.owners.length===owners.length&&cached.owners.every((o,i)=>o===owners[i]))return cached;
  const cities=new Map(),water=[],sides=[];
  let solid='';
  function side(e,other){
   let d=e.d;
   if(owners[e.a]!==other){
    if(e.ink){
     d=e.ink.land;
     water.push(...e.ink.water);
     cities.set(e.a,'');
     if(e.b<mesh.paths.length)cities.set(e.b,'');
    }
    solid+=d;
   }
   sides.push({a:e.a,b:e.b,d});
  }
  for(const e of mesh.edges)side(e,owners[e.b]);
  for(const e of mesh.outer)side(e,'neutral');
  for(const {a,b,d} of sides){
   if(cities.has(a))cities.set(a,cities.get(a)+d);
   if(cities.has(b))cities.set(b,cities.get(b)+d);
  }
  const provinces=cities.size&&mesh.provinces?provinceLines(sides,mesh.provinces):mesh.provincePath;
  const ink={owners:owners.slice(),solid,water,cities,provinces};
  shoreInk.set(mesh,ink);
  return ink;
 }
 function realmStrokes(mesh,owners,riverSections){
  const {solid,water,cities,provinces}=borderInk(mesh,owners);
  let river='',covered='';
  for(const part of water){
   if(riverSections&&part.keys.some(key=>riverSections.has(key)))covered+=part.d;
   else river+=part.d;
  }
  return {solid,river,covered,cities,provinces};
 }
 function paintAreas(group,mesh,sites,owners,colours,targets,escape,opening,riverSections){
  const {solid,river,covered,cities,provinces}=realmStrokes(mesh,owners,riverSections);
  const patches=[],hatching=[],hits=[];
  mesh.paths.forEach((path,i)=>{
   const id=escape(sites[i][0]);
   const separate=cities.has(i);
   patches.push(`<path data-territory="${id}" data-faction="${escape(owners[i])}" fill="${colours[i]}" d="${path}"${separate?' class="realm-split"':''}/>`);
   if(separate)patches.push(`<path class="realm-bank" d="${cities.get(i)}"/>`);
   if(opening&&mesh.hitPaths)hits.push(`<path data-realm-hit="${id}" fill="transparent" d="${mesh.hitPaths[i]}"/>`);
   if(targets.has(sites[i][0]))hatching.push(`<path data-disputed="${id}" fill="url(#realm-stripes)" d="${path}"/>`);
  });
  group.innerHTML=`<defs><mask id="realm-channel-cut" maskUnits="userSpaceOnUse" x="-4096" y="-4096" width="8192" height="8192">
    <rect x="-4096" y="-4096" width="8192" height="8192" fill="white"/>
    <path d="${covered}" stroke="black" stroke-width=".26" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
   </mask><pattern id="realm-stripes" width="12" height="12" patternUnits="userSpaceOnUse" patternTransform="rotate(38)">
    <rect width="5" height="12" fill="#ff4321" fill-opacity=".74"/><path d="M5 0V12" stroke="#ffdf9f" stroke-width="2"/>
   </pattern><path id="realm-border" d="${solid}" vector-effect="non-scaling-stroke"/></defs>
   <g class="realm-tints">${patches.join('')}</g>${hatching.join('')}${hits.join('')}
   <path class="province-borders" d="${provinces}"/>
   <path class="realm-river" d="${river}"/>
   <path class="realm-river covered" d="${covered}"/>
   <use class="realm-halo" href="#realm-border"/><use class="realm-case" href="#realm-border"/><use class="realm-rim" href="#realm-border"/>`;
 }

 // Use shared edges rather than ownership. Even two districts of one
 // faction need distinct tints. Start with the most constrained districts.
 function districtColours({paths,edges,colours:fixed}){
  if(fixed)return fixed;
  const palette=['#ffae72','#59c6cc','#ed879b','#a1d184','#bba0ed','#f6d267','#80afea','#e093c4'];
  const neighbours=paths.map(()=>[]),colours=[];
  for(const {a,b} of edges){neighbours[a].push(b);neighbours[b].push(a);}
  const order=paths.map((_,i)=>i).sort((i,j)=>neighbours[j].length-neighbours[i].length);
  for(const i of order){
   const taken=new Set(neighbours[i].map(j=>colours[j]));
   let k=0;
   while(taken.has(palette[(i+k)%palette.length])&&k<palette.length)k++;
   colours[i]=k<palette.length?palette[(i+k)%palette.length]:'hsl('+i*137.5+' 62% 68%)';
  }
  return colours;
 }

 function create(relief){
  const geometry=geography(relief);
  let last,layer,marks,mesh,signature,domain,anchors,titleBoxes=[],enabled=true;
  function status({game,catalog,revision}){
   if(last?.game!==game||last?.catalog!==catalog||last?.revision!==revision){
    last={game,catalog,revision,seats:headquarters(game,catalog),targets:contested(game)};
   }
   return last;
  }
  let sections;
  function reset(){sections=null;titleBoxes=[];last=layer=marks=mesh=signature=domain=anchors=null;enabled=true;}
  function paint(context){
   const {stage,game,catalog,world,active,position,escape}=context;
   const host=stage.querySelector('#realm-areas'),pins=stage.querySelector('#realm-marks');
   stage.dataset.realms='off';
   if(!host||!pins||(!enabled&&!context.opening))return;
   // The chooser has no live game, contested destinations or headquarters badges.
   const {seats,targets}=context.opening?{seats:new Map(),targets:new Set()}:status(context);
   const sites=active.map(c=>[c.id,...position(c)]);
   const shape=geometry(sites,world);
   if(!shape)return;
   const owners=sites.map(([id])=>districtOwner(catalog,id,
    context.opening?(context.opening[id]||'neutral'):game.cities[id].owner));
   const colours=owners.map(owner=>colour(owner,catalog));
   const labels=sites.map(([id],i)=>owners[i]==='neutral'?'':context.owner(id));
   const ownership=JSON.stringify([owners,labels,[...seats]]);
   if(mesh!==shape||domain!==ownership){
    anchors=titleSites(shape,shape.survey??sites,owners,labels,seats);
    if(shape.survey)anchors=anchors.map(a=>{
     const [x,y]=shape.projectAnchor([a.x,a.y]);
     return {...a,x,y};
    });
    titleBoxes=anchors.map(({i,x,y,size,vertical})=>{
     const breadth=size*.75,length=([...labels[i]].length+.15)*size*.69;
     return {position:[x,y],radius:vertical?length:breadth,halfWidth:vertical?breadth:length};
    });
    domain=ownership;
   }
   const names=anchors.map(({i})=>labels[i]);
   const key=JSON.stringify([ownership,colours,names,[...targets],!!context.opening,!!context.observeRealm]);
   const activeRivers=globalThis.GameMapRegistration?.gis?.riverSections;
   if(mesh!==shape||key!==signature||sections!==activeRivers){
    sections=activeRivers;
    // Build detached once. A date/focus-only scene replacement can reattach
    // the groups without parsing every border or projecting any grid cells.
    layer=host.cloneNode(false);marks=pins.cloneNode(false);
    const titles=anchors.map(({i,x,y,size,area,vertical},j)=>{
     const label=names[j];
     return `<text class="realm-title"${vertical?' writing-mode="vertical-rl" text-orientation="upright"':''} data-realm-area="${area}" data-realm-title="${escape(owners[i])}" x="${x}" y="${y}" text-anchor="middle" dominant-baseline="central" font-size="${size}" color="${colours[i]}">${escape(label)}</text>`;
    }).join('');
    paintAreas(layer,shape,sites,owners,colours,targets,escape,context.opening||context.observeRealm,sections);
    marks.innerHTML=titles+sites.map(([id,x,y],i)=>{
     const base=seats.get(owners[i])===id;
     return (base?`<g data-headquarters="${escape(id)}" transform="translate(${x-11} ${y-11}) scale(.6)">${crown}</g>`:'')+
      (targets.has(id)?`<g data-contested="${escape(id)}" transform="translate(${x+16} ${y-7})">${conflict}</g>`:'');
    }).join('');
    if(context.observeRealm){
     layer.querySelectorAll(shape.hitPaths?'[data-realm-hit]':'[data-territory]').forEach(n=>n.classList.add('selectable-realm'));
     marks.querySelectorAll('[data-realm-title]').forEach(n=>n.classList.add('selectable-realm'));
    }
    mesh=shape;signature=key;
   }
   // Rebind on each snapshot. Picking a territory must not issue an order.
   if(context.observeRealm)layer.onclick=marks.onclick=e=>{
    if(context.suppress?.(e))return;
    const row=e.target.closest('.selectable-realm')?.dataset;
    if(row)context.observeRealm(row.realmHit||row.territory,row.realmTitle);
   };
   if(host!==layer)host.replaceWith(layer);
   if(pins!==marks)pins.replaceWith(marks);
   stage.dataset.realms='on';
  }

  function list(context,city,t){
   const {game,catalog,active,owner,escape}=context;
   const {seats,targets}=status(context),groups=new Map(),kinds=new Map(),counts=new Map();
   for(const {id} of active){
    const side=game.cities[id].owner,key=districtOwner(catalog,id,side);
    const kind=authority(catalog,id,side);
    if(kind){
     kinds.set(id,kind);
     counts.set(kind,(counts.get(kind)||0)+1);
    }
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
     const kind=kinds.get(id);
     const category=kind==='tribe'&&key.startsWith('realm_')
      ?t('域外政權','域外政権'):kind?t(...authorities[kind]):'';
     const tags=[hq?base:'',attack?battle:'',neutral?owner(id):'',category].filter(Boolean).join(' · ');
     return `<button type="button" data-locate="${escape(id)}"${kind?` data-authority="${kind}"`:''}${hq?' data-seat':''}${attack?' data-conflict':''}><span>${escape(city(id))}</span><b>${escape(tags)}</b></button>`;
    });
    const hue=colour(key,catalog);
    const flag=root?.GameMapLandscape?.banner(hue,neutral?'':key.startsWith('district:')?(kinds.get(ids[0])==='official'?'漢':''):context.standard?.(key)||name)||`<i style="background:${hue}"></i>`;
    return `<section><h3>${flag}${escape(name)} · ${ids.length}</h3>${rows.join('')}</section>`;
   });
   const filters=counts.size?`<div class="authority-filters">${Object.entries(authorities).map(([kind,pair])=>
    `<button type="button" data-kind="${kind}" aria-pressed="false">${t(...pair)} ${counts.get(kind)||0}</button>`).join('')}</div>
    <p>${t('按開局管治分類。地方漢官分州標示，各郡錢糧獨立。獨立部族含域外政權。','開始時の統治区分。地方の漢官は州ごとに表示し、各郡の財政は独立。独立部族には域外政権も含みます。')}</p>`:'';
   return `<div class="realm-options">
    <div><button type="button" data-realm-toggle aria-pressed="${enabled}">${t('疆域著色','領域表示')}</button>
     <button type="button" data-only="seat" aria-pressed="false">${icon(crown)}${base} ${seats.size}</button>
     <button type="button" data-only="conflict" aria-pressed="false" ${targets.size?'':'disabled'}>${icon(conflict)}${battle} ${targets.size}</button></div>
    ${filters}${root?.GameMapLandscape?.legend(context.language==='ja')||''}
    <p>${t('勢力界線沿領地外緣、海岸與相鄰勢力描繪。郡界按地形推估，斜紋標示可見的進攻目標。','勢力境界は領土の外縁・海岸・隣接勢力との境を示します。郡界は地形から推定し、確認済みの攻撃目標は斜線で示します。')}</p>
   </div><div class="topic-rows realm-rows">${sections.join('')}</div>`;
  }
  function control(button,modal,context){
   if(button.hasAttribute('data-realm-toggle')){
    enabled=!enabled;
    button.setAttribute('aria-pressed',String(enabled));paint(context);
    return true;
   }
   const filter=button.dataset.only,kind=button.dataset.kind;
   if(!filter&&!kind)return false;
   const rows=modal.querySelector('.realm-rows');
   const selected=kind&&rows.dataset.kind!==kind?kind:'';
   rows.dataset.kind=selected;
   for(const btn of modal.querySelectorAll('button[data-kind]'))btn.setAttribute('aria-pressed',String(btn.dataset.kind===selected));
   for(const row of rows.querySelectorAll('button[data-locate]'))row.hidden=!!selected&&row.dataset.authority!==selected;
   for(const group of rows.querySelectorAll('section'))group.hidden=!!selected&&!group.querySelector('button:not([hidden])');
   rows.dataset.only=!filter||rows.dataset.only===filter?'':filter;
   for(const btn of modal.querySelectorAll('button[data-only]'))btn.setAttribute('aria-pressed',String(btn.dataset.only===rows.dataset.only));
   modal.scrollTop=0;
   return true;
  }
  // Scenario inspection and the campaign population layer share one mesh.
  function districts({active,position,world}){
   return geometry(active.map(c=>[c.id,...position(c)]),world);
  }
  function areas(context){return districts(context)?.areas;}
  return {status,paint,reset,list,control,areas,districts,titleBoxes:()=>titleBoxes};
 }
 const api={authority,authorities,districtOwner,unpack,seed,partition,trace,surveyHints,provinceLines,geography,titleSites,headquarters,contested,borders,outlines,realmStrokes,districtColours,create};
 if(typeof module==='object'&&module.exports)module.exports=api;
 if(root)root.GameMapRealms=api;
})(typeof window==='object'?window:null);
