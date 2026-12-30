// Read the final SVG survey independently. Angle units are degrees.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
for(const file of ['map-geography','map-extent','map-bridge-banks','map-bridge-fit'])require('../../../game/'+file+'.js');
const root='build/m323/',read=p=>JSON.parse(fs.readFileSync(root+p+'.json'));
const reports=read('accepted-ramps'),folder=process.argv[2]||'current',results={},wide=[],ends=[],fail=[];
const angle=(p,q)=>Math.atan2(q[1]-p[1],q[0]-p[0])*180/Math.PI;
const gap=(x,y)=>Math.abs((x-y+540)%360-180);
const distance=(x,y)=>Math.hypot(x[0]-y[0],x[1]-y[1]);
const side=(a,b,p)=>(b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0]);
const id=({a,b,c})=>[a.join(),b.join()].sort().join('/')+'/'+(c||[]).join();
function grid(e){
 const {a,b,c}=e,pts=[a,b,c||a],out=[];
 for(let x=Math.floor(Math.min(...pts.map(p=>p[0]))/8);x<=Math.max(...pts.map(p=>p[0]))/8;x++)
  for(let y=Math.floor(Math.min(...pts.map(p=>p[1]))/8);y<=Math.max(...pts.map(p=>p[1]))/8;y++)out.push(x+y*1024);
 return out;
}
function poly(e){
 if(e.poly)return e.poly;
 const {a,c,b}=e;
 return e.poly=c?Array.from({length:17},(_,k)=>a.map((v,i)=>((16-k)**2*v+2*k*(16-k)*c[i]+k*k*b[i])/256)):[a,b];
}
function cross(a,b){
 const u=poly(a),v=poly(b);
 for(let i=1;i<u.length;i++)for(let j=1;j<v.length;j++){
  const x=u[i-1],y=u[i],p=v[j-1],q=v[j];
  if(side(x,y,p)*side(x,y,q)<-1e-15&&side(p,q,x)*side(p,q,y)<-1e-15)return true;
 }
 return false;
}
function graph(strokes,index=false){
 const nodes=new Map(),legs=new Map(),cells=new Map(),large=new Map();
 for(const path of strokes){
  let a;
  for(const [,op,s] of path.matchAll(/([MLQ])([^MLQ]+)/g)){
   const p=s.split(' ').map(Number),b=p.slice(-2),c=op==='Q'?p.slice(0,2):null;
   if(op!=='M'){
    const e={a,b,c};
    assert(distance(a,b)>0&&!legs.has(id(e)));legs.set(id(e),e);
    for(const [x,y] of [[a,b],[b,a]]){
     const key=x.join();
     if(!nodes.has(key))nodes.set(key,[]);
     nodes.get(key).push(angle(x,c||y));
    }
    if(index)for(const k of grid(e)){
     if(!cells.has(k))cells.set(k,[]);
     cells.get(k).push(e);
    }
   }
   a=b;
  }
 }
 for(const [key,v] of nodes)if(v.length>=3){
  const d=Math.min(...v.flatMap((a,i)=>v.slice(i+1).map(b=>gap(a,b))));
  if(d>45)large.set(key,d);
 }
 return {nodes,legs,cells,large};
}
function siteGap(p,net){
 let best=Infinity;
 for(const k of grid({a:[p[0]-2,p[1]-2],b:[p[0]+2,p[1]+2]}))for(const e of net.cells.get(k)||[]){
  const line=poly(e);
  for(let i=1;i<line.length;i++){
   const a=line[i-1],b=line[i],x=b[0]-a[0],y=b[1]-a[1];
   const t=Math.max(0,Math.min(1,((p[0]-a[0])*x+(p[1]-a[1])*y)/(x*x+y*y||1)));
   best=Math.min(best,Math.hypot(p[0]-a[0]-x*t,p[1]-a[1]-y*t));
  }
 }
 return +best.toFixed(4);
}
for(const [name,changes] of Object.entries(reports)){
 const data=read(folder+'/'+name),before=read('../m320/before/'+name);
 for(const k of Object.keys(before))if(!['trails','close'].includes(k))assert.deepEqual(before[k],data[k],name+k);
 const old=graph(before.trails,true),net=graph(read('linked/'+name).trails,true),paint=graph(data.trails,true),wet=GameBridgeFit.banks(data.projection);
 const safe=new Set([...data.cities.map(c=>c[1].join()),...Object.values(data.markers).map(m=>m.p.join())]);
 for(const d of data.water)for(const [,x,y] of d.matchAll(/(-?[\d.]+) (-?[\d.]+)/g))safe.add([+x,+y].join());
 let measure=0,extra=0,gate=0,bank=0,twig=0,moved=0,early=0,fan=0,angular=0,tip=0,curve=0,checks=0,missing=0;
 const proof=new Set(),fords=new Set();
 for(const row of changes){
  if(row.kind==='unmet')fail.push([name,'unmet',row.start]);
  if(row.kind==='gate'){gate++;proof.add(id({a:row.p,c:row.ctrl,b:row.end}))}
  if(row.kind==='bank'||row.kind==='twig'||row.kind==='junction'){
   if(row.kind==='bank'){bank++;safe.add(row.end.join())}
   if(row.kind==='twig')twig++;
   ends.push([name,row.kind,row.start.join(),row.end.join()]);
  }
  if(row.kind==='bend'||row.kind==='fillet'||row.kind==='shelf'||row.kind==='approach'){for(const e of row.pair)fords.add(id(e))}
  if(!row.ramps)continue;
  const ink=row.kind==='ford'?paint:net;
  if(row.kind==='share')moved++;
  if(row.kind==='early')early++;
  if(row.kind==='fan')fan++;
  for(const [a,b] of row.ramps){
   if(!ink.legs.has(id(a))||!ink.legs.has(id(b))){missing++;continue}
   const keys=ink===paint?fords:proof;keys.add(id(a));keys.add(id(b));
   const at=ink.nodes.get(a.a.join()).slice(),h=angle(a.a,a.c);
   at.splice(at.indexOf(h),1);
   const end=ink.nodes.get(b.b.join()).slice(),u=angle(b.b,b.c);
   end.splice(end.indexOf(u),1);
   const mid=gap(angle(a.c,a.b),angle(b.a,b.c));
   if(at.length>=2)angular=Math.max(angular,Math.min(...at.map(x=>gap(h,x))));
   // If the connector ends at an old route terminal, preserve that
   // approach's heading. Cross streets at that terminal are independent.
   const prev=old.nodes.get(b.b.join())||[];
   const incoming=angle(b.b,b.c);
   const contacts=[...end.map(x=>gap(x,incoming+180)),...prev.map(x=>gap(x,incoming))];
   if(contacts.length)tip=Math.max(tip,Math.min(...contacts));
   curve=Math.max(mid,curve);checks++;
  }
 }
 for(const [ink,keys] of [[net,proof],[paint,fords]])for(const key of keys){
  const e=ink.legs.get(key);
  for(const k of grid(e))if(ink.cells.get(k).some(v=>e!==v&&cross(e,v))){fail.push([name,'cross',key]);break}
 }
 for(const [k,legs] of net.nodes)if(legs.length===1&&!safe.has(k))fail.push([name,'end',k]);
 for(const [k,p] of data.cities){
  if(!data.markers[k]||!old.nodes.has(p.join()))continue;
  measure++;
  const q=data.markers[k].p;
  if(siteGap(q,old)>1.51)extra++;
  if(siteGap(q,net)>1.51)fail.push([name,'gate',k,siteGap(q,net)]);
 }
 for(const [k,d] of paint.large){
  const p=k.split(',').map(Number);
  let shore=false;
  for(let j=0;j<24;j++)if(wet(p[0]+Math.cos(j*Math.PI/12)*2,p[1]+Math.sin(j*Math.PI/12)*2))shore=true;
  const [town,pt]=data.cities.reduce((a,b)=>distance(a[1],p)<distance(b[1],p)?a:b);
  wide.push([name,k,d.toFixed(2),town,paint.nodes.get(k).length,distance(pt,p).toFixed(2),wet(...p)?'水面':shore?'近岸':'陆地']);
 }
 results[name]={was:old.large.size,now:paint.large.size,measure,extra,gate,bank,twig,moved,early,fan,checks,missing,
  angular:+angular.toFixed(4),tip:+tip.toFixed(4),curve:+curve.toFixed(4)};
}
fs.writeFileSync(root+'measure.json',JSON.stringify(results,null,1)+'\n');
for(const [key,header,rows] of [['wide-forks','开局 路口 最小夹角 近城 支数 城距 地面',wide],['terminals','开局 操作 原点 停笔处',ends]])
 fs.writeFileSync(root+key+'.tsv',header.replaceAll(' ','\t')+'\n'+rows.map(r=>r.join('\t')).join('\n')+'\n');
console.log(results['mainland208-10-1']);
console.log('fail',fail.length,fail.slice(0,5));
console.log('max',...['angular','tip','curve'].map(k=>Math.max(...Object.values(results).map(d=>d[k]))));
assert.equal(Object.keys(results).length,90);assert(!fail.length);
for(const row of Object.values(results))assert(row.angular<=25&&row.tip<=2&&row.curve<=2&&row.missing===0&&row.now<row.was);
