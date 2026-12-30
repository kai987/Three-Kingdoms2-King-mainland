// Use sixteen chords per quadratic. Check each distinct road layout.
const base='build/m319/';
const fs=require('fs'),assert=require('node:assert/strict');
const folder=process.argv[2]||'current',audit=process.argv[3]||'accepted';
const read=f=>JSON.parse(fs.readFileSync(base+f));
const coord=(a,b,p)=>(b[0]-a[0])*(p[1]-a[1])-(p[0]-a[0])*(b[1]-a[1])
const cross=(a,b,p,q)=>coord(a,b,p)*coord(a,b,q)<-1e-15&&coord(p,q,a)*coord(p,q,b)<-1e-15;
function add(e,v){
 const {a,b,c}=e;
 for(let i=1;i<=16;i++){
  const t=i/16,w=1-t;
  const next=c?a.map((n,j)=>w*w*n+2*w*t*c[j]+t*t*b[j]):b
  v.push(next);
  if(!c)break
 }
}
let set=new Set(),n=0;
for(const [name,rows] of Object.entries(read(audit+'-ramps.json'))){
 if(!rows.length)continue
 const data=read(folder+'/'+name+'.json')
 let edges=[];
 for(let path of data.trails){
  let a;
  for(const [,op,s] of path.matchAll(/([MLQ])([^MLQ]+)/g)){
   const p=s.split(' ').map(Number),b=p.slice(-2),c=op==='Q'?p.slice(0,2):null
   if(op!=='M')edges.push({a,b,c});a=b
  }
 }
 for(let r of rows){
  if(audit!=='accepted'&&set.has(JSON.stringify(r)))continue
  set.add(JSON.stringify(r))
  let v=[r.ramp[0].a];for(let e of r.ramp)add(e,v)
  for(let e of edges){
   if([0,1].some(i=>Math.min(e.a[i],e.b[i],e.c?.[i]??Infinity)>v[0][i]+16||
     Math.max(e.a[i],e.b[i],e.c?.[i]??-Infinity)<v[0][i]-16))continue
   if(r.ramp.some(f=>e.c&&f.c.join()==e.c.join()))continue
   let w=[e.a];add(e,w);
   if(v.some((p,j)=>j&&w.some((q,k)=>k&&cross(v[j-1],p,w[k-1],q)))){n++;if(n<18)console.log(name,r.start,e.a);break}
  }
 }
}
console.log(n,'crossings,',set.size,'distinct approaches');
if(audit==='accepted')assert.equal(n,0);
