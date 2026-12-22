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
   const id=1+b*width*2+a;
   if(a>=1116&&a<1208&&b>=354&&b<428&&root.GameMapChronology){
    const [x,y]=root.GameMapChronology.inverse(a+.5,b+.5);
    a=Math.floor(x);b=Math.floor(y);
   }
   const value=cells[(b>>1)*width+(a>>1)];
   return value<16||value&(1<<((a&1)+2*(b&1)))?id:0;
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
   let [x,y]=project(p);
   if(x>1116&&x<1208&&y>354&&y<427.5&&root.GameMapChronology)
    [x,y]=root.GameMapChronology.inverse(x,y);
   const u=x/2-.5,v=y/2-.5;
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
 const api={survey,fit};
 root.GameRoadFit=api;
 if(typeof module==='object'&&module.exports)module.exports=api;
})(globalThis);
