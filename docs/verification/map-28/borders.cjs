// Independent scan-line test of the actual closed SVG paths, including holes.
// Flatten each quadratic into eight chords before sampling every world cell.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto');
const R=require('../../../game/map-realms.js');
require('../../../game/map-relief.js');
const terrainOnly=R.unpack(global.GameMapRelief);
require('../../../game/map-registration.js');
const raw=global.GameMapRelief;
const {width:w,height:h,step}=raw;

function walk(path,draw){
 let x,y,ax,ay;
 for(const match of path.matchAll(/([MHVQZ])([^MHVQZ]*)/g)){
  const op=match[1],[a,b,c,d]=match[2].trim().split(' ').map(Number);
  switch(op){
   case 'M': x=ax=a;y=ay=b;break;
   case 'Z': assert.equal(x,ax);assert.equal(y,ay);break;
   case 'H': draw(x,y,a,y);x=a;break;
   case 'V': draw(x,y,x,a);y=a;break;
   case 'Q': draw(x,y,c,d,a,b);x=c;y=d;break;
  }
 }
}
// Baseline Map 2.5 draws the longest collinear run for each ordered pair.
function baseline(zones){
 let straight=0,longestLine=0;
 for(const vertical of [false,true]){
  for(let lane=1;lane<(vertical?w:h);lane++){
   let previous=0,length=0;
   for(let i=0;i<(vertical?h:w);i++){
    const p=vertical?i*w+lane:lane*w+i;
    const a=zones[p-(vertical?1:w)],b=zones[p];
    const id=a&&b&&a!==b?a*65536+b:0;
    if(id!==previous){if(id)straight++;length=0;previous=id;}
    if(id)longestLine=Math.max(longestLine,++length*step);
   }
  }
 }
 return {straight,longestLine};
}
function audit(mesh,sites){
 const pixels=new Uint16Array(w*h),counts=new Uint8Array(w*h);
 const curves=new Map();
 let longestLine=0,rounded=0,straight=0;
 const key=(x,y,u,v,a,b)=>[x,y,u,v,a,b].join(',');
 for(const {d} of mesh.edges)walk(d,(x,y,u,v,a,b)=>{
  if(a===undefined){
   straight++;longestLine=Math.max(longestLine,Math.hypot(x-u,y-v));
  }else{
   rounded++;
   for(const k of [key(x,y,u,v,a,b),key(u,v,x,y,a,b)])curves.set(k,(curves.get(k)||0)+1);
  }
 });
 for(const [index,path] of mesh.paths.entries()){
  const rows=new Map();
  function chord(x,y,u,v){
   if(y===v)return;
   if(y>v)return chord(u,v,x,y);
   for(let j=Math.ceil(y/step-.5);(j+.5)*step<v;j++){
    if(!rows.has(j))rows.set(j,[]);
    rows.get(j).push(x+((j+.5)*step-y)*(u-x)/(v-y));
   }
  }
  walk(path,(x,y,u,v,a,b)=>{
   if(a===undefined)return chord(x,y,u,v);
   const k=key(x,y,u,v,a,b);
   assert(curves.get(k)>0,'unmatched fill curve');
   curves.set(k,curves.get(k)-1);
   let p=x,q=y;
   for(let i=1;i<=8;i++){
    const t=i/8,s=1-t,px=s*s*x+2*s*t*a+t*t*u,py=s*s*y+2*s*t*b+t*t*v;
    chord(p,q,px,py);p=px;q=py;
   }
  });
  for(const [j,xs] of rows){
   xs.sort((a,b)=>a-b);
   assert.equal(xs.length%2,0);
   for(let n=0;n<xs.length;n+=2){
    for(let k=Math.ceil(xs[n]/step-.5);(k+.5)*step<xs[n+1];k++){
     assert(k>=0&&k<w&&j>=0&&j<h);
     const i=j*w+k;
     counts[i]++;pixels[i]=index+1;
    }
   }
  }
 }
 assert([...curves.values()].every(n=>!n),'missing reverse curve');
 const gaps=[],overlap=[],sea=[],seeds=[];
 let shifted=0;
 for(let p=0;p<pixels.length;p++){
  if(counts[p]>1)overlap.push(p);
  if(mesh.zones[p]&&!pixels[p])gaps.push(p);
  if(!mesh.zones[p]&&pixels[p])sea.push(p);
  if(mesh.zones[p]!==pixels[p])shifted++;
 }
 sites.forEach(([id,x,y],i)=>{
  if(pixels[R.seed(mesh.grid,x,y)]!==i+1)seeds.push(id);
 });
 return {before:baseline(mesh.zones),rounded,straight,longestLine,shifted,gaps,overlap,sea,seeds,
  partition:crypto.createHash('sha256').update(mesh.zones).digest('hex')};
}
const cache=new Map(),folder='game/data/campaigns';
for(const name of fs.readdirSync(folder).sort()){
 if(!name.endsWith('.json')||name==='index.json')continue;
 const d=JSON.parse(fs.readFileSync(folder+'/'+name)),active=new Set(d.active_cities);
 const sites=d.cities.filter(c=>active.has(c.id)).map(c=>[c.id,...global.GameMapRegistration.position(c)]);
 const signature=JSON.stringify([sites,d.world.width,d.world.height]);
 if(!cache.has(signature)){
  const mesh=R.geography(raw)(sites,d.world);
  const original=R.partition(terrainOnly,sites);
  let changed=0;
  mesh.zones.forEach((z,i)=>{
   assert.equal(Boolean(z),Boolean(original[i]));
   if(z!==original[i])changed++;
  });
  assert(changed>0,'administrative divides have no effect');
  cache.set(signature,{...audit(mesh,sites),cellsChangedByDivides:changed,scenarios:[]});
 }
 cache.get(signature).scenarios.push(name.slice(0,-5));
}
const reports=[...cache.values()];
console.log(JSON.stringify(reports,null,2));
assert.equal(reports.flatMap(r=>r.scenarios).length,29);
for(const row of reports){
 assert(row.rounded>0&&row.longestLine<=6&&row.before.longestLine>row.longestLine);
 for(const k of ['gaps','overlap','sea','seeds'])assert.equal(row[k].length,0,k);
}
