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
 const angles=[12,-12,24,-24,36,-36,48,-48,60,-60].map(d=>{
  const a=d*Math.PI/180;
  return [Math.sin(a),Math.cos(a)];
 });
 function crossing(points,start,end,water,field){
  const a=points[start],b=points[end],mid=points[(start+end)>>1];
  const length=distance(a,b);
  if(length<2.1||length>20||distance(lerp(a,b,.5),mid)>1)return;
  let left=start,right=end;
  while(left>0&&distance(a,points[left])<3.8&&!points[left-1].wet)left--;
  while(right<points.length-1&&distance(b,points[right])<3.8&&!points[right+1].wet)right++;
  while(left<start&&points[left].boundary===undefined)left++;
  while(right>end&&!points[right].boundary)right--;
  const p=points[left],q=points[right];
  if(p.wet||q.wet||distance(p,a)<1.1||distance(b,q)<1.1)return;
  const dx=(b[0]-a[0])/length,dy=(b[1]-a[1])/length;
  // On the inside of a river bend the two landings can be on the same
  // bank. Take a short continuous dry shoulder there, never cut an island.
  if(length<=8){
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
  let best=length+.02,choice;
  for(const [sin,cos] of angles){
   const u=dx*cos-dy*sin,v=dy*cos+dx*sin;
   function shore(sign,original,anchor){
    const at=t=>[mid[0]+u*sign*t,mid[1]+v*sign*t];
    let t=.1;
    while(t<length&&water(...at(t)))t+=.1;
    if(t>=length||t<.45)return;
    const head=at(t+.13),shift=distance(head,original);
    const reach=distance(anchor,head);
    if(shift>2.8||reach<.75||reach>6.2)return;
    const advance=((anchor[0]-head[0])*u+(anchor[1]-head[1])*v)*sign/reach;
    if(advance<.12)return;
    const control=at(t+.13+Math.min(.95,.34*reach));
    for(let k=0;k<32;k++)if(water(...bezier(head,control,anchor,k/32)))return;
    // Avoid a steep or rocky landing even if it would save timber.
    const cost=field.cost(control)-field.cost(lerp(anchor,original,.4));
    if(cost>1.7)return;
    return {head,control,penalty:shift*.14+(1-advance)*.55+Math.max(0,cost)*.25};
   }
   const first=shore(-1,a,p);
   if(!first)continue;
   const last=shore(1,b,q);
   if(!last)continue;
   const score=distance(first.head,last.head)+first.penalty+last.penalty;
   if(score>=best)continue;
   best=score;
   const curve=(control,target)=>'Q'+pair(control)+' '+pair(target);
   choice={from:p.boundary,to:q.boundary,
    d:curve(first.control,first.head)+'L'+pair(last.head)+curve(last.control,q)};
  }
  return choice;
 }

 // A long deck following the channel often has dry ground running beside
 // it. Compare short paths through the same corridor, including islands.
 // The two ends are fixed. Reject detours that add a crossing or save little.
 function causeway(points,start,end,water,field){
  const a=points[start],b=points[end],len=distance(a,b);
  if(len<7||len>65||(end-start)*.1>len*1.55)return;
  const dx=(b[1]-a[1])/len,dy=(a[0]-b[0])/len;
  const n=Math.ceil(len/1.15);
  let prev=[{p:a,offset:0,total:0}];
  for(let i=0;i<=n;i++){
   const p=points[start+Math.round(i*(end-start)/n)];
   const base=lerp(a,b,i/n);
   if(distance(base,p)>3.2)return;
   if(!i)continue;
   const limit=Math.min(10,i*2,(n-i)*2);
   const row=[];
   for(let offset=-limit;offset<=limit;offset++){
    const q=[p[0]+dx*.5*offset,p[1]+dy*.5*offset];
    const price=.011*offset*offset+.095*field.cost(q);
    let total=Infinity,via;
    for(const step of prev){
     const change=offset-step.offset;
     if(Math.abs(change)>2)continue;
     const reach=distance(step.p,q);
     let wet=0;
     for(let j=1;j<=5;j++)if(water(...lerp(step.p,q,(j-.5)/5)))wet++;
     const cost=step.total+price+reach*(.55+wet*.77)+.125*change*change;
     if(cost<total){total=cost;via=step}
    }
    row.push({p:q,offset,total,via});
   }
   prev=row;
  }
  const route=[];
  for(let step=prev[0];step;step=step.via)route.push(step.p);
  route.reverse();
  let d='',p=a,wet=0,old=0,runs=0,was=false;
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
    if(now&&!was)runs--;
    if(now)wet++;
    was=now;
   }
   p=q;
  }
  if(runs<0||wet>old*.72||old-wet<23)return;
  return {from:a.boundary,to:b.boundary,d};
 }

 function align(origin,stroke,water,field){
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
   if(j-start<20)continue;
   let fit;
   if(j-start>55){
    let stop=j;
    // Group close wet channels only when separated by short sandbars.
    for(let k=j+1;k<points.length&&k-stop<32;k++)if(points[k].wet)stop=k;
    if(stop-start>75){
     let left=Math.max(0,start-32),right=Math.min(points.length-1,stop+32);
     while(left<start&&points[left].boundary===undefined)left++;
     while(right>stop&&points[right].boundary===undefined)right--;
     if(points[left].boundary>=pos&&points[right].boundary!==undefined)
      fit=causeway(points,left,right,water,field);
     if(fit)j=stop;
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
 function strands(strokes){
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

 function survey(strokes,water,marked=()=>false){
  const decks=[];
  for(const line of strands(strokes)){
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
    decks.push(timber([a,...samples.slice(start,i+1),b],water));
   }
  }
  return decks;
 }

 function paint(layer,projection,strokes,close,marked){
  const spans=survey(strokes,banks(projection),marked);
  const line=spans.map(ps=>'M'+ps.map(pair).join('L')).join('');
  const group=layer.ownerDocument.createElementNS(layer.namespaceURI,'g');
  group.setAttribute('class',close?'bridge-trails':'bridge-roads');
  group.setAttribute('fill','none');
  group.setAttribute('stroke-linejoin','round');
  group.setAttribute('stroke-linecap','butt');
  for(const name of ['shadow','rail','timber','boards']){
   const path=layer.ownerDocument.createElementNS(layer.namespaceURI,'path');
   path.setAttribute('class','span-'+name);
   path.setAttribute('d',line);
   group.append(path);
  }
  layer.append(group);
  layer.setAttribute('data-fitted','');
 }
 const api={banks,align,registered,survey,paint};
 root.GameBridgeFit=api;
 if(typeof module==='object'&&module.exports)module.exports=api;
})(globalThis);
