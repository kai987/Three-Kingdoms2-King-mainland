/* Apply the offline display survey once. Canonical route IDs and save coordinates
 * remain the inputs to the journey compiler, including orders already in transit. */
'use strict';
(function(root){
 const atlas=root.GameMapGeography,base=root.GameMapRegistration;
 const {projection,paths,anchors,table,cities}=atlas;
 const rad=Math.PI/180,phi=projection.lat*rad,s=Math.sin(phi),c=Math.cos(phi);
 function project(lon,lat){
  const axis=(lon-projection.lon)*rad,n=lat*rad;
  const k=projection.units*projection.radius*Math.sqrt(2/(1+s*Math.sin(n)+c*Math.cos(n)*Math.cos(axis)));
  return [projection.origin[0]+k*Math.cos(n)*Math.sin(axis),
          projection.origin[1]-k*(c*Math.sin(n)-s*Math.cos(n)*Math.cos(axis))];
 }
 // Node's geographic bridge survey uses the same overlays as the browser.
 if(typeof module==='object'&&module.exports)require('./land-chart.js');
 const roads=root.GameLandChart;
 const frontier=root.GameWorldChart;
 for(const [id,ll] of Object.entries(frontier?.sites||{})){
  cities[id]=project(...ll).map(n=>+n.toFixed(3));
 }
 function point(pair){
  if(pair[0]>=2000)return project(72+(pair[0]-2000)/26,50-pair[1]/30).map(n=>+n.toFixed(3));
  const known=anchors[pair.join(' ')];
  if(known)return known;
  const [x,y]=pair;
  const i=Math.max(0,Math.min(table[0].length-2,Math.floor(x/16)));
  const j=Math.max(0,Math.min(table.length-2,Math.floor(y/16)));
  const u=x/16-i,v=y/16-j;
  return [0,1].map(k=>Math.round(100*((1-v)*((1-u)*table[j][i][k]+u*table[j][i+1][k])+
                v*((1-u)*table[j+1][i][k]+u*table[j+1][i+1][k])))/100);
 }
 // Short leader lines keep the six clickable wharf signs clear of castle
 // centres. The berth itself remains at the surveyed river junction.
 const wharfOffsets={badong:[-14,0],cangwu:[22,0],nanhai:[0,22],dongjun:[13,-13]};
 function wharf(node){
  const berth=point(node.position),[dx,dy]=wharfOffsets[node.anchor]??[0,0];
  return {...node,berth,position:[berth[0]+dx,berth[1]+dy]};
 }
 const position=city=>cities[city.id]??point(base.position(city));
 // Keep the previous density reference so reducing the sprite width
 // does not inadvertently enlarge crowded cities at close zoom.
 const markerScale=.52,densityScale=.76;
 function layout(cities){
 const neighbors=new Map(),buckets=new Map();
 for(const [id,[x,y]] of Object.entries(cities)){
  const col=Math.floor(x/42),row=Math.floor(y/42);
  neighbors.set(id,[]);
  for(let i=col-1;i<=col+1;i++)for(let j=row-1;j<=row+1;j++){
   for(const other of buckets.get(i+':'+j)??[]){
    const [u,v]=cities[other];
    if(Math.abs(x-u)>=42||Math.abs(y-v)>=42)continue;
    neighbors.get(id).push(other);
    neighbors.get(other).push(id);
   }
  }
  const key=col+':'+row;
  if(!buckets.has(key))buckets.set(key,[]);
  buckets.get(key).push(id);
 }
 const iconScale=()=>markerScale;
 // Clip each overlapping square at the perpendicular bisectors. SVG draw
 // order must never decide which castle owns a point at its own centre.
 function hitPolygon(id,active){
  const others=neighbors.get(id)?.filter(k=>active.has(k));
  if(!others?.length)return '';
  const [x,y]=cities[id];
  let poly=[[-21,-21],[21,-21],[21,21],[-21,21]];
  for(const other of others){
   const [u,v]=cities[other],dx=u-x,dy=v-y;
   const side=([a,b])=>dx*(a-dx/2)+dy*(b-dy/2);
   const clipped=[];
   for(let i=0;i<poly.length;i++){
    const a=poly[i],b=poly[(i+1)%poly.length],da=side(a),db=side(b);
    if(da<=0)clipped.push(a);
    if(da*db<0)clipped.push(a.map((p,k)=>p+(b[k]-p)*da/(da-db)));
   }
   poly=clipped;
  }
  return poly.map(([a,b])=>(x+a).toFixed(3)+','+(y+b).toFixed(3)).join(' ');
 }
 return {iconScale,hitPolygon};
 }
 function markers(active,point,profiles,sites){
  // One spatial index per rendered scene. Only pairs within two hit radii
  // can collide after a displacement. Work on copies, never on the atlas.
  const coords={},width={},bins=new Map(),pairs=[];
  for(const city of active){
   const id=city.id,[x,y]=point(city),cx=Math.floor(x/90),cy=Math.floor(y/90);
   coords[id]=[x,y];
   width[id]=({giant:44,large:38}[profiles[id]?.tier]||31)*densityScale;
   for(let i=cx-1;i<=cx+1;i++)for(let j=cy-1;j<=cy+1;j++){
    for(const other of bins.get(i+':'+j)||[]){
     const [u,v]=coords[other];
     if(Math.abs(x-u)<90&&Math.abs(y-v)<90)pairs.push([id,other]);
    }
   }
   const key=cx+':'+cy;
   if(!bins.has(key))bins.set(key,[]);
   bins.get(key).push(id);
  }
  // Reuse the existing candidate pairs before marker displacement. The
  // close-view scale never alters a surveyed point or its pick polygon.
  const spacing=new Map(active.map(c=>[c.id,1.09]));
  for(const [a,b] of pairs){
   const dx=coords[a][0]-coords[b][0],dy=coords[a][1]-coords[b][1];
   const ratio=Math.hypot(dx,dy*1.3)/((width[a]+width[b])/2);
   const size=Math.max(.73,Math.min(1.09,.43+.43*ratio));
   spacing.set(a,Math.min(spacing.get(a),size));
   spacing.set(b,Math.min(spacing.get(b),size));
  }
  // The offline fit accounts for both neighbouring walls and shorelines.
  // A second unconstrained collision pass here would push forts back into water.
  if(sites)return {point:c=>sites.positions[c.id]??coords[c.id],spacing,hitPolygon:sites.hitPolygon};
  for(let n=0;n<16;n++){
   let moved=false;
   for(const [a,b] of pairs){
    const u=coords[a],v=coords[b],dx=u[0]-v[0],dy=u[1]-v[1];
    const gap=(width[a]+width[b])/2+1;
    const x=gap-Math.abs(dx),y=gap*.78-Math.abs(dy);
    if(x<.05||y<.05)continue;
    const k=x<y?0:1,step=(k?y:x)*Math.sign(u[k]-v[k]||1)/2;
    u[k]+=step;v[k]-=step;moved=true;
   }
   if(!moved)break;
  }
  for(const p of Object.values(coords))for(let i=0;i<2;i++)p[i]=+p[i].toFixed(3);
  return {point:city=>coords[city.id],spacing,hitPolygon:layout(coords).hitPolygon};

 }
 const drawn=new Map();
 const write=pts=>'M'+pts.map(p=>p.join(' ')).join('L');
 // Replace only the displayed water geometry. Saved endpoints, cost and
 // reach IDs stay on the canonical survey. Reverse paths share every bend.
 // Register dated estuaries last so the old seaward leg cannot mask a new mouth.
 for(const [key,pts] of Object.entries({...paths,...roads.paths,...frontier?.coast,...root.GameRiverCurves})){
  const [a,b]=key.split(':');
  drawn.set(key,write(pts));
  drawn.set(b+':'+a,write(pts.slice().reverse()));
 }
 // Both the route preview and map use these registered geographic legs.
 for(const [a,b,parts] of root.GameCanalLines||[]){
  for(const [i,points] of parts.entries()){
   const channel=i===1&&root.GameCanalArt?.[a+':'+b];
   const line=channel?channel.line:points.map(p=>project(...p).map(n=>+n.toFixed(3)));
   if(i===0)line[0]=cities[a];
   if(i===parts.length-1)line[line.length-1]=cities[b];
   for(const [u,v,pts] of [[points[0],points.at(-1),line],[points.at(-1),points[0],line.slice().reverse()]]){
    drawn.set(u.join(' ')+':'+v.join(' '),write(pts));
   }
  }
 }
 // Same static survey for opening, inspection, march preview and reverse travel.
 let registered=false;
 function registerWorld(pack){
  if(registered||!pack)return;
  for(const row of [...pack.regional_roads,...pack.sea_routes,...(pack.archived_roads||[])]){
   for(const [i,{points}] of row.draw.entries()){
    const line=roads.frontier[row.id+'/'+i]?.slice()??points.map(point);
    if(i===0)line[0]=cities[row.from];
    if(i===row.draw.length-1)line[line.length-1]=cities[row.to];
    const a=points[0].join(' '),b=points.at(-1).join(' ');
    drawn.set(a+':'+b,write(line));
    drawn.set(b+':'+a,write(line.slice().reverse()));
   }
  }
  registered=true;
 }
 function stroke(piece){
  if(!piece)return '';
  const ends=/^M([\d.]+ [\d.]+).*?[LQ ]([\d.]+ [\d.]+)$/.exec(piece);
  const known=ends&&drawn.get(ends[1]+':'+ends[2]);
  if(known)return known;
  // A non-catalogue line (such as a temporary map annotation).
  return piece.replace(/([\d.]+) ([\d.]+)/g,(_,x,y)=>point([+x,+y]).join(' '));
 }
 const convert=d=>d.split(/(?=M)/).map(stroke).join('');
 const path=(d,to)=>convert(base.path(d,to));
 const bed=d=>convert(base.bed(d));
 function seaPath(d,seen){
  const s=base.seaPath(d,seen);
  if(s===null)return null;
  const projected=convert(s);
  return seen?uniqueSegments(projected,seen,'coast:'):projected;
 }
 // The underlying route, bridge lookup and march preview use complete paths.
 // Only the static paint pass drops duplicates. Lift the pen across every gap.
 function uniqueSegments(projected,seen,prefix='road:'){
  if(!projected||projected.includes('Q'))return projected;
  let result='';
  for(const part of projected.split(/(?=M)/)){
   const points=part.slice(1).split('L');
   let pen=false;
   for(let i=1;i<points.length;i++){
    const a=points[i-1],b=points[i];
    const key=prefix+(a<b?a+':'+b:b+':'+a);
    if(seen.has(key)){pen=false;continue;}
    seen.add(key);
    result+=(pen?'':'M'+a)+'L'+b;
    pen=true;
   }
  }
  return result;
 }
 function applyDivides(grid){
  if(grid.width!==676||grid.height!==512||grid.step!==2)return;
  for(const [p,n] of atlas.divides)for(let i=p;i<p+n;i++)if(grid.costs[i])grid.costs[i]=10;
  grid.cellKm2=(grid.step/projection.units)**2;
 }
 root.GameMapLabelCosts={width:338,height:256,step:4,runs:roads.labels};
 root.GameMapRelief={width:676,height:512,step:2,runs:atlas.districts};
 root.GameMapRegistration=Object.freeze({registerWorld,uniqueSegments,position,path,bed,seaPath,applyDivides,labelCost:base.labelCost,
  sourcePosition:base.position,point,wharf,project,layout,markers,...layout(cities),units:projection.units});
})(globalThis);
