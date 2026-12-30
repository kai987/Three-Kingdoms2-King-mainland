/* Bridge paint follows the visible road. Registered spans still govern
 * tolls, road availability and the protected approaches in map-landscape. */
'use strict';
(function(root){
 const width=14976,height=14400;
 let boundaries,blocks;
 function banks(projection){
  if(!boundaries){
   // An index into alternating runs uses 8 MB instead of a 216 MP bitmap.
   const data=atob(root.GameBridgeBanks),ends=new Uint32Array(data.length);
   let cursor=0,count=0;
   for(let i=0;i<data.length;){
    let n=0,b,shift=0;
    do{
     b=data.charCodeAt(i++);
     n+=(b&127)<<shift;shift+=7;
    }while(b&128);
    ends[count++]=cursor+=n;
   }
   if(cursor!==width*height)throw Error('Invalid bridge shoreline survey');
   blocks=new Uint32Array(Math.ceil(cursor/256));
   for(let i=0,j=0;i<blocks.length;i++){
    while(ends[j]<=i*256)j++;
    blocks[i]=j;
   }
   boundaries=ends;
  }
  const project=projection==='laea'?root.GameMapExtent.fromBase:null;
  return (x,y)=>{
   if(project)[x,y]=project([x,y]);
   x=Math.floor(x*8);y=Math.floor(y*8);
   if(x<0||y<0||x>=width||y>=height)return false;
   const k=y*width+x;
   let run=blocks[k>>8];
   while(boundaries[run]<=k)run++;
   return !!(run&1);
  };
 }

 const distance=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
 const lerp=(a,b,t)=>[a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1])];
 const pair=p=>p.map(v=>+v.toFixed(3)).join(' ');
 // Reorient an oblique crossing around its wet midpoint. Only the short
 // approaches within this run may move. City positions and forks are stops.
 const bezier=(a,b,c,t)=>lerp(lerp(a,b,t),lerp(b,c,t),t);
 // Estimate the local river normal from the two banks, independent of
 // the direction in which the old road entered the water. Weight the centre
 // of the disk more heavily to limit the influence of neighbouring bends.
 const disk=[];
 for(let y=-9;y<=9;y++)for(let x=-9;x<=9;x++){
  const w=1-(x*x+y*y)/100;
  if(w>0)disk.push([x*.4,y*.4,w]);
 }
 function normal([x,y],water){
  let n=0,sx=0,sy=0,xx=0,xy=0,yy=0;
  for(const [u,v,w] of disk){
   if(!water(x+u,y+v))continue;
   n+=w;sx+=w*u;sy+=w*v;xx+=w*u*u;xy+=w*u*v;yy+=w*v*v;
  }
  if(n<1)return;
  xx-=sx*sx/n;xy-=sx*sy/n;yy-=sy*sy/n;
  if(Math.hypot(xx-yy,2*xy)<.08*(xx+yy))return;
  const angle=.5*Math.atan2(2*xy,xx-yy);
  return [-Math.sin(angle),Math.cos(angle)];
 }
 const curve=(c,p)=>'Q'+pair(c)+' '+pair(p);
 const shift=(p,x,y,t)=>[p[0]+x*t,p[1]+y*t];
 const rotations=degrees=>degrees.map(d=>{
  const a=d*Math.PI/180;
  return [Math.sin(a),Math.cos(a)];
 });

 const deviations=[0,7,-7,14,-14,23,-23,34,-34];
 const angles=rotations(deviations);
 const landings=angles.concat(rotations([...deviations,44,-44,52,-52].map(d=>180+d)));

 // Make a tangent transition between the retained road and the bridge.
 // The intermediate controls share a tangent, including on the return leg.
 function approach(anchor,head,u,v,edge,water,field){
  const reach=distance(anchor,head);
  if(reach<.24||reach>15)return;
  const along=((anchor[0]-head[0])*u+(anchor[1]-head[1])*v)/reach;
  if(along<-.4)return;
  const bend=shift(head,u,v,Math.min(1.12,.35*reach));
  const lead=lerp(anchor,edge,.38);
  const c=lerp(lead,lerp(anchor,head,.32),.55);
  const joint=lerp(c,bend,.5);
  if(distance(anchor,c)<.05)return;
  const count=Math.ceil(reach*6);
  for(let j=0;j<=count;j++){
   const t=j/count;
   if(water(...bezier(head,bend,joint,t))||water(...bezier(joint,c,anchor,t)))return;
  }
  const slope=field.cost(joint)-field.cost(lerp(anchor,edge,.45));
  if(slope>2.8)return;
  return {out:curve(c,joint)+curve(bend,head),back:curve(bend,joint)+curve(c,anchor),
   cost:.13*reach+.28*(1-along)+.16*Math.max(0,slope)};
 }

 function crossing(points,start,end,water,field){
  const a=points[start],b=points[end],length=distance(a,b);
  if(length<.68||length>24)return;
  const openLeft=start===0,openRight=end===points.length-1;
  if(openLeft&&openRight)return;
  let left=start,right=end;
  while(left>0&&distance(a,points[left])<4.6&&!points[left-1].wet)left--;
  while(right<points.length-1&&distance(b,points[right])<4.6&&!points[right+1].wet)right++;
  while(left<start&&points[left].boundary===undefined)left++;
  while(right>end&&points[right].boundary===undefined)right--;
  const p=points[left],q=points[right];
  if(!openLeft&&p.wet||!openRight&&q.wet)return;
  const dx=(b[0]-a[0])/length,dy=(b[1]-a[1])/length;
  const mid=points[(start+end)>>1];
  // On the inside of a river bend the two landings can be on the same
  // bank. Take a short continuous dry shoulder there, never cut an island.
  if(!openLeft&&!openRight&&length>=2.1&&length<=8&&distance(mid,lerp(a,b,.5))<1){
   const ceiling=Math.max(field.cost(p),field.cost(q))+2;
   for(const offset of [.7,1.25,1.85,2.45]){
    for(const sign of [-1,1]){
     const k=offset*sign;
     const control=[mid[0]-2*dy*k,mid[1]+2*dx*k];
     let valid=true;
     for(let j=0;j<=100;j++){
      const t=j/100,[x,y]=bezier(p,control,q,t);
      if(water(x,y)||water(x+dy*sign*.21,y-dx*sign*.21)||
         j%10===5&&field.cost([x,y])>ceiling){
       valid=false;break;
      }
     }
     if(valid)return {from:p.boundary,to:q.boundary,d:'Q'+pair(control)+' '+pair(q)};
    }
   }
  }
  // A wet endpoint can be a fixed city, a fork, or a wharf. Never move it
  // to the opposite bank, or extend the approach beyond this road.
  const centre=openLeft?a:openRight?b:mid;
  const axis=normal(centre,water);
  if(!axis||!water(...centre))return;
  let [nx,ny]=axis;
  if(nx*dx+ny*dy<0){nx=-nx;ny=-ny}
  const oblique=Math.abs(nx*dy-ny*dx);
  if(oblique<.105&&distance(mid,lerp(a,b,.5))<.35)return;
  // Where a pair of roads hand off in the channel, the old tangent
  // alone may point to the wrong shore. Test both sides of the normal
  // when the old road runs almost parallel to the water.
  const split=(openLeft||openRight)&&oblique>.82;
  const max=length+Math.min(split ? .85 : .35,.16*length);
  let best=length+.13*(distance(a,p)+distance(b,q))+3.1*oblique*oblique,choice;
  const offsets=openLeft||openRight?[0]:[0,.65,-.65,1.4,-1.4,2.2,-2.2];
  const fixed={out:'',back:'',cost:0};
  for(const offset of offsets){
   const site=shift(centre,-ny,nx,offset);
   // Never skip an island or jump to a different arm of the river.
   if(offset&&[.25,.5,.75,1].some(t=>!water(...lerp(centre,site,t))))continue;
   for(const [sin,cos] of (split?landings:angles)){
    const u=nx*cos-ny*sin,v=ny*cos+nx*sin;
    if(dx*u+dy*v<-.15)continue;
    function shore(sign){
     let t=.08;
     // Look beyond a thin spit with no room to turn. The final
     // survey still stops the boards on each side of dry ground.
     while(t<max){
      if(!water(...shift(site,u,v,sign*t))&&
         (cos>0||!water(...shift(site,u,v,sign*(t+.45)))))break;
      t+=.1;
     }
     if(t>=max||t<.18)return;
     return shift(site,u,v,sign*(t+.16));
    }
    const h=openLeft?p:shore(-1),k=openRight?q:shore(1);
    if(!h||!k)continue;
    const width=distance(h,k);
    if(width>max+.46||width<.78)continue;
    const penalty=width-.32+sin*sin*3.1+.18*Math.abs(offset);
    if(penalty>=best)continue;
    const first=openLeft?fixed:approach(p,h,-u,-v,a,water,field);
    if(!first)continue;
    const last=openRight?fixed:approach(q,k,u,v,b,water,field);
    if(!last)continue;
    const score=penalty+first.cost+last.cost;
    if(score>=best)continue;
    best=score;
    choice={from:p.boundary,to:q.boundary,d:first.out+'L'+pair(k)+last.back};
   }
  }
  return choice;
 }

 // A long deck following the channel often has dry ground running beside
 // it. Compare short paths through the same corridor, including islands.
 // The two ends are fixed. Reject detours that add a crossing or save little.
 function causeway(points,start,end,water,field){
  const a=points[start],b=points[end],len=distance(a,b);
  if(len<3.5||len>65||(end-start)*.1>len*1.75)return;
  const dx=(b[1]-a[1])/len,dy=(a[0]-b[0])/len;
  const n=Math.ceil(len/.67);
  const axis=normal(points[(start+end)>>1],water);
  let prev=[{p:a,offset:0,total:0}];
  for(let i=0;i<=n;i++){
   const p=points[start+Math.round(i*(end-start)/n)];
   const base=lerp(a,b,i/n);
   if(distance(base,p)>5.5)return;
   if(!i)continue;
   const limit=Math.min(12,i*4,(n-i)*4);
   const row=[];
   for(let offset=-limit;offset<=limit;offset++){
    const q=[p[0]+dx*.5*offset,p[1]+dy*.5*offset];
    const price=.008*offset*offset+.055*field.cost(q);
    let total=Infinity,via;
    for(const step of prev){
     const change=offset-step.offset;
     if(Math.abs(change)>4)continue;
     const reach=distance(step.p,q);
     let wet=0;
     if(step.total+price+reach>total)continue;
     for(let j=1;j<=5;j++)if(water(...lerp(step.p,q,(j-.5)/5)))wet++;
     const drift=axis?Math.abs(axis[0]*(q[1]-step.p[1])-axis[1]*(q[0]-step.p[0])):0;
     const cost=step.total+price+reach+wet*(1.5*reach+1.35*drift)+.075*change*change;
     if(cost<total){total=cost;via=step}
    }
    row.push({p:q,offset,total,via});
   }
   prev=row;
  }
  const route=[];
  for(let step=prev[0];step;step=step.via)route.push(step.p);
  route.reverse();
  // A wet endpoint may meet a spit of dry land before the crossing.
  let d='',p=a,wet=0,old=0,runs=Number(a.wet||b.wet),streak=0,dry=0;
  for(let j=start;j<=end;j++){
   if(points[j].wet){
    old++;
    if(j===start||!points[j-1].wet)runs++;
   }
  }
  for(let i=1;i<n;i++){
   const ctrl=route[i],q=i===n-1?b:lerp(ctrl,route[i+1],.5);
   d+='Q'+pair(ctrl)+' '+pair(q);
   const count=Math.ceil((distance(p,ctrl)+distance(ctrl,q))*10);
   for(let k=1;k<=count;k++){
    const now=water(...bezier(p,ctrl,q,k/count));
    // Ignore isolated shore pixels within a span, as in survey().
    if(now){
     wet++;
     dry=0;
     if(++streak===4)runs--;
    }else if(++dry>=2)streak=0;
   }
   p=q;
  }
  if(runs<0||wet>old*.79||old-wet<13)return;
  return {from:a.boundary,to:b.boundary,d};
 }

 function align(origin,stroke,water,field,refine=false){
  const first=origin.slice();
  first.boundary=0;first.wet=water(...origin);
  const points=[first];
  for(const match of stroke.matchAll(/([LQ])([^LQ]+)/g)){
   const a=points.at(-1),c=match[2].split(' ').map(Number),b=c.slice(-2);
   const n=Math.max(1,Math.ceil(distance(a,b)*10));
   for(let j=1;j<=n;j++){
    const p=j===n?b:match[1]==='Q'?bezier(a,c,b,j/n):lerp(a,b,j/n);
    if(j===n)p.boundary=match.index+match[0].length;
    p.wet=water(...p);
    points.push(p);
   }
  }
  for(let i=1;i+1<points.length;i++){
   if(points[i-1].wet===points[i+1].wet)points[i].wet=points[i-1].wet;
  }
  let result='',pos=0;
  for(let j=0;j<points.length;j++){
   if(!points[j].wet)continue;
   const start=j;
   while(points[j+1]?.wet)j++;
   if(j-start<6)continue;
   let fit;
   if(!refine&&j-start>38){
    let stop=j;
    // Group close wet channels only when separated by short sandbars.
    for(let k=j+1;k<points.length&&k-stop<32;k++)if(points[k].wet)stop=k;
    if(stop-start>38){
     let begin=start;
     // Include isolated spray and nearby narrow branches before the main
     // channel when the intervening spit has no usable road vertex.
     for(let k=start-1;k>=0&&begin-k<26;k--){
      if(points[k].boundary<pos)break;
      if(points[k].wet)begin=k;
     }
     let left=begin,right=stop;
     while(left>0&&begin-left<36&&!points[left-1].wet&&!(points[left-1].boundary<pos))left--;
     while(right+1<points.length&&right-stop<36&&!points[right+1].wet)right++;
     while(left<begin&&points[left].boundary===undefined)left++;
     while(right>stop&&points[right].boundary===undefined)right--;
     if(points[left].boundary>=pos&&points[right].boundary!==undefined)
      fit=causeway(points,left,right,water,field);
     if(fit){
      fit.d=align(points[left],fit.d,water,field,true);
      j=stop;
     }
    }
   }
   if(!fit)fit=crossing(points,start,j,water,field);
   if(!fit||fit.from<pos)continue;
   result+=stroke.slice(pos,fit.from)+fit.d;
   pos=fit.to;
  }
  return result+stroke.slice(pos);
 }

 // Flatten only the rendered strokes, including the exact quadratics used
 // at close range. A move always lifts the pen, even between nearby shores.
 function strands(strokes,stops){
  const parts=[],ends=new Map();
  for(const d of strokes){
   let path;
   for(const [,op,args] of d.matchAll(/([MLQ])([^MLQ]+)/g)){
    const values=args.split(' ').map(Number),p=values.slice(-2);
    if(op==='M'){parts.push(path=[p]);continue}
    if(op==='Q'){
     const a=path.at(-1),n=Math.ceil(Math.sqrt(Math.hypot(a[0]+p[0]-2*values[0],a[1]+p[1]-2*values[1])/.08));
     for(let i=1;i<n;i++){
      const t=i/n;
      path.push(lerp(lerp(a,values,t),lerp(values,p,t),t));
     }
    }
    path.push(p);
   }
  }
  // The trunk and the branch can hand a road off in the middle of a river.
  // Join only exact, unambiguous degree-two endpoints, never a fork or pier.
  for(const path of parts)if(path.length>1){
   for(const p of [path[0],path.at(-1)]){
    const key=p.join();
    if(!ends.has(key))ends.set(key,[]);
    ends.get(key).push(path);
   }
  }
  const used=new Set(),result=[];
  for(const path of parts){
   if(used.has(path)||path.length<2)continue;
   used.add(path);
   const line=path.slice();
   for(let side=0;side<2;side++){
    for(;;){
     const end=line.at(-1).join(),adj=ends.get(end);
     if(stops?.has(end))break;
     const next=adj.length===2&&adj.find(p=>!used.has(p));
     if(!next)break;
     used.add(next);
     if(next[0].join()!==end)next.reverse();
     for(let i=1;i<next.length;i++)line.push(next[i]);
    }
    line.reverse();
   }
   result.push(line);
  }
  return result;
 }

 // Use short straight timber spans. A bend can only be replaced by a chord
 // when the road underneath stays inside the deck and no island is cut off.
 function timber(pts,water){
  const out=[pts[0]];
  function span(lo,hi){
   const a=pts[lo],b=pts[hi],dx=b[0]-a[0],dy=b[1]-a[1],sq=dx*dx+dy*dy||1;
   let worst=.19,split;
   for(let i=lo+1;i<hi;i++){
    const [x,y]=pts[i],t=Math.max(0,Math.min(1,((x-a[0])*dx+(y-a[1])*dy)/sq));
    const u=a[0]+dx*t,v=a[1]+dy*t;
    const error=Math.hypot(x-u,y-v);
    if(error>worst||error>.07&&!water(u,v)&&water(x,y)&&worst===.19){
     worst=Math.max(.191,error);split=i;
    }
   }
   if(split!==undefined){span(lo,split);span(split,hi)}
   else out.push(b);
  }
  span(0,pts.length-1);
  return out;
 }

 // Only a registered span may run into a castle or a wet junction.
 // An ordinary access road terminating on open water is a pier.
 function registered(strokes){
  const tiles=new Map();
  for(const path of strands(strokes)){
   for(let i=1;i<path.length;i++){
    const a=path[i-1],b=path[i],n=Math.max(1,Math.ceil(distance(a,b)*3));
    for(let j=0;j<=n;j++){
     const p=lerp(a,b,j/n),key=Math.floor(p[0])+2048*Math.floor(p[1]);
     if(!tiles.has(key))tiles.set(key,[]);
     tiles.get(key).push(p);
    }
   }
  }
  return ([x,y])=>{
   for(let i=Math.floor(x-.42);i<=x+.42;i++)for(let j=Math.floor(y-.42);j<=y+.42;j++){
    const near=tiles.get(i+2048*j);
    if(near?.some(([u,v])=>(u-x)**2+(v-y)**2<.42**2))return true;
   }
   return false;
  };
 }

 // Shape the dirt fan along the actual dry approach, never by extending
 // a straight timber span inland. Stop at a junction or the next channel.
 function apron(samples,wet,edge,dir,head){
  const points=[head];
  let length=0;
  for(let i=edge+dir;samples[i]&&!wet[i]&&length<1.16;i+=dir){
   const p=samples[i];
   if((p[0]-head[0])*(p[0]-samples[edge][0])+(p[1]-head[1])*(p[1]-samples[edge][1])<=0)continue;
   const gap=distance(points.at(-1),p);
   if(gap<.035)continue;
   length+=gap;points.push(p);
  }
  if(length<.24)return '';
  const left=[],right=[];
  let walked=0;
  for(let i=0;i<points.length;i++){
   const p=points[i],a=points[Math.max(0,i-1)],b=points[Math.min(i+1,points.length-1)];
   if(i)walked+=distance(points[i-1],p);
   const t=walked/length,r=.425-.25*t*t*(3-2*t);
   const k=r/(distance(a,b)||1),x=(a[1]-b[1])*k,y=(b[0]-a[0])*k;
   left.push(pair([p[0]+x,p[1]+y]));right.push(pair([p[0]-x,p[1]-y]));
  }
  return 'M'+left.concat(right.reverse()).join('L')+'Z';
 }
 function survey(strokes,water,marked=()=>false,stops,ramps){
  const decks=[];
  for(const line of strands(strokes,stops)){
   const samples=[line[0]];
   for(let i=1;i<line.length;i++){
    const a=line[i-1],b=line[i],n=Math.ceil(distance(a,b)*10);
    for(let j=1;j<=n;j++)samples.push(j===n?b:lerp(a,b,j/n));
   }
   const wet=samples.map(p=>water(...p));
   // Close one noisy pixel in reflected light. Preserve real dry islands.
   for(let i=1;i<wet.length-1;i++)if(wet[i-1]&&wet[i+1])wet[i]=true;
   function landing(edge,dir){
    let inside=samples[edge],outside=samples[edge+dir];
    for(let i=0;i<5;i++){
     const p=lerp(inside,outside,.5);
     if(water(...p))inside=p;else outside=p;
    }
    // Seat a little more timber on a ragged or oblique bank. Sample both
    // shoulders, keeping the head on the road even if it turns sharply.
    const [x,y]=outside,along=samples[edge-dir*2];
    const size=distance(outside,along)||1;
    const dx=.28*(along[1]-y)/size,dy=.28*(x-along[0])/size;
    let pad=.075+.055*(water(x+dx,y+dy)+water(x-dx,y-dy));
    let p=outside;
    for(let i=edge+dir;samples[i];i+=dir){
     const q=samples[i],len=distance(p,q);
     if(wet[i])return p;
     if(len>pad)return lerp(p,q,pad/len);
     pad-=len;p=q;
    }
    return p;
   }
   for(let i=0;i<wet.length;i++){
    if(!wet[i])continue;
    const start=i;
    while(wet[i+1])i++;
    if(i-start<4)continue;
    const openStart=!start,openEnd=i===wet.length-1;
    if((openStart||openEnd)&&!marked(samples[(start+i)>>1])&&
       !marked(samples[start])&&!marked(samples[i]))continue;
    const a=openStart?samples[start]:landing(start,-1);
    const b=openEnd?samples[i]:landing(i,1);
    if(distance(a,b)<.68)continue;
    const middle=samples[(start+i)>>1];
    const length=distance(a,b);
    const u=.28*(a[1]-b[1])/length,v=.28*(b[0]-a[0])/length;
    // A short glancing contact with one bank is not a crossing.
    if(length<1.6&&!marked(middle)&&!(water(middle[0]+u,middle[1]+v)&&water(middle[0]-u,middle[1]-v)))continue;
    if(ramps){
     if(!openStart)ramps.push(apron(samples,wet,start,-1,a));
     if(!openEnd)ramps.push(apron(samples,wet,i,1,b));
    }
    decks.push(timber([a,...samples.slice(start,i+1),b],water));
   }
  }
  return decks;
 }

 function paint(layer,projection,strokes,marked,stops,water=banks(projection)){
  const ramps=[],spans=survey(strokes,water,marked,stops,ramps);
  const line=spans.map(ps=>'M'+ps.map(pair).join('L')).join('');
  const group=layer.ownerDocument.createElementNS(layer.namespaceURI,'g');
  group.setAttribute('class','bridge-trails');
  group.setAttribute('fill','none');
  group.setAttribute('stroke-linejoin','round');
  group.setAttribute('stroke-linecap','butt');
  for(const name of ['shadow','rail','timber','boards']){
   const path=layer.ownerDocument.createElementNS(layer.namespaceURI,'path');
   path.setAttribute('class','span-'+name);
   path.setAttribute('d',line);
   group.append(path);
  }
  const verge=layer.ownerDocument.createElementNS(layer.namespaceURI,'path');
  verge.setAttribute('class','span-approach');
  verge.setAttribute('d',ramps.join(''));
  group.append(verge);
  // Short stone sills sit inside the surveyed footprint, so the deck
  // never grows further inland. Keep them out of the strategic register.
  const feet=[];
  for(const span of spans){
   for(const [p,q] of [[span[0],span[1]],[span.at(-1),span.at(-2)]]){
    const len=distance(p,q);
    if(len>.5)feet.push('M'+pair(p)+'L'+pair(lerp(p,q,.18/len)));
   }
  }
  const sill=layer.ownerDocument.createElementNS(layer.namespaceURI,'path');
  sill.setAttribute('class','span-footings');
  sill.setAttribute('d',feet.join(''));
  group.append(sill);
  layer.append(group);
  layer.setAttribute('data-fitted','');
  return spans;
 }
 const api={banks,align,registered,survey,paint};
 root.GameBridgeFit=api;
 if(typeof module==='object'&&module.exports)module.exports=api;
})(globalThis);
