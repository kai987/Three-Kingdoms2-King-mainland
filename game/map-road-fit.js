/* Display geometry only. The two cameras sample the same EQC survey. */
'use strict';
(function(root){
 const width=936,height=900;
 let cells,coast;
 function unpack(){
  const bytes=atob(root.GameRoadField);
  cells=new Uint8Array(width*height);
  let cursor=0;
  for(let i=0;i<bytes.length;i++){
   const b=bytes.charCodeAt(i);
   if(b!==255)cells[cursor++]=b;
   else{
    const end=cursor+bytes.charCodeAt(++i);
    cells.fill(bytes.charCodeAt(++i),cursor,end);
    cursor=end;
   }
  }
  if(cursor!==cells.length)throw Error('Invalid road survey');
  // Soft shoulder costs extend onto land, outside the actual water mask.
  coast=new Uint8Array(cells.length);
  for(let i=0;i<cells.length;i++){
   coast[i]=cells[i]>=16&&!(cells[i]&15)?Math.min(5,(coast[i-1]??5)+1,(coast[i-width]??5)+1):0;
  }
  for(let i=cells.length-1;i>=0;i--)
   coast[i]=Math.min(coast[i],(coast[i+1]??5)+1,(coast[i+width]??5)+1);
 }
 function survey(projection){
  if(!root.GameRoadField||!projection)return null;
  if(!cells)unpack();
  const project=projection==='laea'?root.GameMapExtent.fromBase:p=>p;
  function cell(a,b){
   if(a<0||a>=width*2||b<0||b>=height*2)return -1;
   const value=cells[(b>>1)*width+(a>>1)];
   return value<16||value&(1<<((a&1)+2*(b&1)))?1+b*width*2+a:0;
  }
  function water(p){
   const [x,y]=project(p);
   return cell(Math.floor(x),Math.floor(y));
  }
  // A quadratic stays in its control triangle. Subdivide only where its
  // bounds touch a new water cell; point sampling can miss a clipped corner.
  function clear(a,b,c,allowed,depth=0){
   const left=Math.floor(Math.min(a[0],b[0],c[0])),right=Math.floor(Math.max(a[0],b[0],c[0]));
   const top=Math.floor(Math.min(a[1],b[1],c[1])),bottom=Math.floor(Math.max(a[1],b[1],c[1]));
   for(let y=top;y<=bottom;y++)for(let x=left;x<=right;x++){
    const key=cell(x,y);
    if(!key||allowed.has(key))continue;
    if(depth===9||left===right&&top===bottom)return false;
    const u=mix(a,b,.5),v=mix(b,c,.5),m=mix(u,v,.5);
    return clear(a,u,m,allowed,depth+1)&&clear(m,v,c,allowed,depth+1);
   }
   return true;
  }
  const bankPenalty=[4.2,1.8,.62,.15,0,0];
  function price(i){
   const rank=cells[i]>>4;
   return (rank||4)*.57+bankPenalty[coast[i]];
  }
  function cost(p){
   const [x,y]=project(p),u=x/2-.5,v=y/2-.5;
   const a=Math.floor(u),b=Math.floor(v),i=b*width+a;
   if(a<0||b<0||a>=width-1||b>=height-1)return 20;
   const s=u-a,t=v-b;
   return (1-t)*((1-s)*price(i)+s*price(i+1))+t*((1-s)*price(i+width)+s*price(i+width+1));
  }
  function corridor(a,b){
   if(water(a)||water(b))return false;
   const ceiling=Math.max(cost(a),cost(b))+1.15;
   for(let i=1;i<6;i++){
    const p=mix(a,b,i/6);
    if(water(p)||cost(p)>ceiling)return false;
   }
   return true;
  }
  function dryJoin(a,b,c,clearance){
   const n=Math.ceil(Math.max(distance(a,c),distance(b,c))*3);
   for(let i=1;i<=n;i++){
    const p=mix(a,c,i/n),q=mix(b,c,i/n);
    if(water(p)||water(q)||clearance(...p)<.25||cost(p)>cost(q)+1.6)return false;
   }
   return true;
  }
  const safe=(a,b,c,allowed)=>clear(project(a),project(b),project(c),allowed);
  return {water,cost,corridor,dryJoin,safe};
 }

 const mix=(p,q,t)=>[p[0]+t*(q[0]-p[0]),p[1]+t*(q[1]-p[1])];
 const distance=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
 const pair=p=>p.map(x=>+x.toFixed(3)).join(' ');
 // Choose a connected sequence of lateral offsets. Crossing a bank to
 // reach a cheaper valley is forbidden, even when both samples are dry.
 function valley(track,field,clearance){
  let prior=[{p:track[0],offset:0,total:0}];
  for(let j=1;j<track.length;j++){
   const p=track[j],last=j===track.length-1;
   const [ax,ay]=track[j-1],[bx,by]=last?p:track[j+1];
   const length=Math.hypot(bx-ax,by-ay)||1;
   const nx=(ay-by)/length,ny=(bx-ax)/length;
   const limit=last?0:Math.floor(Math.min(6,1.55*j,1.55*(track.length-1-j))*clearance(...p));
   const candidates=[];
   const wet=field.water(p);
   function consider(q,offset){
    const price=field.cost(q)+(field.water(q)?12:0)+offset*offset*.046;
    let best=Infinity,via;
    for(const row of prior){
     const delta=offset-row.offset;
     if(Math.abs(delta)>2)continue;
     const value=row.total+price+.18*delta*delta+.12*distance(row.p,q);
     if(value>=best)continue;
     if((offset||row.offset)&&!wet&&field.water(mix(row.p,q,.5)))continue;
     via=row;
     best=value;
    }
    if(via)candidates.push({p:q,offset,total:best,via});
   }
   consider(p,0);
   for(const sign of [-1,1]){
    let dry=!wet;
    for(let i=1;i<=limit;i++){
     const offset=sign*i,q=[p[0]+nx*offset,p[1]+ny*offset];
     if(dry&&(field.water(q)||field.water(mix(p,q,1-.5/i))))break;
     if(field.water(q))continue;
     dry=true;
     consider(q,offset);
    }
   }
   prior=candidates;
  }
  const points=[];
  for(let row=prior[0];row;row=row.via)points.push(row.p);
  return points.reverse();
 }

 function fit(points,field,clearance){
  const original=()=>points.slice(1).map(p=>'L'+pair(p)).join('');
  const track=[points[0]],allowed=new Set();
  let length=0;
  for(let i=1;i<points.length;i++){
   const a=points[i-1],b=points[i],len=distance(a,b);
   length+=len;
   // Retain original bends and all bridge approaches as control stations.
   const count=Math.max(1,Math.ceil(len/1.95));
   for(let j=1;j<=count;j++)track.push(j===count?b:mix(a,b,j/count));
   const steps=Math.ceil(len*12);
   for(let j=0;j<=steps;j++)allowed.add(field.water(mix(a,b,j/steps)));
  }
  if(length<4||track.length<3)return original();
  const chosen=valley(track,field,clearance);
  const mid=(a,b)=>mix(a,b,.5);
  const curve=chosen.map((p,i)=>{
   if(!i||i===chosen.length-1)return p;
   const softness=clearance(...track[i]);
   const q=mix(p,mid(chosen[i-1],chosen[i+1]),.48*softness);
   // Follow the local grade even when both sides fall in the same offset
   // bin. A little ground-scale variation breaks up straight valley floors.
   const [a,b]=track[i-1],[c,d]=track[i+1],len=Math.hypot(c-a,d-b)||1;
   const nx=(b-d)/len,ny=(c-a)/len,[x,y]=q;
   const grade=field.cost([x-nx,y-ny])-field.cost([x+nx,y+ny]);
   const rough=(u,v)=>Math.sin(.46*u+.21*v)+.55*Math.sin(.56*v-.39*u)+.24*Math.sin(.74*u+.83*v);
   const texture=nx*rough(x,y)+ny*rough(y,-x);
   const move=Math.max(-.8,Math.min(.8,grade*.35))+.52*texture;
   return mix(track[i],[x+nx*move,y+ny*move],softness);
  });
  // Validate the rendered curve, not just its controls. Fall back locally
  // when smoothing would clip a bank, keeping the authored bridge footprint.
  const last=curve.length-1;
  const rounded=p=>p.map(x=>Math.round(x*1000)/1000);
  function span(i){
   const p=curve[i];
   return [i===1?curve[0]:mid(curve[i-1],p),p,i===last-1?curve[last]:mid(p,curve[i+1])].map(rounded);
  }
  const safe=(a,b,c)=>field.safe(a,b,c,allowed);
  // A constrained bend must not straighten the rest of a mountain pass.
  // Restoring its neighbours can move the preceding midpoint; recheck it.
  for(let i=1;i<last;i++){
   if(safe(...span(i)))continue;
   if([i-1,i,i+1].every(k=>curve[k]===track[k]))continue;
   for(let k=i-1;k<=i+1;k++)curve[k]=track[k];
   i=Math.max(0,i-3);
  }
  let line='';
  for(let i=1;i<last;i++){
   const [a,b,c]=span(i);
   line+=(safe(a,b,c)?'Q'+pair(b)+' ':'L'+pair(b)+'L')+pair(c);
  }
  return line;
 }
 // Fitting slopes and aligning bridges can put two formerly separate
 // approaches on top of each other. Work on those final curves. Only
 // compare arms of the SAME surveyed fork, never a nearby crossing.
 function share(strokes,field,wet,forks,observe,review){
  const exits=new Map(),parts=[],candidates=[],stops=new Set();
  const flip=edges=>edges.slice().reverse().map(({a,c,b})=>({a:b,c,b:a}));
  const at=({a,c,b},t)=>c?mix(mix(a,c,t),mix(c,b,t),t):mix(a,b,t);
  // Coordinates have already been rounded by the fitter.
  const keyOf=p=>p.join(' ');
  for(const {d,directed} of strokes){
   const rows=[];
   parts.push(rows);
   if(directed)continue;
   let run,a,restart;
   for(const [,op,args] of d.matchAll(/([MLQ])([^MLQ]+)/g)){
    const p=args.split(' ').map(Number),b=p.slice(-2);
    if(op==='M')run=null;
    else{
     if(!run)rows.push(run={move:restart,edges:[]});
     run.edges.push({a,c:op==='Q'?p.slice(0,2):null,b});
    }
    a=b;
    restart=op==='M';
    if(forks.has(keyOf(b)))run=null;
   }
   for(const row of rows){
    const start=keyOf(row.edges[0].a),end=keyOf(row.edges.at(-1).b);
    if(start===end)continue;
    for(const key of [start,end]){
     if(!exits.has(key))exits.set(key,[]);
     exits.get(key).push({row,reverse:key===end});
    }
   }
  }

  // Equal arc stations let a long straight edge match a denser survey
  // in either direction. Record real knots for both sides of the splice.
  function trace(exit){
   if(exit.track)return exit.track;
   const edges=exit.reverse?flip(exit.row.edges):exit.row.edges;
   const samples=[edges[0].a],knots=[0];
   let length=0,prev=samples[0];
   for(const e of edges){
    const n=e.c?Math.max(2,Math.ceil((distance(e.a,e.c)+distance(e.c,e.b))*2)):1;
    for(let j=1;j<=n;j++){
     const p=j===n?e.b:at(e,j/n),step=distance(prev,p);
     while(samples.length*.4<=length+step&&step>0)
      samples.push(mix(prev,p,(samples.length*.4-length)/step));
     length+=step;
     prev=p;
    }
    knots.push(length);
   }
   return exit.track={edges,samples,knots,length};
  }

  function connected(x,y,gap){
   if(gap<=.15)return true;
   if([.25,.5,.75].some(f=>wet(...mix(x,y,f))))return false;
   // At a bridge lip the coarse terrain cell can still report water
   // for two dry points on the same bank. Trust the finer bank mask
   // only for sub-cell separations, never across a slope barrier.
   return field.corridor(x,y)||gap<=.75&&(field.water(x)||field.water(y));
  }

  function common(left,right){
   const a=left.samples,b=right.samples;
   let reach=0;
   for(let i=1;i<Math.min(a.length,b.length);i++){
    const x=a[i],y=b[i],gap=distance(x,y);
    if(gap>Math.min(3.9,.18*i+.25))break;
    const u=wet(...x),v=wet(...y);
    if(u||v){
     // Share only a narrow crossing, never opposite shores or piers.
     if(gap>1.15||u!==v&&gap>.75||u&&v&&!wet(...mix(x,y,.5)))break;
    }else if(!connected(x,y,gap))break;
    reach=i*.4;
   }
   return reach;
  }

  function proposal(main,branch,reach){
   const a=trace(main),b=trace(branch);
   if(reach>=Math.max(a.length,b.length)-.41&&keyOf(a.edges.at(-1).b)===keyOf(b.edges.at(-1).b))
    return {main,branch,saved:b.length,rest:[]};
   // Keep a real knot of the dominant road. Ease into the outgoing
   // tangent of the other road, on dry land, before its next junction.
   for(let i=a.edges.length-1;i>=1;i--){
    const s=a.knots[i];
    if(s>reach+.001||a.length-s<.85)continue;
    if(s<4.8)break;
    const x=a.edges[i].a;
    if(wet(...x))continue;
    const gap=distance(x,b.samples[Math.round(s/.4)]);
    const lead=Math.max(2.2,gap*1.7);
    for(let j=1;j<=b.edges.length;j++){
     const end=b.knots[j];
     if(end<s+lead)continue;
     if(end>s+lead+4.5)break;
     const tail=b.edges[j-1],y=tail.b;
     if(wet(...y)||distance(x,y)<1)continue;
     const look=tail.c||tail.a;
     const c=mix(y,look,Math.min(1.65,.45*distance(x,y)/(distance(y,look)||1)));
     const link={a:x,c:c.map(n=>+n.toFixed(3)),b:y};
     let safe=true;
     const n=Math.ceil((end-s)*8);
     for(let k=0;k<=n;k++){
      const p=at(link,k/n),q=b.samples[Math.min(b.samples.length-1,Math.round((s+(end-s)*k/n)/.4))];
      const delta=distance(p,q);
      if(wet(...p)||wet(...q)||delta>4.1||field.cost(p)>field.cost(q)+1.25||
         !connected(p,q,delta)){safe=false;break}
     }
     if(!safe)continue;
     const saved=end-distance(x,c)-distance(c,y);
     if(saved>=4)return {main,branch,saved,rest:[link,...b.edges.slice(j)]};
    }
   }
  }

  for(const [key,arms] of exits){
   // At a wet fork, sharing an exit must never join unrelated bridges
   // end-to-end just because only two strokes are still visible.
   if(arms.length>2)stops.add(key.replace(' ',','));
   for(let i=0;i<arms.length;i++)for(let j=i+1;j<arms.length;j++){
    const a=arms[i],b=arms[j];
    const reach=common(trace(a),trace(b));
    if(reach<4.8)continue;
    // Both orientations matter at three-way forks. One arm may
    // become a trunk for a longer approach before this one is handled.
    for(const choice of [proposal(a,b,reach),proposal(b,a,reach)])
     if(choice)candidates.push(choice);
   }
  }
  // A main road can carry several branches. Do not cut it away later,
  // or allow two independent splices to consume the same short arm.
  candidates.sort((a,b)=>b.saved-a.saved);
  for(const {main,branch,rest} of candidates){
   if(main.row.changed||branch.row.changed||branch.row.trunk)continue;
   main.row.trunk=true;
   branch.row.changed=true;
   branch.row.edges=branch.reverse?flip(rest):rest;
  }
  // The bridge alignment can also produce an exactly repeated head
  // shorter than the minimum length for a shared approach. Lift the pen
  // on the second traversal, including reverse quadratics.
  const used=new Set(),paths=[],byStroke=strokes.map(()=>[]);
  for(const i of strokes.keys()){
   let path;
   for(const {edges,move} of parts[i]){
    if(move||!edges.length)path=null;
    for(const e of edges){
     const a=keyOf(e.a),b=keyOf(e.b);
     const key=(a<b?a+':'+b:b+':'+a)+(e.c?'Q'+keyOf(e.c):'');
     if(used.has(key)){path=null;continue}
     used.add(key);
     if(!path||path.end!==a){
      path={edges:[]};
      paths.push(path);
      byStroke[i].push(path);
     }
     path.edges.push(e);
     path.end=b;
    }
   }
  }
  ramps(paths,field,wet,stops,observe,strokes,review);
  const trails=strokes.map(({d,directed},i)=>{
   if(directed)return d;
   let ink='';
   for(const path of byStroke[i]){
    let end;
    for(const run of path.runs)for(const e of run.edges){
     const a=keyOf(e.a),b=keyOf(e.b);
     if(a!==end)ink+='M'+a;
     ink+=e.c?'Q'+keyOf(e.c)+' '+b:'L'+b;
     end=b;
    }
   }
   return ink||d.split(/[LQ]/,1)[0];
  });
  return {trails,stops};
 }
 // Once bridge alignment and long approaches have been shared, short
 // fan-outs can remain on either side of the new forks. Index the actual
 // strokes once. Never cut through a pen lift, a junction or a one-way.
 function ramps(paths,field,wet,stops,observe,strokes,review){
  const points=new Map(),exits=new Map(),offers=[];
  function mark(p,stop){
   const key=p.join();
   const count=points.get(key)||0;
   points.set(key,stop?Infinity:count+1);
   return key;
  }
  const oneWay=[];
  for(const {d,directed} of strokes)if(directed){
   let a;
   for(const [,op,coords] of d.matchAll(/([MLQ])([^MLQ]+)/g)){
    const values=coords.split(' ').map(Number),b=values.slice(-2);
    if(op!=='M')oneWay.push({a,c:op==='Q'?values.slice(0,2):null,b});
    mark(b,true);
    a=b;
   }
  }
  for(const {edges} of paths){
   for(const [i,e] of edges.entries()){
    e.start=mark(e.a,!i);
    e.end=mark(e.b,i===edges.length-1);
   }
  }
  const flip=edges=>edges.slice().reverse().map(({a,c,b})=>({a:b,c,b:a}));
  const round=p=>p.map(v=>Math.round(v*1000)/1000);
  const angle=(a,b)=>Math.atan2(b[1]-a[1],b[0]-a[0]);
  const delta=(a,b)=>Math.atan2(Math.sin(a-b),Math.cos(a-b));
  const entry=e=>angle(e.a,e.c||e.b),exit=e=>angle(e.c||e.a,e.b);
  const at=({a,c,b},t)=>c?mix(mix(a,c,t),mix(c,b,t),t):mix(a,b,t);
  const rad=Math.PI/180;
  for(const path of paths){
   const {edges}=path;
   path.runs=[];
   for(let i=0,j=0;j<edges.length;j++){
    if(points.get(edges[j].end)===2)continue;
    const run={edges:edges.slice(i,j+1)};
    path.runs.push(run);
    const start=edges[i].start,end=edges[j].end;
    i=j+1;
    if(start===end)continue;
    for(const key of [start,end]){
     const reverse=key===end;
     if(!exits.has(key))exits.set(key,[]);
     exits.get(key).push({run,reverse,heading:reverse?exit(edges[j])+Math.PI:entry(run.edges[0])});
    }
   }
  }
  // Compare at equal distances even if one arm has more survey knots.
  function walk(arm){
   if(arm.steps)return arm.steps;
   const edges=arm.reverse?flip(arm.run.edges):arm.run.edges;
   const samples=[edges[0].a],knots=[0];
   let length=0,a=samples[0];
   for(const e of edges){
    const count=e.c?4:1;
    for(let j=1;j<=count;j++){
     const b=j===count?e.b:at(e,j/count),step=distance(a,b);
     while(samples.length*.25<=length+step&&step>0)
      samples.push(mix(a,b,(samples.length*.25-length)/step));
     length+=step;
     a=b;
    }
    knots.push(length);
    if(length>42)break;
   }
   return arm.steps={edges,knots,samples};
  }
  function land(a,b){
   const gap=distance(a,b);
   if(wet(...a)||wet(...b))return false;
   if(gap<.1)return true;
   const ceiling=Math.max(field.cost(a),field.cost(b))+.95;
   for(let i=1;i<gap*6;i++){
    const q=mix(a,b,i/(gap*6));
    if(wet(...q)||field.cost(q)>ceiling)return false;
   }
   return field.corridor(a,b)||!!(field.water(a)||field.water(b));
  }
  // Permit two approaches to use the same bridge only if both enter
  // and leave the same strip of water. A glance along a bank, a pier
  // and an island between two channels are not shared crossings.
  function crossing(x,y,k,limit){
   const begin=k;
   let common=0;
   while(k<limit){
    const p=x[k],q=y[k],u=wet(...p),v=wet(...q);
    if(!u&&!v)break;
    if(distance(p,q)>1.5)return begin;
    if(u&&v){
     if(![.2,.4,.6,.8].every(t=>wet(...mix(p,q,t))))return begin;
     common++;
    }else if(!common&&k-begin>=3)return begin;
    k++;
   }
   return common>=3&&k-begin-common<=6&&k<limit?k:begin;
  }
  // The inner controls flank their exact midpoint. This gives both
  // quadratics one common tangent, with a shallow take-off and an exit
  // tangent to the remaining branch. Reject hooks and sharp returns.
  function bend(p,heading,forward,q,tail){
   const len=distance(p,q),axis=angle(p,q);
   if(len<2.2||Math.abs(delta(axis,heading))>51*rad||Math.abs(delta(tail,axis))>47*rad)return;
   const turn=heading+Math.max(-23*rad,Math.min(23*rad,delta(axis,heading)));
   if(Math.abs(delta(turn,forward))>24*rad)return;
   const shift=(p,b,f)=>round([p[0]+Math.cos(b)*len*f,p[1]+Math.sin(b)*len*f]);
   const c=shift(p,turn,.24),d=shift(q,tail,-.24),m=round(mix(c,d,.5));
   if(Math.abs(delta(angle(c,d),turn))>46*rad||Math.abs(delta(angle(c,d),tail))>46*rad)return;
   return [{a:p,c,b:m},{a:m,c:d,b:q}];
  }
  // A shallow tangent is not enough when an approach doubles back.
  // Search only the cells intersected by the two new quadratics.
  const grid=new Map();
  function cells(e){
   const {a,b}=e,c=e.c||a;
   const result=[];
   for(let x=Math.floor(Math.min(a[0],b[0],c[0])/8);x<=Math.max(a[0],b[0],c[0])/8;x++)
    for(let y=Math.floor(Math.min(a[1],b[1],c[1])/8);y<=Math.max(a[1],b[1],c[1])/8;y++)
     result.push(x+y*1024);
   return result;
  }
  function index(e){
   for(const cell of cells(e)){
    if(!grid.has(cell))grid.set(cell,[]);
    grid.get(cell).push(e);
   }
  }
  oneWay.forEach(index);
  for(const path of paths)for(const e of path.edges)index(e);
  const side=(a,b,p)=>(b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0]);
  function pointsOn(e){
   if(!e.poly)e.poly=e.c?[e.a,...Array.from({length:15},(_,i)=>at(e,(i+1)/16)),e.b]:[e.a,e.b];
   return e.poly;
  }
  function crosses(ramp,removed){
   for(const e of ramp){
    const v=pointsOn(e);
    for(const key of cells(e))for(const other of grid.get(key)||[]){
     if(removed.has(other))continue;
     const w=pointsOn(other);
     for(let i=1;i<v.length;i++){
      const a=v[i-1],b=v[i];
      for(let j=1;j<w.length;j++){
       const p=w[j-1],q=w[j];
       if(side(a,b,p)*side(a,b,q)<-1e-15&&side(p,q,a)*side(p,q,b)<-1e-15)return true;
      }
     }
    }
   }
   return false;
  }
  function propose(main,branch,reach){
   const a=walk(main),b=walk(branch);
   for(let i=a.knots.length-2;i>0;i--){
    const s=a.knots[i];
    if(s>reach||s<1.9)continue;
    const p=a.edges[i].a;
    if(!land(p,b.samples[Math.round(s*4)]))continue;
    for(let j=1;j<b.knots.length-1;j++){
     const end=b.knots[j];
     if(end<s+2.25)continue;
     if(end>s+8)break;
     const q=b.edges[j].a;
     const ramp=bend(p,exit(a.edges[i-1]),entry(a.edges[i]),q,entry(b.edges[j]));
     if(!ramp)continue;
     const saved=end-ramp.reduce((sum,e)=>sum+distance(e.a,e.c)+distance(e.c,e.b),0);
     if(saved<1.55)continue;
     const count=Math.ceil((end-s)*10);
     let safe=true;
     for(let k=0;k<=count;k++){
      const t=k/count,x=t<.5?at(ramp[0],2*t):at(ramp[1],2*t-1);
      const y=b.samples[Math.round((s+(end-s)*t)*4)];
      if(!y||distance(x,y)>2.6||field.cost(x)>field.cost(y)+.95||!land(x,y)){safe=false;break}
     }
     if(!safe)continue;
     const removed=new Set(branch.reverse?branch.run.edges.slice(-j):branch.run.edges.slice(0,j));
     if(!crosses(ramp,removed))return {main,branch,saved,p,ramp,removed,rest:[...ramp,...b.edges.slice(j)]};
    }
   }
  }
  for(const [key,arms] of exits){
   if(arms.length<3)continue;
   for(let i=0;i<arms.length;i++)for(let j=i+1;j<arms.length;j++){
    const a=arms[i],b=arms[j];
    if(Math.abs(delta(a.heading,b.heading))>39*rad)continue;
    const x=walk(a).samples,y=walk(b).samples;
    const limit=Math.min(128,x.length,y.length);
    let k=0;
    while(k<limit){
     if(distance(x[k],y[k])>Math.min(2.2,.25+.45*k/4))break;
     if(land(x[k],y[k])){k++;continue}
     const next=crossing(x,y,k,limit);
     if(next===k)break;
     k=next;
    }
    if(k<16)continue;
    for(const proposal of [propose(a,b,(k-1)/4),propose(b,a,(k-1)/4)]){
     if(proposal)offers.push(proposal);
    }
   }
  }
  offers.sort((a,b)=>b.saved-a.saved);
  const taken=new Set();
  for(const {main,branch,p,ramp,removed,rest} of offers){
   if(main.run.cut||branch.run.cut||branch.run.host||taken.has(p))continue;
   if(crosses(ramp,removed))continue;
   ramp.forEach(index);
   main.run.host=true;
   branch.run.cut=true;
   taken.add(p);
   const start=walk(main).edges[0].a;
   stops.add(start.join());
   branch.run.edges=branch.reverse?flip(rest):rest;
   if(observe){
    const curve=({a,c,b})=>({a,c,b});
    observe({start,ramp:ramp.map(curve),from:curve(walk(main).edges[0]),other:curve(walk(branch).edges[0])});
   }
  }
  if(review) easeForks(paths,stops,oneWay,field,wet,review.inspect,
   {flip,round,angle,delta,entry,exit,at,walk,land,crossing,grid,index,crosses,cells});
 }
 // Work on the actual visible forks, including the new junctions left by
 // sharing a bridge. An XY crossing alone never creates a turning movement.
 function easeForks(paths,stops,oneWay,field,wet,review,tools){
  const {flip,round,angle,delta,entry,exit,at,walk,land,crossing,grid,index,crosses}=tools;
  const rad=Math.PI/180,turn=(a,b)=>Math.abs(delta(a,b));
  const nodes=new Map(),pinned=new Set(),fans=new Map(),runs=[];
  grid.clear();
  for(const e of oneWay){
   index(e);
   pinned.add(e.a.join());pinned.add(e.b.join());
  }
  for(const path of paths){
   const edges=path.runs.flatMap(r=>r.edges);
   path.edges=edges;
   for(let i=0;i<edges.length;i++){
    const e=edges[i];
    index(e);
    e.start=e.a.join();e.end=e.b.join();
    for(const k of [e.start,e.end])nodes.set(k,(nodes.get(k)||0)+1);
    if(!i||edges[i-1].end!==e.start)pinned.add(e.start);
    if(!edges[i+1]||edges[i+1].a.join()!==e.end)pinned.add(e.end);
   }
  }
  for(const path of paths){
   path.runs=[];
   const {edges}=path;
   for(let i=0,j=0;j<edges.length;j++){
    const start=edges[i].start,end=edges[j].end;
    if(nodes.get(end)===2&&!pinned.has(end))continue;
    const run={edges:edges.slice(i,j+1),cuts:[null,null]};
    i=j+1;
    runs.push(run);
    path.runs.push(run);
    if(start===end)continue;
    for(const key of [start,end]){
     if(nodes.get(key)<3)continue;
     const reverse=key===end;
     const heading=reverse?exit(edges[j])+Math.PI:entry(run.edges[0]);
     if(!fans.has(key))fans.set(key,[]);
     fans.get(key).push({reverse,heading,run});
    }
   }
  }
  const first=arm=>walk(arm).edges[0];
  const open=(arm,n)=>{
   const [here,there]=arm.reverse?[1,0]:[0,1];
   return !arm.run.cuts[here]&&n+(arm.run.cuts[there]?.n||0)<=arm.run.edges.length;
  };
  // Split the original curve at an interior station (de Casteljau).
  // Both halves keep the same line of travel, even on a sparse survey.
  function station(arm,s){
   const {edges,knots}=walk(arm);
   const n=knots.findIndex(v=>v>=s);
   if(n<1||!open(arm,n)||knots.at(-1)-s<.45)return;
   const e=edges[n-1],t=(s-knots[n-1])/(knots[n]-knots[n-1]);
   const p=round(at(e,t));
   if(distance(p,e.a)<.16||distance(p,e.b)<.16||wet(...p)||nodes.has(p.join()))return;
   const u={a:e.a,c:e.c&&round(mix(e.a,e.c,t)),b:p};
   const v={a:p,c:e.c&&round(mix(e.c,e.b,t)),b:e.b};
   if(turn(exit(u),entry(v))>1.5*rad)return;
   return {arm,n,p,heading:entry(v),edges:[...edges.slice(0,n-1),u,v]};
  }
  // Two quadratic arcs with a common tangent. Keep forward progress on
  // both halves, including when the old approach was almost perpendicular.
  function arc(p,h,q,tail){
   const length=distance(p,q),axis=angle(p,q);
   if(length<1.6||turn(axis,h)>67*rad||turn(tail,axis)>55*rad)return;
   const shift=(a,b,t)=>round([a[0]+Math.cos(b)*t,a[1]+Math.sin(b)*t]);
   const c=shift(p,h,length*.255),d=shift(q,tail,-length*.24);
   const m=round(mix(c,d,.5)),middle=angle(c,d);
   if(turn(h,middle)>80*rad||turn(tail,middle)>64*rad)return;
   return [{a:p,c,b:m},{a:m,c:d,b:q}];
  }
  function connector(arm,p,h,s,n){
   const {edges,knots,samples}=walk(arm),end=knots[n];
   const q=edges[n-1].b;
   const tail=n<edges.length?entry(edges[n]):exit(edges[n-1]);
   const ramp=arc(p,h,q,tail);
   if(!ramp)return;
   const count=Math.ceil((end-s)*9);
   for(let i=0;i<=count;i++){
    const t=i/count,x=t<.5?at(ramp[0],2*t):at(ramp[1],2*t-1);
    // The first part of an upstream take-off still follows the main road.
    const y=samples[Math.min(samples.length-1,Math.round((s+(end-s)*t)*4))];
    if(!y||distance(x,y)>3.6||field.cost(x)>field.cost(y)+1.15||!land(x,y))return;
   }
   const removed=new Set(arm.reverse?arm.run.edges.slice(-n):arm.run.edges.slice(0,n));
   if(crosses(ramp,removed))return;
   return {arm,n,edges:ramp,removed};
  }
  function separated(left,right){
   const ends=edges=>walk({run:{edges}}).samples;
   const a=ends(left),b=ends(right);
   if(Math.min(a.length,b.length)<=15)return true;
   for(let i=15;i>=1;i--)if(distance(a[i],b[i])>Math.min(2.02,.25+.45*i/4))return true;
   return false;
  }
  const onward=c=>[...c.edges,...walk(c.arm).edges.slice(c.n)];
  function commit(kind,main,branch,host,changes){
   const start=first(main).a;
   const changeset=host?[host,...changes]:changes;
   for(const c of changeset){
    c.arm.run.cuts[+c.arm.reverse]=c;
    for(const e of c.edges)index(e);
   }
   stops.add(start.join());
   if(review){
    const clean=({a,c,b})=>({a,c,b});
    review({kind,start,from:clean(first(main)),other:clean(first(branch)),
      ramps:changes.map(r=>r.edges.map(clean))});
   }
  }
  // A close pair may end at a short arm or at a bridge. Search from
  // the far end back, without passing the next fork or skipping a bank.
  function extend(main,arm,reach){
   const {edges,knots,samples}=walk(arm);
   for(let s=reach;s>=1.4;s-=.375){
    const host=station(main,s);
    if(!host||!land(host.p,samples[Math.round(s*4)]))continue;
    for(let n=1;n<knots.length;n++){
     const end=knots[n];
     if(end<s+1.7)continue;
     if(end>s+8||!open(arm,n))break;
     const gap=delta(angle(host.p,edges[n-1].b),host.heading);
     const h=host.heading+Math.sign(gap)*Math.min(Math.abs(gap)+5*rad,23*rad);
     const branch=connector(arm,host.p,h,s,n);
     if(!branch)continue;
     const saved=end-branch.edges.reduce((len,e)=>len+distance(e.a,e.c)+distance(e.c,e.b),0);
     if(saved<1)continue;
     return {main,arm,host,branch,saved};
    }
   }
  }
  // Two angled roads can cross the same narrow stream at slightly
  // different stations. Match wet samples across the stream itself. A
  // sliver of dry land in between disqualifies the shared crossing.
  function offsetFord(x,y,k,n){
   if(!k)return k;
   const left=[],right=[];
   for(let j=k;j<n&&j-k<22;j++){
    const a=x[j],b=y[j];
    if(distance(a,b)>1.55)break;
    const l=wet(...a),r=wet(...b);
    if(!l&&!r&&land(a,b)){
     if(!left.length||!right.length)return k;
     for(let t=0;t<=8;t++){
      const p=left[Math.round(t*(left.length-1)/8)],q=right[Math.round(t*(right.length-1)/8)];
      if(distance(p,q)>1.7||![.15,.3,.5,.7,.85].every(u=>wet(...mix(p,q,u))))return k;
     }
     return j+1;
    }
    if(l)left.push(a);
    if(r)right.push(b);
   }
   return k;
  }
  const close=[],wide=[];
  for(const [key,arms] of fans){
   if(arms.length<3)continue;
   let smallest=Infinity;
   const pairs=[];
   for(let i=0;i<arms.length;i++)for(let j=i+1;j<arms.length;j++){
    const a=arms[i],b=arms[j],gap=turn(a.heading,b.heading);
    pairs.push({a,b,gap});
    smallest=Math.min(smallest,gap);
    if(gap>48*rad)continue;
    const x=walk(a).samples,y=walk(b).samples,limit=Math.min(x.length,y.length,144);
    let n=0;
    while(n<limit&&distance(x[n],y[n])<=Math.min(2,.25+.45*n/4))n++;
    if(n<15)continue;
    let k=0;
    while(k<n){
     if(land(x[k],y[k])){k++;continue}
     let next=crossing(x,y,k,n);
     if(next===k)next=offsetFord(x,y,k,n);
     if(next===k)break;
     k=next;
    }
    close.push({a,b,reach:(k-1)/4});
   }
   if(smallest>32*rad)wide.push({key,arms,pairs:pairs.sort((a,b)=>a.gap-b.gap)});
  }
  for(const {a,b,reach} of close.sort((a,b)=>b.reach-a.reach)){
   if(reach<1.4||!open(a,1)||!open(b,1))continue;
   const x=extend(a,b,reach),y=extend(b,a,reach);
   const best=!y||x&&x.saved>=y.saved?x:y;
   if(best)commit('share',best.main,best.arm,best.host,[best.branch]);
  }

  // Choose a through direction near the bisector of the two outgoing
  // legs. Never turn an unrelated through crossing into a common road.
  function options(arm,min,max,target){
   const {knots}=walk(arm);
   const choices=[];
   for(let n=1;n<knots.length;n++){
    if(knots[n]>max||!open(arm,n))break;
    if(knots[n]>=min)choices.push(n);
   }
   return choices.sort((i,j)=>Math.abs(knots[i]-target)-Math.abs(knots[j]-target));
  }
  function takeoff(main,arm,beyond){
   // Peel away before a T. The other two arms must already form a
   // continuous trunk at the old fork, since both stay in place.
   const direction=Math.sign(delta(arm.heading,main.heading+Math.PI));
   for(const s of [2.65,2.1,1.5,1.1]){
    const host=station(main,s);
    if(!host||turn(main.heading,host.heading)>18*rad)continue;
    const along=walk(main).samples;
    let dry=true;
    for(let i=0;i<=s*4;i++)if(wet(...along[i])){dry=false;break}
    if(!dry)continue;
    const h=host.heading+Math.PI+direction*22*rad;
    for(const n of options(arm,2.5,7,4.75)){
     const link=connector(arm,host.p,h,0,n);
     if(link&&separated(onward(link),[...flip(host.edges.slice(0,-1)),...walk(beyond).edges]))return {host,link};
    }
   }
  }
  function ease(arm,h){
   const p=first(arm).a;
   for(const n of options(arm,1.7,7.5,4.8)){
    const link=connector(arm,p,h,0,n);
    if(link)return link;
   }
  }
  function smooth({arms,pairs}){
   const p=first(arms[0]).a;
   if(wet(...p)||arms.some(a=>!open(a,1)))return;
   for(const {a,b,gap} of pairs){
    if(gap>122*rad)break;
    for(const [main,arm] of [[a,b],[b,a]]){
     const incoming=arms.find(v=>v!==main&&v!==arm&&turn(v.heading,main.heading+Math.PI)<23*rad);
     if(!incoming||gap<52*rad)continue;
     const result=takeoff(incoming,arm,main);
     if(result)return commit('early',incoming,arm,result.host,[result.link]);
    }
    // At a Y, keep the junction pinned, fair both sides if necessary.
    const side=Math.sign(delta(b.heading,a.heading));
    const centre=a.heading+side*gap/2;
    const back=arms.find(v=>v!==a&&v!==b&&turn(v.heading+Math.PI,centre)<33*rad);
    if(back&&arms.length===3&&gap>=50*rad){
     const axis=centre+Math.max(-10*rad,Math.min(10*rad,delta(back.heading+Math.PI,centre)));
     const one=ease(a,axis-side*11.5*rad);
     const two=one&&ease(b,axis+side*11.5*rad);
     if(two&&separated(onward(one),onward(two))){
      // Check the two new branches against one another before publishing either.
      const previous=grid;
      const scratch=new Map();
      for(const e of one.edges)for(const k of tools.cells(e)){
       if(!scratch.has(k))scratch.set(k,previous.get(k));
       previous.set(k,[...(previous.get(k)||[]),e]);
      }
      const blocked=crosses(two.edges,two.removed);
      for(const [k,v] of scratch)if(v)previous.set(k,v);else previous.delete(k);
      if(!blocked)return commit('fan',a,b,null,[one,two]);
     }
    }
    for(const [main,arm] of [[a,b],[b,a]]){
     const heading=main.heading+Math.sign(delta(arm.heading,main.heading))*23*rad;
     const link=ease(arm,heading);
     if(link&&separated(onward(link),walk(main).edges))return commit('ease',main,arm,null,[link]);
    }
   }
  }
  for(const fork of wide)smooth(fork);

  for(const {cuts:[head,tail],edges} of runs){
   if(tail)edges.splice(edges.length-tail.n,tail.n,...flip(tail.edges));
   if(head)edges.splice(0,head.n,...head.edges);
  }
 }
 // The simulation still needs the entire trip to the boat. Stop the ink at
 // the bank before measuring decks, so it cannot leave a bridge in midstream.
 function landings(trails,wet,{cities,water,shared,inspect,original,directed}){
  const links=new Map(),ports=new Set(),towns=new Set(cities.map(p=>p.join()));
  const side=(a,b,p)=>(b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0]);
  const round=p=>p.map(x=>+x.toFixed(3));
  const pos=({a,c,b},t)=>c?mix(mix(a,c,t),mix(c,b,t),t):mix(a,b,t);
  const orient=(e,reverse)=>reverse?{a:e.b,b:e.a,c:e.c}:e;
  for(const d of water)for(const [,x,y] of d.matchAll(/(-?[\d.]+) (-?[\d.]+)/g))ports.add([+x,+y].join());
  const parts=trails.map((d,i)=>{
   let a;
   const list=[];
   for(const [,cmd,args] of d.matchAll(/([MLQ])([^MLQ]+)/g)){
    const values=args.split(' ').map(Number),b=values.slice(-2);
    if(cmd!=='M'){
     const e={a,b,c:cmd==='Q'?values.slice(0,2):null,i};
     list.push(e);
     for(const p of [a,b]){
      const key=p.join();
      if(!links.has(key))links.set(key,[]);
      links.get(key).push(e);
     }
    }
    a=b;
   }
   return list;
  });
  const changed=new Set();
  function cut(e){e.removed=true;changed.add(e.i)}
  function report(kind,start,end){
   if(inspect)inspect({kind,start,end});
  }
  function bank(path){
   const start=path[0].a;
   if(!wet(...start))return;
   for(const {e,reverse} of path){
    const edge=orient(e,reverse);
    const n=Math.ceil((edge.c?distance(edge.a,edge.c)+distance(edge.c,edge.b):distance(edge.a,edge.b))*16);
    for(let i=1;i<=n;i++){
     const t=i/n,p=round(pos(edge,t));
     if(wet(...p))continue;
     // Split at the first dry sample and retain the original landward arc.
     changed.add(e.i);
     if(distance(p,edge.b)<.06){cut(e);report('bank',start,edge.b);return}
     if(e.c)e.c=round(mix(e.c,edge.b,t));
     if(reverse)e.b=p;else e.a=p;
     report('bank',start,p);
     return;
    }
    cut(e);
   }
   report('bank',start,path.at(-1).b);
  }
  // A declared shared approach can overshoot the rendered trunk when the
  // valley fitter shifts it. Require a real intersection, not proximity.
  function rejoin(path){
   const skipped=new Set(path.map(r=>r.e)),start=path[0].a;
   const near=[];
   for(const [key,rows] of links){
    if(rows.length!==2||skipped.has(rows[0])||skipped.has(rows[1]))continue;
    const p=key.split(',').map(Number);
    if(distance(start,p)<=13)near.push(p);
   }
   const hit=path.findIndex(({a,b})=>near.some(p=>links.get(p.join()).some(e=>
    side(a,b,e.a)*side(a,b,e.b)<0&&side(e.a,e.b,a)*side(e.a,e.b,b)<0)));
   if(hit<0)return;
   const pivot=path[hit].b;
   const hosts=near.filter(p=>distance(p,pivot)<4.2&&!wet(...p));
   hosts.sort((a,b)=>Math.abs(distance(a,pivot)-2.6)-Math.abs(distance(b,pivot)-2.6));
   for(const p of hosts){
    for(let j=hit+1;j<path.length;j++){
     const {b:q,e,reverse}=path[j],len=distance(p,q);
     if(distance(pivot,q)<3||len<3)continue;
     if(len>8)break;
     const other=orient(e,reverse),tangent=other.c||other.a;
     const axis=Math.atan2(q[1]-p[1],q[0]-p[0]);
     for(const host of links.get(p.join())){
      const h=orient(host,host.b.join()===p.join()),to=h.c||h.b;
      const angle=Math.atan2(to[1]-p[1],to[0]-p[0]);
      const gap=Math.atan2(Math.sin(axis-angle),Math.cos(axis-angle));
      if(Math.abs(gap)>1.23)continue;
      const turn=angle+Math.sign(gap)*Math.min(.39,Math.abs(gap));
      const c=round([p[0]+Math.cos(turn)*len*.28,p[1]+Math.sin(turn)*len*.28]);
      const d=round(mix(q,tangent,len*.24/distance(q,tangent))),m=round(mix(c,d,.5));
      const arc=[{a:p,c,b:m},{a:m,c:d,b:q}];
      if(arc.some(edge=>Array.from({length:49},(_,k)=>pos(edge,k/48)).some(v=>wet(...v))))continue;
      for(const row of path.slice(0,j))cut(row.e);
      changed.add(e.i);
      e.replace=reverse?arc.reverse().map(t=>orient(t,true)):arc;
      report('junction',start,p);
      return;
     }
    }
   }
  }
  for(const [key,rows] of links){
   if(rows.length!==1||towns.has(key)||rows[0].removed||directed.has(rows[0].i))continue;
   const path=[];
   let end=key,e=rows[0];
   while(e){
    const reverse=e.b.join()===end,{a,b}=orient(e,reverse);
    path.push({e,a,b,reverse});
    end=b.join();
    const next=links.get(end);
    if(next.length!==2||towns.has(end)||ports.has(end))break;
    e=next[0]===e?next[1]:next[0];
   }
   if(ports.has(key))bank(path);
   else if(shared.has(rows[0].i))rejoin(path);
   else if(towns.size&&original.has(key.replace(',',' '))&&links.get(end).length>=3&&path.length<=6){
    // A redundant end left after both parallel arms joined another
    // street. Only remove the old twig as far as its first live fork.
    const length=path.reduce((sum,row)=>sum+distance(row.a,row.b),0);
    if(length>6)continue;
    for(const row of path)cut(row.e);
    report('twig',path[0].a,path.at(-1).b);
   }
  }
  return trails.map((d,i)=>{
   if(!changed.has(i))return d;
   let ink='',end;
   for(const edge of parts[i]){
    if(edge.removed)continue;
    for(const e of edge.replace||[edge]){
     const a=pair(e.a),b=pair(e.b);
     if(a!==end)ink+='M'+a;
     ink+=e.c?'Q'+pair(e.c)+' '+b:'L'+b;
     end=b;
    }
   }
   return ink||d.split(/[LQ]/,1)[0];
  });
 }
 // The seat and the small castle can be on different patches of ground.
 // Route the last few units to the visible gate using only the existing
 // approach network of this town. Do not invent links between two towns.
 function gates(trails,wet,field,{sites,directed,inspect}){
  const links=new Map(),grid=new Map(),roads=trails.slice();
  const sample=(a,c,b,t)=>c?mix(mix(a,c,t),mix(c,b,t),t):mix(a,b,t);
  const round=p=>p.map(n=>+n.toFixed(3));
  const dir=(p,q)=>Math.atan2(q[1]-p[1],q[0]-p[0]);
  const side=(a,b,p)=>(b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0]);
  function cells(a,b,c,visit){
   for(let x=Math.floor(Math.min(a[0],b[0],c[0])/8);x<=Math.max(a[0],b[0],c[0])/8;x++)
    for(let y=Math.floor(Math.min(a[1],b[1],c[1])/8);y<=Math.max(a[1],b[1],c[1])/8;y++)
     visit(x+y*1024);
  }
  function add(a,c,b,i,newStreet){
   const e={a,c,b};
   cells(a,b,c||a,k=>{
    if(!grid.has(k))grid.set(k,[]);
    grid.get(k).push(e);
   });
   if(newStreet||directed.has(i))return;
   for(const [p,q] of [[a,b],[b,a]]){
    const k=p.join();
    if(!links.has(k))links.set(k,[]);
    links.get(k).push({p,q,c,i});
   }
  }
  for(const [i,d] of trails.entries()){
   let a;
   for(const [,op,args] of d.matchAll(/([MLQ])([^MLQ]+)/g)){
    const v=args.split(' ').map(Number),b=v.slice(-2);
    if(op!=='M')add(a,op==='Q'?v.slice(0,2):null,b,i);
    a=b;
   }
  }
  function poly(e){
   if(!e.poly)e.poly=e.c?Array.from({length:17},(_,j)=>sample(e.a,e.c,e.b,j/16)):[e.a,e.b];
   return e.poly;
  }
  const roots=new Set(sites.map(([p])=>p.join()));
  for(const [origin,goal] of sites){
   const key=origin.join(),offset=distance(origin,goal);
   if(offset<=1.5||!links.has(key))continue;
   const seen=new Set([key]),queue=[key],candidates=[],obstacles=new Set();
   let nearest=offset;
   for(const node of queue){
    const arms=links.get(node),p=arms[0].p,d=distance(p,goal);
    nearest=Math.min(nearest,d);
    if(nearest<=1.5)break;
    if(d<offset+5&&!wet(...p))candidates.push({arms,p,d});
    for(const {q,c} of arms){
     for(let j=1;j<8;j++)nearest=Math.min(nearest,distance(sample(p,c,q,j/8),goal));
     const k=q.join();
     if(!seen.has(k)&&!roots.has(k)&&distance(origin,q)<offset+6){
      seen.add(k);queue.push(k);
     }
    }
   }
   if(nearest<=1.5)continue;
   const r=offset+6;
   cells([goal[0]-r,goal[1]-r],[goal[0]+r,goal[1]+r],goal,k=>{
    for(const e of grid.get(k)||[])obstacles.add(e);
   });
   const lines=[];
   for(const e of obstacles){
    const pts=poly(e);
    for(let j=1;j<pts.length;j++){
     const a=pts[j-1],b=pts[j];
     if(distance(a,goal)<r+2)lines.push({a,b,x0:Math.min(a[0],b[0]),x1:Math.max(a[0],b[0]),y0:Math.min(a[1],b[1]),y1:Math.max(a[1],b[1])});
    }
   }
   let best;
   for(const {arms,p,d} of candidates.sort((a,b)=>a.d-b.d)){
    if(best&&d>=best.score)break;
    const axis=dir(p,goal);
    for(const {c,q,i} of arms){
     const heading=dir(p,c||q),gap=Math.atan2(Math.sin(axis-heading),Math.cos(axis-heading));
     if(Math.abs(gap)>1.9&&arms.length>1)continue;
     const angle=arms.length===1?axis:heading+Math.sign(gap)*.4;
     for(const weight of [.35,.55,.21]){
      const ctrl=round([p[0]+d*weight*Math.cos(angle),p[1]+d*weight*Math.sin(angle)]);
      if(Math.abs(Math.atan2(Math.sin(dir(ctrl,goal)-angle),Math.cos(dir(ctrl,goal)-angle)))>1.41)continue;
      const n=Math.max(16,Math.ceil(d*8));
      let score=d+.36*Math.abs(gap),cross=false;
      if(best&&score>=best.score)continue;
      for(let j=1;j<=n;j++){
       const t=sample(p,ctrl,goal,j/n);
       score+=(field.cost(t)*.11+(wet(...t)?11:0))*d/n;
       if(best&&score>=best.score){cross=true;break}
      }
      if(cross)continue;
      const x0=Math.min(p[0],ctrl[0],goal[0]),x1=Math.max(p[0],ctrl[0],goal[0]);
      const y0=Math.min(p[1],ctrl[1],goal[1]),y1=Math.max(p[1],ctrl[1],goal[1]);
      const curve=poly({a:p,b:goal,c:ctrl});
      for(const l of lines){
       if(l.x0>x1||l.x1<x0||l.y0>y1||l.y1<y0)continue;
       const {a,b}=l;
       for(let k=1;k<curve.length;k++){
        const u=curve[k-1],v=curve[k];
        if(side(a,b,u)*side(a,b,v)<-1e-15&&side(u,v,a)*side(u,v,b)<-1e-15){cross=true;break}
       }
       if(cross)break;
      }
      if(!cross)best={p,ctrl,i,score};
     }
    }
   }
   if(!best){
    // A returning trunk can already run under the opposite wall.
    for(const {a,b} of lines){
     const dx=b[0]-a[0],dy=b[1]-a[1];
     const t=Math.max(0,Math.min(1,((goal[0]-a[0])*dx+(goal[1]-a[1])*dy)/(dx*dx+dy*dy||1)));
     nearest=Math.min(nearest,distance(mix(a,b,t),goal));
    }
    if(nearest>1.5&&inspect)inspect({kind:'unmet',start:origin,end:goal,nearest});
    continue;
   }
   const {p,ctrl,i}=best;
   roads[i]+='M'+pair(p)+'Q'+pair(ctrl)+' '+pair(goal);
   add(p,ctrl,goal,i,true);
   if(inspect)inspect({kind:'gate',start:origin,end:goal,p,ctrl});
  }
  return roads;
 }
 // Treat visible castles as the only destinations. A dry port, an old seat
 // or a loop reached via a single fork is not a second destination.
 function cityRoads(trails,wet,field,{sites,directed,inspect}){
  if(!sites.length)return trails;
  const vertices=new Map(),near=new Map(),edges=[],towns=[];
  function node(p){
   const key=p.join();
   if(vertices.has(key))return vertices.get(key);
   const v={p,adj:[],degree:0};
   vertices.set(key,v);
   const cell=Math.floor(p[0]/8)+1024*Math.floor(p[1]/8);
   if(!near.has(cell))near.set(cell,[]);
   near.get(cell).push(v);
   return v;
  }
  const parts=trails.map((d,i)=>{
   const path=[];
   let a;
   for(const [,op,args] of d.matchAll(/([MLQ])([^MLQ]+)/g)){
    const v=args.split(' ').map(Number),b=node(v.slice(-2));
    if(op!=='M'){
     const e={a,b,c:op==='Q'?v.slice(0,2):null,i};
     edges.push(e);path.push(e);a.adj.push(e);b.adj.push(e);
    }
    a=b;
   }
   return path;
  });
  function nearby(p,r,visit){
   for(let x=Math.floor((p[0]-r)/8);x<=Math.floor((p[0]+r)/8);x++)
    for(let y=Math.floor((p[1]-r)/8);y<=Math.floor((p[1]+r)/8);y++)
     for(const v of near.get(x+1024*y)||[])visit(v);
  }
  // A gate can be over a bend between samples. Subdivide that curve
  // without moving the underlying route or joining a geometric crossing.
  const round=p=>p.map(x=>+x.toFixed(3));
  function gate(p){
   let closest,limit=1.501;
   nearby(p,2,v=>{
    const d=distance(p,v.p);
    if(v.adj.length&&d<limit){closest=v;limit=d}
   });
   if(closest)return closest;
   let edge,t,point;
   nearby(p,6,v=>{
    for(const e of v.adj){
     const a=e.a.p,b=e.b.p;
     for(let j=1;j<32;j++){
      const f=j/32,q=e.c?mix(mix(a,e.c,f),mix(e.c,b,f),f):mix(a,b,f),d=distance(p,q);
      if(d<limit){edge=e;t=f;point=q;limit=d}
     }
    }
   });
   if(!edge)return;
   const {a,b,c,i}=edge;
   const v=node(round(point));
   if(v===a||v===b)return v;
   const next={a:v,b,c:c&&round(mix(c,b.p,t)),i};
   edge.b=v;
   if(c)edge.c=round(mix(a.p,c,t));
   b.adj[b.adj.indexOf(edge)]=next;
   v.adj.push(edge,next);edges.push(next);
   parts[i].splice(parts[i].indexOf(edge)+1,0,next);
   edge.split=true;
   return v;
  }
  const gatesById=new Map();
  for(const [origin,p,id] of sites){
   const closest=gate(p);
   if(!closest)continue;
   closest.town=true;
   if(id)gatesById.set(id,closest);
   towns.push(closest);
   if(distance(origin,p)>1.5)nearby(origin,12,v=>{
    if(distance(v.p,origin)<12)v.moved=true;
   });
   if(inspect)inspect({kind:'terminal',start:origin,end:closest.p});
  }
  const other=(e,v)=>e.a===v?e.b:e.a;
  // Add a virtual root linked to every castle. Only its biconnected block
  // lies on simple paths between distinct towns. Iterative DFS avoids a
  // recursive walk through thousands of sampled bends on a world board.
  function trace(){
   let serial=0;
   for(const start of towns){
    if(start.order)continue;
    const stack=[start],order=[];
    while(stack.length){
     const v=stack.at(-1);
     if(!v.order){
      v.order=++serial;v.low=v.town?0:serial;v.next=0;
      order.push(v);
     }
     const e=v.adj[v.next++];
     if(!e){
      stack.pop();
      if(v.parent)v.parent.low=Math.min(v.parent.low,v.low);
     }else if(e.keep!==false&&e!==v.via){
      const w=other(e,v);
      if(w.order)v.low=Math.min(v.low,w.order);
      else{w.parent=v;w.via=e;stack.push(w)}
     }
    }
    for(const v of order)v.live=!v.parent||v.parent.live&&v.low<v.parent.order;
   }
   for(const e of edges)e.keep=e.keep!==false&&!!(e.a.live&&e.b.live);
  }
  trace();
  for(const e of edges)if(e.keep){e.a.degree++;e.b.degree++}
  // Collapse bends into arms before looking for short duplicate corridors.
  // Compare real terrain and crossings, never trade a bridge for a long detour.
  const arms=[];
  for(const v of vertices.values())if(v.degree&&(v.degree!==2||v.town))v.arms=[];
  for(const v of vertices.values())if(v.arms)for(const first of v.adj){
   if(!first.keep||first.arm)continue;
   const arm={a:v,path:[],length:0,cost:0};
   let e=first,w=v;
   do{
    e.arm=arm;arm.path.push(e);
    w=other(e,w);
    if(w.arms)break;
    e=w.adj.find(t=>t.keep&&t!==e);
   }while(e);
   arm.b=w;
   v.arms.push(arm);w.arms.push(arm);
   for(const t of arm.path)arm.length+=distance(t.a.p,t.b.p);
   if(arm.length>26||arm.path.some(t=>directed.has(t.i)))continue;
   for(const t of arm.path){
    const a=t.a.p,b=t.b.p,p=mix(a,b,.5),q=t.c?mix(p,t.c,.5):p;
    arm.cost+=distance(a,b)*(1+.08*field.cost(q)+(wet(...q)?1.4:0));
   }
   arms.push(arm);
  }
  // Restrict alternatives to a local cycle near a relocated seat. Check
  // against the remaining network each time so paired cuts cannot isolate it.
  for(const arm of arms.sort((a,b)=>b.cost-a.cost)){
   if(arm.a.town||arm.b.town||arm.length<3)continue;
   if((!arm.a.moved&&!arm.b.moved)||arm.locked)continue;
   const limit=Math.min(36,arm.length*1.65),queue=[arm.a],dist=new Map([[arm.a,0]]),via=new Map();
   for(const v of queue){
    if(dist.has(arm.b))break;
    for(const t of v.arms){
     if(t===arm||t.cut||!t.cost)continue;
     const w=other(t,v),length=dist.get(v)+t.length;
     if(length>limit||length>=(dist.get(w)??Infinity))continue;
     dist.set(w,length);via.set(w,t);queue.push(w);
    }
   }
   if(!dist.has(arm.b))continue;
   // Retain the replacement corridor, including both of its end forks.
   for(let w=arm.b;w!==arm.a;w=other(via.get(w),w))via.get(w).locked=true;
   arm.cut=true;
   for(const e of arm.path)e.keep=false;
   if(inspect)inspect({kind:'bypass',start:arm.a.p,end:arm.b.p,length:arm.length,via:dist.get(arm.b)});
  }
  // Two nearby decks can share one crossing when their far ends already
  // meet on dry ground. Move the other fork upstream of the retained deck.
  function sameBank(a,b){
   const seen=new Set([a]),queue=[[a,0]];
   for(const [v,length] of queue){
    if(v===b)return true;
    if(v.town)continue;
    for(const t of v.adj){
     if(!t.keep||directed.has(t.i))continue;
     const w=other(t,v),next=length+distance(v.p,w.p);
     if(next>12||seen.has(w)||wet(...w.p)||wet(...mix(v.p,w.p,.5)))continue;
     queue.push([w,next]);seen.add(w);
    }
   }
   return false;
  }
  function combine(host,a,b,e,u,v){
   if(u.town||v.town||a.town||[u,v,a].some(p=>p.adj.filter(t=>t.keep).length!==2))return;
   const lead=u.adj.find(t=>t.keep&&t!==e),q=other(lead,u);
   if(directed.has(lead.i)||wet(...q.p)||q===a||q.town||q.degree!==2||lead===host)return;
   const d=distance(a.p,q.p);
   if(d<1.8||d>4.6||!sameBank(b,v))return;
   const arm=a.adj.find(t=>t.keep&&t!==host),heading=arm.c||other(arm,a).p;
   const angle=(p,r)=>Math.atan2(r[1]-p[1],r[0]-p[0]);
   const h=angle(a.p,heading),gap=angle(a.p,q.p)-h;
   const turn=Math.atan2(Math.sin(gap),Math.cos(gap));
   if(Math.abs(turn)>1.48)return;
   const theta=h+Math.sign(turn)*Math.min(.39,Math.abs(turn));
   const c=round([a.p[0]+d*.32*Math.cos(theta),a.p[1]+d*.32*Math.sin(theta)]);
   const tail=lead.c||u.p,ctrl=round(mix(q.p,tail,d*.29/distance(q.p,tail)));
   const m=round(mix(c,ctrl,.5));
   if(vertices.has(m.join()))return;
   const ceiling=Math.max(field.cost(a.p),field.cost(q.p))+1;
   for(const [p,r,s] of [[a.p,c,m],[m,ctrl,q.p]]){
    for(let j=0;j<=32;j++){
     const t=j/32,x=mix(mix(p,r,t),mix(r,s,t),t);
     if(wet(...x)||field.cost(x)>ceiling)return;
    }
   }
   const mid=node(m),i=e.i;
   e.keep=lead.keep=false;
   for(const edge of [{a,b:mid,c,i},{a:mid,b:q,c:ctrl,i}]){
    edge.a.adj.push(edge);edge.b.adj.push(edge);
    edges.push(edge);parts[i].push(edge);edge.split=true;
   }
   if(inspect)inspect({kind:'ford',start:u.p,end:a.p,ramps:[[{a:a.p,c,b:m},{a:m,c:ctrl,b:q.p}]]});
   return true;
  }
  const crossings=new Map(),used=new Set();
  for(const e of edges){
   const {a,b}=e;
   if(!e.keep||e.c||(!a.moved&&!b.moved)||directed.has(e.i)||distance(a.p,b.p)<1.4)continue;
   if(wet(...a.p)||wet(...b.p)||!wet(...mix(a.p,b.p,.5)))continue;
   for(const [u,v] of [[a,b],[b,a]]){
    nearby(u.p,2.3,p=>{
     const host=crossings.get(p);
     if(!host?.keep||!e.keep||used.has(host)||used.has(e)||distance(p.p,u.p)>2.3)return;
     const r=other(host,p);
     if(distance(r.p,v.p)>2.3||distance(r.p,u.p)<2.4)return;
     if(combine(host,p,r,e,u,v)){used.add(host);used.add(e)}
    });
   }
   crossings.set(a,e);crossings.set(b,e);
  }
  // Cutting a second loop at a neighbouring fork can expose a new tail.
  if(used.size||arms.some(arm=>arm.cut)){
   for(const v of vertices.values()){v.order=0;v.live=false;v.parent=v.via=null}
   trace();
  }
  // Rebuild the junction graph after the landing and gate changes. The
  // old arms can now end in the middle of a road. Keep every castle as a
  // stop, including one whose access lies inside an original SVG stroke.
  const hubs=[],runs=[],visited=new Set();
  const active=v=>v.adj.filter(e=>e.keep);
  for(const v of vertices.values()){
   const n=active(v).length;
   if(n&&(v.town||n!==2)){v.runs=[];hubs.push(v)}
  }
  for(const a of hubs)for(const first of active(a)){
   if(visited.has(first))continue;
   let v=a,e=first;
   const path=[],points=[a],run={a,path,points,length:0};
   do{
    visited.add(e);path.push(e);
    const w=other(e,v);
    run.length+=distance(v.p,w.p);points.push(w);v=w;
    if(v.runs)break;
    e=v.adj.find(t=>t.keep&&t!==e);
   }while(e&&!visited.has(e));
   if(!v.runs||v===a||path.some(t=>directed.has(t.i)))continue;
   run.b=v;runs.push(run);a.runs.push(run);v.runs.push(run);
  }
  // A longer strand may shadow several shorter roads. Only reuse an
  // existing two-way corridor that follows the same strip in both directions.
  function shadows(path,track,limit){
   const sq=limit*limit;
   return path.every(v=>track.some(w=>(v.p[0]-w.p[0])**2+(v.p[1]-w.p[1])**2<=sq));
  }
  function samples(run){
   return run.samples??=run.points.concat(run.path.filter(e=>e.c).map(e=>({
    p:mix(mix(e.a.p,e.b.p,.5),e.c,.5)
   })));
  }
  for(const run of runs.sort((a,b)=>b.length-a.length)){
   const {a,b,length}=run;
   if(length<8||length>96||run.locked||a.runs.length<2||b.runs.length<2)continue;
   // The Dongguan river valley and the north approach to Guangling
   // have an intermediate gate across several short connector arms.
   const gate=gatesById.get('dongguan');
   const valley=gate&&distance(a.p,gate.p)<32&&distance(b.p,gate.p)<32;
   const cap=length*(valley?1.62:1.34),dist=new Map([[a,0]]),via=new Map(),queue=[a];
   for(const v of queue){
    if(v===b)continue;
    for(const link of v.runs){
     if(link===run||link.cut)continue;
     const w=other(link,v),d=dist.get(v)+link.length;
     if(d>cap||d>=(dist.get(w)??Infinity)||d+distance(w.p,b.p)>cap)continue;
     dist.set(w,d);via.set(w,link);queue.push(w);
    }
   }
   if(!via.has(b))continue;
   const alternate=[];
   for(let v=b;v!==a;v=other(via.get(v),v))alternate.push(via.get(v));
   // Sampling the knots alone can equate two very different arches
   // whose endpoints coincide. Include the middle of each quadratic.
   const track=alternate.flatMap(r=>r.points);
   const through=id=>track.some(v=>v!==a&&v!==b&&v===gatesById.get(id));
   if(dist.get(b)>length*1.34&&!through('dongguan'))continue;
   const width=through('guangling')&&dist.get(b)<length*1.13?20:valley?12:Math.min(12,3+length*.145);
   const route=alternate.flatMap(samples),strand=samples(run);
   if(!shadows(strand,route,width)||!shadows(route,strand,width))continue;
   for(const link of alternate)link.locked=true;
   run.cut=true;
   for(const e of run.path)e.keep=false;
   if(inspect)inspect({kind:'corridor',start:a.p,end:b.p,length,via:dist.get(b)});
  }
  if(runs.some(r=>r.cut)){
   for(const v of vertices.values()){v.order=0;v.live=false;v.parent=v.via=null}
   trace();
  }
  // A fork can become a two-arm hairpin when its old landing disappears.
  // Smooth only through bends, never a live fork, a gate or a one-way edge.
  trimBends(vertices,parts,edges,nearby,wet,field,directed,inspect,hubs,gatesById);
  return parts.map((path,i)=>{
   if(path.every(e=>e.keep&&!e.split))return trails[i];
   let d='',last;
   for(const {a,b,c,keep} of path)if(keep){
    if(a!==last)d+='M'+pair(a.p);
    d+=c?'Q'+pair(c)+' '+pair(b.p):'L'+pair(b.p);
    last=b;
   }
   return d||trails[i].split(/[LQ]/,1)[0];
  });
 }
 function trimBends(vertices,parts,edges,nearby,wet,field,directed,inspect,hubs,gates){
  const other=(e,v)=>e.a===v?e.b:e.a,round=p=>p.map(n=>+n.toFixed(3));
  const live=v=>v.adj.filter(e=>e.keep);
  const direction=(a,b)=>Math.atan2(b[1]-a[1],b[0]-a[0]);
  const turn=(a,b)=>Math.abs(Math.atan2(Math.sin(a-b),Math.cos(a-b)));
  const heading=(v,e)=>direction(v.p,e.c||other(e,v).p);
  function choices(start,first){
   const list=[],cut=[];
   let v=start,length=0,t=first;
   while(t&&cut.length<9){
    if(directed.has(t.i)||t.rebend)break;
    const w=other(t,v);
    length+=distance(v.p,w.p);
    if(w===start||length>12)break;
    cut.push(t);
    const arms=live(w);
    const through=!w.town&&arms.length===2;
    const nextEdge=through&&arms.find(x=>x!==t);
    // Follow the retained tangent back into the new bend.
    const h=through?heading(w,nextEdge)+Math.PI:heading(w,t);
    list.push({v:w,p:w.p,h,length,cut:cut.slice(),through});
    if(through&&!nextEdge.c&&!directed.has(nextEdge.i)&&!wet(...w.p)&&
       wet(...mix(w.p,other(nextEdge,w).p,.5))){
     // Carry a straight bridge approach a little farther inland before
     // turning, without altering the crossing line or either bank.
     const p=round([w.p[0]+.6*Math.cos(h),w.p[1]+.6*Math.sin(h)]);
     if(!vertices.has(p.join())&&clearArc(w.p,mix(w.p,p,.5),p,0))
      list.push({v:w,p,h,length,cut:cut.slice(),through,landing:nextEdge});
    }
    // A submerged fork can be the third side of a folded crossing. Keep
    // the through bridge and branch from its dry approach on the same bank.
    if(!through&&!w.town&&arms.length===3&&wet(...w.p)){
     for(const side of arms)if(side!==t){
      let u=w,edge=side;
      for(let i=0;i<4;i++){
       if(directed.has(edge.i))break;
       const host=other(edge,u),branch=live(host);
       if(host.town||branch.length!==2||distance(w.p,host.p)>6)break;
       if(!wet(...host.p))list.push({v:host,p:host.p,h:heading(host,edge),length,cut:cut.slice(),host:true});
       u=host;edge=branch.find(x=>x!==edge);
      }
     }
    }
    if(!through)break;
    v=w;
    t=nextEdge;
   }
   return list;
  }
  // Check the whole road bed along the normal. Only the end caps need
  // discs, and alternative bends frequently share the same two caps.
  const caps=new Map();
  function clearCap(p,r){
   const key=p.join()+'/'+r;
   if(caps.has(key))return caps.get(key);
   let dry=!wet(...p);
   for(let k=0;k<32&&dry;k++){
    const h=k*Math.PI/16,x=Math.cos(h),y=Math.sin(h);
    for(let t=r;t>0;t-=.08)if(wet(p[0]+t*x,p[1]+t*y)){dry=false;break}
   }
   caps.set(key,dry);return dry;
  }
  function clearArc(a,c,b,r){
   if(!clearCap(a,r)||!clearCap(b,r))return false;
   const n=Math.max(16,Math.ceil((distance(a,c)+distance(c,b))*18));
   for(let j=1;j<n;j++){
    const t=j/n,u=mix(a,c,t),v=mix(c,b,t),p=mix(u,v,t);
    if(wet(...p))return false;
    const len=distance(u,v)||1,x=(v[1]-u[1])/len,y=(u[0]-v[0])/len;
    for(let offset=r;offset>0;offset-=.07){
     if(wet(p[0]+offset*x,p[1]+offset*y)||wet(p[0]-offset*x,p[1]-offset*y))return false;
    }
   }
   return true;
  }
  const side=(a,b,p)=>(b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0]);
  function line(a,c,b){
   return c?Array.from({length:17},(_,j)=>mix(mix(a,c,j/16),mix(c,b,j/16),j/16)):[a,b];
  }
  function intersects(pair,removed){
   const existing=new Set();
   for(const {a,c,b} of pair){
    const points=line(a,c,b);
    nearby(c,14,v=>{for(const e of v.adj)if(e.keep&&!removed.has(e))existing.add(e)});
    for(const e of existing){
     const road=e.poly??=line(e.a.p,e.c,e.b.p);
     for(let i=1;i<points.length;i++)for(let j=1;j<road.length;j++){
      const x=points[i-1],y=points[i],u=road[j-1],v=road[j];
      if(side(x,y,u)*side(x,y,v)<-1e-15&&side(u,v,x)*side(u,v,y)<-1e-15)return true;
     }
    }
   }
   return false;
  }
  function reroute(v,left,right,soft){
   const options=[];
   for(const a of left)for(const b of right){
    const d=distance(a.p,b.p),h=direction(a.p,b.p);
    if(d<1.2||a.length+b.length-d<.15||(a.host&&b.host))continue;
    const x=turn(h,a.h),y=turn(h+Math.PI,b.h);
    if((x>1.6&&a.through)||(y>1.6&&b.through))continue;
    if(wet(...a.p)||wet(...b.p))continue;
    const tight=soft?Math.max(0,4-a.length)+Math.max(0,4-b.length):0;
    options.push({a,b,d,h,cost:a.length+b.length+3*(x+y)+tight*2.5});
   }
   options.sort((a,b)=>a.cost-b.cost);
   for(const r of [.52,.34])for(const {a,b,d,h} of options){
    if(!clearCap(a.p,r)||!clearCap(b.p,r))continue;
    const control=(arm,angle)=>{
     const limit=arm.host ? .38 : arm.through ? 0 : arm.v.town ? 1.3 : .30;
     const diff=Math.atan2(Math.sin(angle-arm.h),Math.cos(angle-arm.h));
     const theta=arm.h+Math.sign(diff)*Math.min(limit,Math.abs(diff));
     return round([arm.p[0]+Math.cos(theta)*d*.29,arm.p[1]+Math.sin(theta)*d*.29]);
    };
    const c=control(a,h),f=control(b,h+Math.PI);
    const removed=new Set([...a.cut,...b.cut]);
    const offsets=[0,.65,-.65,1.3,-1.3,2.1,-2.1];
    if(d>10&&wet(...v.p))offsets.push(null);
    for(const offset of offsets){
     if(Math.abs(offset)>d*.42)continue;
     const ctrls=[c,f];
     if(offset===null){
      // On a narrow shelf, follow the level of the downstream landing
      // along the bank instead of cutting across a meander.
      const reverse=a.p[0]>b.p[0];
      const [start,u,z,end]=reverse?[b.p,f,c,a.p]:[a.p,c,f,b.p];
      const finish=round(mix(end,z,.2));
      const shelf=t=>round([mix(start,end,t)[0],finish[1]+.45*(.75-t)]);
      ctrls.splice(0,2,round(mix(start,u,.26)),shelf(.15),shelf(.36),shelf(.58),shelf(.72),finish);
      if(reverse)ctrls.reverse();
     }
     if(offset)for(const u of [.62,.38]){
      const p=mix(a.p,b.p,u);
      ctrls.splice(1,0,round([p[0]-Math.sin(h)*offset,p[1]+Math.cos(h)*offset]));
     }
     const points=[a.p,...ctrls.slice(1).map((x,i)=>round(mix(ctrls[i],x,.5))),b.p];
     const pair=ctrls.map((c,i)=>({a:points[i],c,b:points[i+1]}));
     if(points.slice(1,-1).some(p=>vertices.has(p.join())))continue;
     if(pair.some(e=>turn(direction(e.a,e.c),direction(e.c,e.b))>1.85||distance(e.a,e.b)<.1))continue;
     const limit=Math.max(field.cost(a.p),field.cost(b.p))+2;
     if(pair.some(e=>field.cost(e.c)>limit||!clearArc(e.a,e.c,e.b,r)))continue;
     if(intersects(pair,removed))continue;
     const i=a.cut[0].i;
     for(const end of [a,b])if(end.landing){
      end.v.p=end.p;end.landing.split=true;end.landing.poly=null;
     }
     for(const edge of removed)edge.keep=false;
     let start=a.v;
     for(const {c,b:p} of pair){
      const end=p===b.p?b.v:{p,adj:[]};
      const e={a:start,b:end,c,i,keep:true,rebend:true,split:true};
      parts[i].push(e);start.adj.push(e);end.adj.push(e);edges.push(e);
      start=end;
     }
     if(inspect)inspect({kind:'bend',start:v.p,r,pair,bank:!!(a.host||b.host)});
     return;
    }
   }
  }
  // Where a long sweep cannot fit, trim the two incident curves in place.
  // Their de Casteljau controls give the exact entry and departure tangents.
  function fillet(v,arms,folded){
   if(arms.some(e=>directed.has(e.i)||e.rebend))return;
   const [l,r]=arms,removed=new Set(arms);
   // Folded spurs often double back along the same road. Cut farther
   // back on both arms to clear the overlap before fitting the return.
   const span=Math.min(folded?2.6:1.9,...arms.map(e=>distance(v.p,other(e,v).p)*(folded ? .96 : .78)));
   function trim(e,size,weight){
    const p=v.p,q=other(e,v).p,c=e.c||mix(p,q,.5),t=size/distance(p,q);
    const u=mix(p,c,t),w=mix(c,q,t),x=mix(u,w,t);
    return {e,p:round(x),c:round(mix(x,u,weight)),outer:e.c&&round(w)};
   }
   const trims=folded?[1,.91,.84,.78,.7,.64,.54,.4].flatMap(t=>[.48,.32,.65,.82].map(w=>[t,t,w]))
    .concat([[.54,.351,.82],[.351,.54,.82]]):[[1,1,.64],[.76,.76,.64],[.52,.52,.64],[.32,.32,.64],[.22,.22,.64],
    [1,.62,.28],[.62,1,.28],[1,.84,.22],[.84,1,.22],[1,1,.22],[.32,.32,.22]];
   for(const [left,right,weight] of trims){
    if(span*Math.min(left,right)<.14)continue;
    const a=trim(l,span*left,weight),b=trim(r,span*right,weight);
    const m=round(mix(a.c,b.c,.5));
    if(distance(a.p,b.p)<.10||[a.p,m,b.p].some(p=>vertices.has(p.join())))continue;
    const pair=[{a:a.p,c:a.c,b:m},{a:m,c:b.c,b:b.p}];
    if(pair.some(e=>turn(direction(e.a,e.c),direction(e.c,e.b))>1.88))continue;
    // Inside an existing span, keep the centreline submerged. On land,
    // leave a dry shoulder. A water/land transition stays at its bank.
    const deck=wet(...v.p),landing=wet(...a.p)!==wet(...b.p);
    if(landing){
     // On an existing approach only a single transition is allowed.
     let crossings=0,last=wet(...a.p);
     for(const {a,c,b} of pair)for(let j=1;j<=32;j++){
      const t=j/32,water=wet(...mix(mix(a,c,t),mix(c,b,t),t));
      if(water!==last)crossings++;
      last=water;
     }
     if(crossings!==1)continue;
    }else if(deck){
     if(pair.some(({a,c,b})=>Array.from({length:33},(_,k)=>k/32)
      .some(t=>!wet(...mix(mix(a,c,t),mix(c,b,t),t)))))continue;
    }else if(pair.some(({a,c,b})=>!clearArc(a,c,b,.31)))continue;
    if(intersects(pair,removed))continue;
    const mid={p:m,adj:[]};
    v.adj=[];
    for(const {e,p,c,outer} of [a,b]){
     const end={p,adj:[e]};
     if(e.a===v)e.a=end;else e.b=end;
     e.c=outer;e.split=true;e.poly=null;
     const link={a:end,b:mid,c,i:e.i,keep:true,rebend:true,split:true};
     end.adj.push(link);mid.adj.push(link);edges.push(link);parts[e.i].push(link);
    }
    if(inspect)inspect({kind:'fillet',start:v.p,deck,landing,pair});
    return;
   }
  }
  // On a narrow shelf a bank can run right up to an existing endpoint.
  // Keep both outer tangents and shift only the common knot. No part of
  // the old shoulder may lose clearance, even next to a fixed approach.
  function shelf(v,arms){
   if(arms.some(e=>!e.c||e.rebend||directed.has(e.i)))return;
   const [a,b]=arms.map(e=>other(e,v).p),removed=new Set(arms);
   if(distance(a,b)<.5||wet(...v.p))return;
   const point=({a,c,b},t)=>mix(mix(a,c,t),mix(c,b,t),t);
   const prior=[{a,c:arms[0].c,b:v.p},{a:v.p,c:arms[1].c,b}];
   for(const weight of [.5,.35,.65,.8,.2])for(const pull of [.6,.8,.4,1,1.2]){
    const c=round(mix(a,arms[0].c,pull)),f=round(mix(b,arms[1].c,pull)),m=round(mix(c,f,weight));
    if(vertices.has(m.join())||!clearCap(m,.34))continue;
    const pair=[{a,c,b:m},{a:m,c:f,b}];
    const safe=pair.every((e,k)=>{
     if(turn(direction(e.a,e.c),direction(e.c,e.b))>1.6)return false;
     const n=Math.max(40,Math.ceil((distance(e.a,e.c)+distance(e.c,e.b))*24));
     for(let j=0;j<=n;j++){
      const p=point(e,j/n);
      if(clearCap(p,.34))continue;
      if(!clearCap(p,.16))return false;
      const old=point(prior[k],j/n);
      for(const r of [.30,.26,.22,.18])if(clearCap(old,r)&&!clearCap(p,r))return false;
     }
     return true;
    });
    if(!safe||intersects(pair,removed))continue;
    const start=v.p;
    v.p=m;
    for(const [i,e] of arms.entries()){
     e.c=pair[i].c;e.split=e.rebend=true;e.poly=null;
    }
    if(inspect)inspect({kind:'shelf',start,pair,prior});
    return;
   }
  }
  // Plan from the actual gates. The same junction can move in different
  // projections, or stop being a junction when the seat changes.
  function realign(){
   if(!gates.size)return;
   const nearest=(list,p)=>list.reduce((a,b)=>!a||distance(b.p,p)<distance(a.p,p)?b:a,null);
   const aim=(v,x,y)=>[v.p[0]+x,v.p[1]+y];
   function junction(v,x,y,r){
    const p=aim(v,x,y),local=[];
    nearby(p,r,t=>{if(t.runs)local.push(t)});
    const w=nearest(local,p);
    return w&&distance(w.p,p)<r?w:null;
   }
   const link=(a,b)=>a&&b&&a.runs.find(t=>other(t,a)===b&&t.path.every(e=>e.keep));
   // Each end of the new curve must already be on the corresponding
   // side of the replaced stretch, without crossing a one-way edge.
   function reaches(start,end,removed){
    const q=[start],seen=new Set(q);
    for(const v of q){
     if(v===end)return true;
     for(const e of live(v)){
      if(removed.has(e)||directed.has(e.i))continue;
      const w=other(e,v);
      if(!seen.has(w)&&distance(w.p,start.p)<50){seen.add(w);q.push(w)}
     }
    }
    return false;
   }
   function replace(name,run,u,v,a,b,bends){
    if(!run||!a||!b||!u||!v||a===b||!run.path.every(e=>e.keep))return;
    const x=run.points.indexOf(u),y=run.points.indexOf(v);
    if(x<0||y<0||x===y)return;
    const cut=run.path.slice(Math.min(x,y),Math.max(x,y));
    const removed=new Set(cut);
    if(!reaches(u,a,removed)||!reaches(v,b,removed))return;
    const draw=plan(name,u,v,a,b,bends,removed,cut[0].i);
    if(!draw)return;
    draw();
    return true;
   }
   function plan(name,u,v,a,b,bends,removed,i){
    const d=distance(a.p,b.p),h=direction(a.p,b.p);
    for(const [start,end,arm=.32] of bends){
     const c=round(aim(a,d*arm*Math.cos(h+start),d*arm*Math.sin(h+start)));
     const f=round(aim(b,-d*arm*Math.cos(h+end),-d*arm*Math.sin(h+end)));
     const p=round(mix(c,f,.5));
     const pair=[{a:a.p,c,b:p},{a:p,c:f,b:b.p}];
     if(name==='fork'&&pair.some(e=>field.cost(e.c)>Math.max(field.cost(a.p),field.cost(b.p))+2))continue;
     if(vertices.has(p.join())||pair.some(e=>!clearArc(e.a,e.c,e.b,.34))||intersects(pair,removed))continue;
     return ()=>{
      for(const e of removed)e.keep=false;
      const mid={p,adj:[]};
      for(const e of [{a,b:mid,c},{a:mid,b,c:f}]){
       Object.assign(e,{i,keep:true,split:true,rebend:true});
       e.a.adj.push(e);e.b.adj.push(e);parts[i].push(e);edges.push(e);
      }
      if(inspect)inspect({kind:'approach',name,start:u.p,end:v.p,pair});
     };
    }
   }
   // After removing a bypass the surviving roads may now run together
   // well beyond the old junction. Walk through retired junctions, but
   // stop at live branches, castles and one-way roads. An explicit
   // comparison across banks may follow an existing bridge.
   function lead(start,e,across=false){
    const path=[],points=[start];
    let v=start,len=0;
    while(e&&!directed.has(e.i)&&(across||!e.rebend)&&len<(across?52:42)){
     const w=other(e,v);
     if(w===start||!across&&(wet(...w.p)||wet(...mix(v.p,w.p,.5))))break;
     path.push(e);points.push(w);len+=distance(v.p,w.p);
     const out=live(w);
     if(w.town||out.length!==2)break;
     e=out.find(t=>t!==e);v=w;
    }
    return {path,points};
   }
   function converge(start,host,side){
    // Pair stations by position to allow for different sampling densities.
    let end=0;
    for(const v of host.points.slice(1)){
     const q=nearest(side.points,v.p);
     if(distance(v.p,q.p)>2.5||wet(...mix(v.p,q.p,.5)))break;
     end++;
    }
    for(let j=end;j>=2;j--){
     const a=host.points[j];
     if(distance(a.p,start.p)<12)return;
     const near=side.points.indexOf(nearest(side.points,a.p));
     for(let k=near+2;k<Math.min(side.path.length,near+6);k++){
      const b=side.points[k],next=side.path[k];
      const h=direction(a.p,b.p),enter=heading(a,host.path[j-1])+Math.PI-h;
      const exit=heading(b,next)-h;
      if(Math.cos(enter)<.6||Math.cos(exit)<.6||distance(a.p,b.p)<3)continue;
      if(replace('shared',side,start,b,a,b,[[Math.atan2(Math.sin(enter),Math.cos(enter))*.65,exit]]))return true;
     }
    }
   }
   for(const v of hubs){
    if(v.town||v.runs.length<3)continue;
    const arms=live(v);
    if(arms.length!==3)continue;
    for(let i=0;i<3;i++){
     const a=arms[i],b=arms[(i+1)%3];
     if(turn(heading(v,a),heading(v,b))>.7)continue;
     const l=lead(v,a),r=lead(v,b);
     if(converge(v,l,r)||converge(v,r,l))break;
    }
   }
   // At Langya two old tees joined the east and west bank twice
   // above a third crossing. Keep the southern deck, join both roads
   // back on their own bank. Commit only if BOTH approaches are safe.
   function valley(){
    const city=gates.get('langya'),north=gates.get('dongguan'),west=gates.get('taishan');
    if(!city||!west)return;
    const east=junction(city,-4,-6,1.5),bend=junction(city,-4.8,-13,1.2);
    const fork=north?junction(city,-8,-7,1.5):bend;
    if(!east||!fork||east.town||fork.town||live(east).length!==3||live(fork).length!==3)return;
    const arms=v=>live(v).map(e=>lead(v,e,true));
    const from=arms(fork),to=v=>from.find(r=>r.points.at(-1)===v);
    const via=bend&&bend!==fork&&live(bend).length===3&&!bend.town;
    const loop=to(via?bend:east);
    const up=north?to(north):from.find(r=>r.points.at(-1).p[1]<city.p[1]-42);
    const left=to(west)||from.find(r=>distance(r.points.at(-1).p,west.p)<4);
    const south=arms(east).find(r=>r.points.at(-1).p[1]>city.p[1]+10);
    if(!loop||!up||!left||!south||new Set([loop,up,left]).size!==3)return;
    const high=nearest(up.points,aim(east,.4,north?-7.5:-8.7)),low=nearest(left.points,aim(city,-10.3,-6));
    const bank=nearest(south.points,aim(east,-3,3.3));
    const head=(r,v)=>r.path.slice(0,r.points.indexOf(v));
    const cut=new Set([...loop.path,...head(up,high),...head(left,low)]);
    if(![high,low,bank].every(v=>v!==fork&&v!==east)||!reaches(bank,east,cut))return;
    // Some later openings keep a second road to the northern pass.
    // Bring its upper arm into Dongguan before removing the lower loop.
    let pass;
    if(via){
     const extra=arms(bend),down=extra.find(r=>r.points.at(-1)===east);
     const ridge=extra.find(r=>r.points.at(-1).p[1]<north.p[1]-18);
     if(!down||!ridge)return;
     const point=nearest(ridge.points,aim(north,-3,1.3));
     for(const e of [...down.path,...head(ridge,point)])cut.add(e);
     pass=plan('langya-pass',bend,point,north,point,[[-.62,1.42],[-.25,1.38]],cut,ridge.path[0].i);
     if(!pass)return;
    }
    // The old junction sits on the waterline. Extend the existing
    // straight bridge approach inland, then turn north on dry ground.
    const span=south.path[0],spur=live(east).find(e=>other(e,east)===city);
    if(span.c||!spur?.c||directed.has(spur.i))return;
    const old=east.p,landing=round(mix(old,south.points[1].p,-.52));
    const toward=round([landing[0]+2.2,landing[1]-.65]);
    if(vertices.has(landing.join())||!clearArc(landing,toward,city.p,.34))return;
    east.p=landing;
    span.poly=spur.poly=null;
    const right=plan('langya-east',fork,high,east,high,[[.84,-.05],[.73,-.12]],cut,up.path[0].i);
    const lower=plan('langya-west',fork,low,low,bank,[[-.46,-1.32],[-.33,-1.22]],cut,left.path[0].i);
    if(right&&lower){right();lower();pass?.();spur.c=toward;spur.poly=null;span.split=spur.split=true}
    else{east.p=old;span.poly=spur.poly=null}
   }
   valley();
   // The two Yidu approaches used overlapping bridge decks. Retain
   // the northern span and split the road on its far (dry) landing.
   function yidu(){
    const gate=gates.get('yidu');
    if(!gate)return;
    const fork=junction(gate,5.5,3,1.2);
    if(!fork||fork.town||live(fork).length!==4)return;
    const routes=live(fork).filter(e=>other(e,fork).p[1]<fork.p[1]&&other(e,fork).p[0]>fork.p[0]-.5).map(e=>lead(fork,e,true));
    if(routes.length!==2||routes.some(r=>!r.path.length))return;
    const [up,out]=routes.sort((a,b)=>a.points[1].p[0]-b.points[1].p[0]);
    const head=nearest(up.points,aim(fork,4,-4.3)),tip=nearest(up.points,aim(fork,4,-6.3));
    const east=nearest(out.points,aim(fork,7,-3));
    const j=up.points.indexOf(head),k=up.points.indexOf(tip),n=out.points.indexOf(east);
    if(j<2||k<=j||n<3||!wet(...head.p))return;
    const cut=new Set([...up.path.slice(j,k),...out.path.slice(0,n)]);
    const tee={p:round(aim(head,1.15,-.52)),adj:[]};
    if(vertices.has(tee.p.join())||!clearCap(tee.p,.34))return;
    if(intersects([{a:head.p,b:tee.p,c:mix(head.p,tee.p,.5)}],cut))return;
    const top=plan('yidu-north',fork,tip,tee,tip,[[1.32,.38,.21],[1.23,.38,.24]],cut,up.path[j].i);
    const right=plan('yidu-east',fork,east,tee,east,[[-.98,-.28,.21],[-1.04,-.31,.25]],cut,out.path[0].i);
    if(!top||!right)return;
    const i=up.path[j].i,e={a:head,b:tee,i,split:true,keep:true};
    top();right();
    head.adj.push(e);tee.adj.push(e);parts[i].push(e);edges.push(e);
   }
   yidu();
   // At the Wusun lake outlet the usable strip narrows just above the
   // landing. Split the existing curve a little farther along its tangent.
   function lakeside(){
    const gate=gates.get('wusun');
    if(!gate)return;
    const fork=junction(gate,.5,-4.4,1);
    if(!fork||fork.town||live(fork).length!==4)return;
    const arms=live(fork).filter(e=>other(e,fork).p[0]>fork.p[0]).map(e=>lead(fork,e,true));
    if(arms.length!==2||arms.some(r=>!r.path.length))return;
    const [north,east]=arms.sort((a,b)=>a.points.at(-1).p[1]-b.points.at(-1).p[1]);
    const high=nearest(north.points,aim(fork,5,-9.5)),a=nearest(east.points,aim(fork,5.4,-5));
    const arc=east.path[east.points.indexOf(a)],end=arc&&other(arc,a);
    if(!arc?.c||a===fork||high===fork||!wet(...end.p))return;
    const t=.30,c=round(mix(a.p,arc.c,t)),f=round(mix(arc.c,end.p,t));
    const split={p:round(mix(c,f,t)),adj:[]};
    if(!clearArc(a.p,c,split.p,.34)||vertices.has(split.p.join()))return;
    const cut=new Set(north.path.slice(0,north.points.indexOf(high)));
    const branch=plan('wusun',fork,high,split,high,[[.41,.54,.13],[.41,.54,.09],[.35,.54,.15],[.29,.54,.12],[.26,.54,.16]],cut,north.path[0].i);
    if(!branch)return;
    branch();
    arc.a=a;arc.b=split;arc.c=c;arc.split=true;arc.poly=null;
    const tail={a:split,b:end,i:arc.i,c:f,keep:true,split:true};
    end.adj[end.adj.indexOf(arc)]=tail;
    split.adj.push(arc,tail);edges.push(tail);parts[arc.i].push(tail);
   }
   lakeside();
   // At a short fan, compare by distance along the rendered curves.
   // Comparing just the vertices misses heavily resampled banks and
   // quadratic bends with only two knots. Never cross an active gate.
   function stations(v,e){
    const r=lead(v,e,true),sample=[v.p],at=[0];
    let length=0;
    for(let j=0;j<r.path.length;j++){
     const a=r.points[j].p,b=r.points[j+1].p,c=r.path[j].c;
     let last=a;
     for(const p of line(a,c,b).slice(1)){
      const step=distance(last,p);
      while(sample.length*.25<=length+step)sample.push(mix(last,p,(sample.length*.25-length)/step));
      length+=step;last=p;
     }
     at.push(length);
    }
    return {...r,sample,at};
   }
   function extend(v,host,side,reach){
    for(let j=host.path.length-1;j>0;j--){
     const length=host.at[j],a=host.points[j];
     if(length>reach+.5||length<2||!clearCap(a.p,.34))continue;
     const straight=heading(a,host.path[j-1])+Math.PI,along=heading(a,host.path[j]);
     for(let k=1;k<=side.path.length;k++){
      const b=side.points[k],d=distance(a.p,b.p);
      if(side.at[k]<length+.9||side.at[k]>length+10||d<1.15||d>10)continue;
      const h=direction(a.p,b.p),exit=side.path[k]?heading(b,side.path[k])-h:0;
      if(turn(h,straight)>1.32||turn(h,along)>1.32||Math.cos(exit)<.5)continue;
      const sign=Math.sin(h-along)<0?-1:1;
      const bends=[];
      for(const angle of [.42,.34,.26]){
       const start=along+sign*angle;
       if(turn(start,straight)>.77||turn(start,h)>1.0)continue;
       for(const arm of [.32,.21,.42,.14])bends.push([start-h,exit,arm]);
      }
      if(bends.length&&replace('fork',side,v,b,a,b,bends))return true;
     }
    }
   }
   function shorten(v){
    const arms=live(v);
    if(v.town||arms.length<3)return;
    const tracks=new Map();
    function track(e){
     if(!tracks.has(e))tracks.set(e,stations(v,e));
     return tracks.get(e);
    }
    for(let i=0;i<arms.length;i++)for(let j=i+1;j<arms.length;j++){
     if(turn(heading(v,arms[i]),heading(v,arms[j]))>.7)continue;
     const l=track(arms[i]),r=track(arms[j]);
     let k=1;
     while(k<Math.min(l.sample.length,r.sample.length)&&
       distance(l.sample[k],r.sample[k])<=Math.min(2,.25+.45*k/4))k++;
     if(k<16)continue;
     if(extend(v,l,r,k/4)||extend(v,r,l,k/4))return;
    }
   }
   for(const v of hubs)shorten(v);
   // Enter the existing Runan road from Xiaopei's south gate on the
   // same bank. Keep later forks leading to Ruyin and its own castle.
   const pei=gates.get('qiao'),liang=gates.get('liang');
   if(pei&&gates.has('runan')){
    const east=junction(pei,9,0,3),south=junction(pei,0,32,3);
    const spur=link(pei,east);
    const stem=south?.runs.find(t=>t.length>60&&other(t,south).p[1]<pei.p[1]-15);
    const branch=east?.runs.find(t=>other(t,east).p[1]>pei.p[1]+18);
    if(spur&&stem&&branch&&stem.path.every(e=>e.keep)){
     for(const dy of [13,14.5,11,10,16]){
      const target=nearest(stem.points,aim(pei,-1,dy));
      if(replace('qiao',branch,east,other(branch,east),pei,target,[[-.32,.18],[-.16,.15],[.16,-.1],[-.4,.42],[.32,-.18]]))break;
     }
    }
   }
   if(liang&&pei){
    const north=junction(liang,4,-12,3),east=junction(pei,11,-4,3);
    const road=link(north,east);
    if(road){
     const target=nearest(road.points,aim(liang,5,8));
     replace('liang',road,north,target,liang,target,[[.26,.43],[-.1,.35],[.2,.18]]);
    }
   }
   // Leave the southeast crossing for the coast road. Xuantu can
   // approach Liaodong by the upland on the north side of both streams.
   const dong=gates.get('liaodong'),xu=gates.get('xuantu');
   if(dong&&xu){
    const from=junction(dong,3,4,2.8),to=junction(xu,15,11,3);
    replace('liaodong',link(from,to),from,to,dong,xu,[[.38,.21],[.17,.38],[.27,-.15],[-.32,-.15]]);
   }
   // The southern pair at Taiyuan met at the tip of a V. Move the west
   // road onto the south approach inland, then round the exposed tip.
   const tai=gates.get('taiyuan');
   if(tai){
    const tip=junction(tai,18,8,2.3);
    const west=tip?.runs.find(t=>other(t,tip).p[0]<tip.p[0]-30);
    const south=tip?.runs.find(t=>other(t,tip).p[1]>tip.p[1]+26);
    if(west&&south&&south.path.every(e=>e.keep)){
     const start=nearest(west.points,aim(tip,-11,4)),end=nearest(south.points,aim(tip,-3,4));
     replace('taiyuan',west,start,tip,start,end,[[-.33,-.56],[-.27,-.35],[-.15,-.38]]);
    }
   }
  }
  realign();
  // Resolve the tightest reversals before spending space on wider bends.
  for(const pass of [0,1,2])for(const v of vertices.values()){
   if(v.town)continue;
   const arms=live(v);
   if(arms.length!==2)continue;
   const angle=turn(heading(v,arms[0]),heading(v,arms[1]));
   if(angle>Math.PI*.75)continue;
   if(pass===2){
    fillet(v,arms,angle<=Math.PI/3);
    if(v.adj.length)shelf(v,arms);
   }else if((angle>Math.PI/3)===!!pass){
    reroute(v,choices(v,arms[0]),choices(v,arms[1]),pass===1);
   }
  }
 }
 const api={survey,fit,share,landings,gates,cityRoads};
 root.GameRoadFit=api;
 if(typeof module==='object'&&module.exports)module.exports=api;
})(globalThis);
