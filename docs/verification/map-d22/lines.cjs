// Fit D2 NE in local 8x master coordinates. A change of route order
// requires review of the survey and these hand-plotted saddle controls.
'use strict';
const fs=require('fs'),assert=require('assert/strict');
const b='build/d22/',src=require('../../../build/d22/map.json'),mask=fs.readFileSync(b+'banks.raw');
const W=1248,H=1200;
const inside=([x,y])=>x>=0&&y>=0&&x<W&&y<H;
const wet=([x,y])=>inside([x,y])&&mask[(y|0)*W+(x|0)];
const dist=([x,y],[a,b])=>Math.hypot(a-x,b-y);
const xy=([x,y])=>[(x-1092)*8,(y-300)*8].map(v=>+v.toFixed(3));
const project=([x,y])=>[1092+x/8,300+y/8];
const lerp=(a,b,t)=>a.map((v,i)=>v+(b[i]-v)*t);
function trace(d){
 const line=[];
 for(const [,cmd,s] of d.matchAll(/([MLQ])([^MLQ]+)/g)){
  const p=s.trim().split(/ +/).map(Number),a=line.at(-1),z=xy(p.slice(-2));
  if(!a){line.push(z);continue}
  const c=cmd==='Q'?xy(p):lerp(a,z,.5),n=Math.ceil((dist(a,c)+dist(c,z))*3);
  for(let i=1;i<=n;i++)line.push(lerp(lerp(a,c,i/n),lerp(c,z,i/n),i/n));
 }
 return line;
}
function curve(ps){
 const v=ps.map(project);
 let d='M'+v[0].join(' ');
 for(let i=1;i<v.length-1;i++)d+='Q'+v[i].join(' ')+' '+lerp(v[i],v[i+1],.5).join(' ');
 return trace(d+'L'+v.at(-1).join(' '));
}
function nearest(ps,p){
 let best=Infinity,at=0;
 ps.forEach((q,i)=>{const e=dist(p,q);if(e<best){best=e;at=i}});
 return at;
}
const towns=src.towns.filter(t=>inside(xy([t.a,t.b]))).map(t=>({...t,p:xy([t.x,t.y])}));
const ports=src.ports.filter(v=>inside(xy(v.p))).map(v=>({...v,p:xy(v.p)}));
assert.equal(towns.length,28);
const roads=src.roads.map(({d,port},i)=>({i,port,ps:trace(d)}));
function via(i,from,controls,to){
 const r=roads[i],ps=r.ps;
 const a=from?nearest(ps,from):0,b=to?nearest(ps,to):ps.length-1;
 assert(a<b);
 r.ps=ps.slice(0,a).concat(curve([ps[a],...controls,ps[b]]),ps.slice(b+1));
}
// Western river valley and the two shoulders of the northern saddle.
via(0,[6,321],[[26,295],[27,256],[51,241],[80,223],[91,192],[66,175],[43,169],[40,146],[56,128],[91,116],[108,89],[104,58],[116,48]],[136,29]);
const west=roads[70].ps,entry=nearest(west,[4,107]);
roads[70].ps=west.slice(0,entry).concat(curve([west[entry],[14,93],[24,67],[43,54],[74,51],roads[0].ps[nearest(roads[0].ps,[104,57])]]));
via(8,null,[[131,47],[138,57],[147,66],[164,90],[164,124],[159,142],[134,161],[122,192],[106,219],[118,242],[141,259],[145,287],[159,311]],[177,324]);
// Share a single junction on either side of the lower river, away from the beach.
via(35,[621,784],[[648,781],[688,767],[706,742],[744,711],[781,712],[822,729]],[860,737]);
via(85,null,[[693,799],[686,817],[703,842],[718,870]],null);
via(97,[754,871],[[771,841],[787,806],[802,770],[792,739],[780,720]],[778,699]);
// Pass the Tai hills along the foot of the escarpment.
via(66,[194,602],[[215,615],[246,612],[259,630],[251,653],[261,670]],[279,675]);
via(98,[999,831],[[979,854],[976,872],[998,882],[1023,892],[1044,914],[1040,937],[1028,963],[995,971],[980,976]],null);
via(83,[1034,763],[[1076,743],[1112,708],[1153,716],[1199,711]],[1232,679]);
via(44,null,[[904,753],[903,742],[907,721]],null);
// Leave the common road after the crossing at Julu and the approach
// from Langya. The latter now follows 49 and 41 to the western bank.
function branch(i,j,p,via,to){
 const arm=roads[i].ps,trunk=roads[j].ps,k=nearest(arm,to);
 roads[i].ps=curve([trunk[nearest(trunk,p)],...via,arm[k]]).slice(0,-1).concat(arm.slice(k));
}
branch(66,64,[206,583],[[214,586],[217,600],[230,611]],[242,615]);
branch(117,41,[924,1165],[[917,1163],[907,1155]],[898,1137]);
// Restore the forecourt and fork before the eastward road. No separate
// parallel spur between the two junctions at the foot of the ridge.
const junction=roads[35].ps[nearest(roads[35].ps,[706,742])];
const arm=roads[33].ps;
roads[33].ps=arm.slice(0,nearest(arm,[688,710])).concat(curve([arm[nearest(arm,[688,710])],[702,725],junction]));
roads[38].ps=curve([junction,[711,757],roads[85].ps[0]]);
roads[96].ps=curve([roads[35].ps[nearest(roads[35].ps,[819,727])],[807,717],[804,698],roads[96].ps.at(-1)]);
roads[103].ps=curve([roads[98].ps[nearest(roads[98].ps,[1021,964])],[1017,986],[1025,1001],roads[103].ps.at(-1)]);
roads[99].ps=curve([roads[99].ps[0],[1060,1007],[1091,1000],towns.find(t=>t.id==='chengyang').p]);
via(94,null,[[871,41],[884,38],[896,41]],null);
roads[124].ps=curve([roads[95].ps[nearest(roads[95].ps,[924,45])],[942,46],[950,51],[955,55],[971,64],roads[124].ps.at(-1)]);
// Move the common abutment of all three arms out of the river.
const abutment=[443,54];
for(const i of [18,22,23]){
 const ps=roads[i].ps;
 if(i===23)roads[i].ps=curve([abutment,ps[nearest(ps,[463,42])]]).slice(0,-1).concat(ps.slice(nearest(ps,[463,42])));
 else{
  const k=nearest(ps,i===18?[434,45]:[440,68]);
  roads[i].ps=ps.slice(0,k).concat(curve([ps[k],i===18?[436,51]:[442,61],abutment]));
 }
}
// The pier approach shares the surveyed crossing at Yan.
const r=roads[121],join=roads[23].ps[nearest(roads[23].ps,[464,41])];
r.ps=curve([join,[467,21],[483,5],[488,-2],r.ps.at(-1)]);
const passes=[[0,93,200],[8,106,219],[85,686,817],[98,1015,900]].map(([i,x,y])=>{
 const ps=roads[i].ps.filter(p=>!wet(p));
 return ps[nearest(ps,[x,y])];
});
// Preserve original arrival nodes. Close the last few master pixels where
// walls previously hid the end of a stroke. Ignore point-only strokes.
const lines=roads.filter(r=>r.ps.length>1&&r.ps.some(inside));
function connections(){
 let loose=[],forks=[];
 for(const r of lines)for(const end of [0,-1]){
  const p=r.ps.at(end);
  if(!inside(p)||ports.some(v=>dist(v.p,p)<2)||towns.some(v=>dist(v.p,p)<8))continue;
  let m=1e9,q,road;
  for(const s of lines)if(s!==r){
   const k=nearest(s.ps,p),v=s.ps[k],d=dist(v,p);
   if(d<m){m=d;q=v;road=s}
  }
  if(m<1.2){
   if(dist(q,road.ps[0])>4&&dist(q,road.ps.at(-1))>4)forks.push(p);
  }else loose.push([r.i,end,p.map(Math.round),+m.toFixed(1),road.i,q.map(Math.round)]);
 }
 // Some branches meet at three coincident stroke ends.
 const ends=lines.flatMap(r=>[r.ps[0],r.ps.at(-1)]).filter(p=>inside(p)&&!wet(p)&&!towns.some(t=>dist(t.p,p)<8));
 for(const p of ends)if(ends.filter(q=>dist(p,q)<1.2).length>=3)forks.push(p);
 return {loose,forks:forks.filter((p,i)=>forks.findIndex(q=>dist(p,q)<3)===i)};
}
const decks=[],rawBridges=src.bridges.map(trace).filter(p=>p.some(inside));
for(const {ps,i,port} of lines){
 for(let j=0;j<ps.length;j++)if(wet(ps[j])){
  let k=j;
  while(k+1<ps.length&&wet(ps[k+1]))k++;
  if(k-j>3&&!(port&&k>=ps.length-3)){
   const a=ps[Math.max(0,j-2)],z=ps[Math.min(ps.length-1,k+2)];
   decks.push({i,a,z,length:dist(a,z)});
  }
  j=k;
 }
}
console.log('unattached',JSON.stringify(connections().loose));
console.log('wet',decks.map(d=>d.i+'-'+d.length.toFixed(1)+'@'+d.a.map(Math.round)).join(' '));
for(let i=decks.length-1;i>=0;i--){
 const d=decks[i],a=decks.find(q=>q!==d&&dist(q.z,d.a)<.5);
 if(a){a.z=d.z;a.length=dist(a.a,a.z);decks.splice(i,1)}
}
// Keep the short timber gangway as an explicit continuation of each
// towpath. The land texture stops at the registered waterline.
const gangways=ports.map(({id,p})=>{
 const ps=lines.find(r=>r.port===id).ps;
 const a=ps.findLast(v=>!wet(v));
 return {id,a,z:p,length:dist(a,p)};
});
const missing=rawBridges.filter(s=>!decks.some(d=>dist(lerp(d.a,d.z,.5),lerp(s[0],s.at(-1),.5))<7));
console.log('old crossings',rawBridges.length,'missing',missing.map(p=>p[0].map(Math.round)));
const sample=p=>p.filter((v,i)=>i%4===0||i===p.length-1).map(a=>a.map(v=>+v.toFixed(2)));
// Ferry staging points reuse active landings. No new water connections.
const ferries=ports.filter(v=>['wei','dongjun','jinan','pingyuan'].includes(v.id.split('@')[0])).map(v=>v.p);
const boats=[];
for(const [kind,x,y,size] of [['sea-junk',896,403,48],['sea-junk',1108,218,43],['sea-junk',1149,575,30],['river-boat',371,892,22],['river-boat',552,660,20],['river-boat',574,205,15],['river-boat',104,1008,14]]){
 let best=65,p;
 const hw=Math.ceil(size*.5),hh=Math.ceil(size*(kind==='sea-junk'?.47:.33));
 for(let j=y-64;j<=y+64;j++)candidate:for(let i=x-64;i<=x+64;i++){
  const d=Math.hypot(i-x,j-y);
  if(d>=best||!wet([i,j]))continue;
  if(ports.some(v=>dist([i,j],v.p)<26)||decks.some(t=>dist([i,j],lerp(t.a,t.z,.5))<35))continue;
  for(let v=j-hh;v<=j+hh;v++)for(let u=i-hw;u<=i+hw;u++)if(!wet([u,v]))continue candidate;
  best=d;p=[i,j];
 }
 assert(p,'no open water for '+kind+' at '+x+','+y);
 boats.push({kind,p,size});
}
const report={gangways,boats,ferries,towns,ports,passes,...connections(),decks,lines:lines.map(({i,ps,port})=>({i,ps:sample(ps),port}))};
fs.writeFileSync(b+'plan.json',JSON.stringify(report));
