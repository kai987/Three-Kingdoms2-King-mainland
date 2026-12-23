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
 function share(strokes,field,wet,forks,observe){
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
  ramps(paths,field,wet,stops,observe,strokes);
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
 function ramps(paths,field,wet,stops,observe,strokes){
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
 }
 const api={survey,fit,share};
 root.GameRoadFit=api;
 if(typeof module==='object'&&module.exports)module.exports=api;
})(globalThis);
