'use strict';
// Read the actual water/land classification before texture encoding.
// Bit 0 = rendered water, bit 1 = marine edge, bit 2 = protected lake/other water.
const fs=require('node:fs'),assert=require('node:assert/strict');
const folder='build/m38/';
const read=f=>JSON.parse(fs.readFileSync(folder+f));
const {left,top,stride,scale,runs}=read('river-proof.json');
const {geography:{riverArt:{lines}}}=read('extent.json');
const pixels=new Uint8Array(stride*(Math.floor(runs.at(-3)/stride)+2));
for(let i=0;i<runs.length;i+=3)pixels.fill(runs[i+2],runs[i],runs[i]+runs[i+1]);
function get(x,y){
 const col=Math.floor(x*scale)-left,row=Math.floor(y*scale)-top;
 return col<0||col>=stride||row<0||row*stride>=pixels.length?-1:pixels[row*stride+col];
}
const median=a=>a.length?a.sort((a,b)=>a-b)[Math.floor(a.length/2)]:null;
const stats={lines:lines.length,strokes:0,anchors:0,checked:0,marine:0,protected:0,outside:0,misses:[],noSection:[],sections:0};
const courses=[];
function width(x,y,nx,ny){
 let count=0;
 for(const sign of [-1,1]){
  let j=0;
  for(;j<170;j++){
   const v=get(x+nx*j*sign/(2*scale),y+ny*j*sign/(2*scale));
   if(v===0||v===4)break;
   if(v!==1)return null;
  }
  if(j===170)return null;
  count+=j;
 }
 return (count-1)/2;
}
for(const {key,points} of lines){
 const main=points[0][2]>0;
 if(main)stats.strokes++;else stats.anchors++;
 let samples=0,wet=0;
 const station=[0];
 for(let p=1;p<points.length;p++){
  const [a,b,r]=points[p-1],[x,y,w]=points[p];
  assert.ok(w>=r&&Number.isFinite(w)&&w<=9,key);
  station.push(station.at(-1)+Math.hypot(x-a,y-b));
 }
 const sections=[[],[],[]];
 for(let p=1;p<points.length;p++){
  const [a,b]=points[p-1],[c,d]=points[p],len=station[p]-station[p-1];
  if(!len)continue;
  const n=Math.ceil(len*4);
  for(let q=0;q<=n;q++){
   const t=q/n,x=a+(c-a)*t,y=b+(d-b)*t;
   const v=get(x,y);
   if(v<0){stats.outside++;continue}
   if(v&2){stats.marine++;continue}
   if(v&4)stats.protected++;
   stats.checked++;samples++;
   if(!(v&1)){stats.misses.push({key,x,y});continue}
   wet++;
   // Fitted curves are sampled at about .55 units. Reject only points
   // within .25 of the full course ends, not each interpolation knot.
   const along=station[p-1]+len*t;
   if(!main||v!==1||!q||Math.min(along,station.at(-1)-along)<.25)continue;
   const size=width(x,y,(b-d)/len,(c-a)/len);
   if(size===null)continue;
   sections[Math.floor(3*(station[p-1]+len*t)/station.at(-1))].push(size);
   stats.sections++;
  }
 }
 if(main&&!sections.flat().length)stats.noSection.push(key);
 courses.push({key,samples,wet,range:[points[0][2],points.at(-1)[2]],medians:sections.map(median),n:sections.map(a=>a.length)});
}
const profile=key=>courses.find(r=>r.key===key).medians;
const rows=courses.map(row=>JSON.stringify(row)).join(',\n');
fs.writeFileSync(folder+'widths.json',JSON.stringify(stats).slice(0,-1)+',"courses":[\n'+rows+'\n]}\n');
console.log({...stats,misses:stats.misses.length},stats.misses.slice(0,3));
for(const k of ['Tongtian','Chang Jiang','Yangtze','huai:upper','han:upper','ying','si'])console.log(k,profile(k));
assert.equal(stats.outside,0);
assert.equal(stats.misses.length,0);
for(const name of ['Tongtian','Chang Jiang','Yangtze','huai:upper','han:upper','ying','si'])
 assert.ok(profile(name).every(Number.isFinite),name);
assert.ok(profile('Yangtze')[2]>profile('Chang Jiang')[0]);
assert.ok(profile('Chang Jiang')[0]>profile('Tongtian')[0]);
assert.ok(profile('huai:upper')[2]>profile('huai:upper')[0]);
assert.ok(profile('Yangtze')[2]>profile('huai:upper')[2]);
assert.ok(profile('han:upper')[2]<profile('Yangtze')[1]);
assert.ok(profile('ying')[2]<profile('huai:upper')[2]);
// Check the geometry shipped to the browser independently of the art splines.
const navigation=read('navigation.json');
const routes={inland:0,marine:0,outside:0,missing:[]};
for(const [tag,xy] of navigation){
 for(const [x,y] of xy){
  const v=get(x,y);
  if(v<0)routes.outside++;
  else if(v&2)routes.marine++;
  else if(!(v&1))routes.missing.push({tag,x,y});
  else routes.inland++;
 }
}
const profiles=[];
const trunk=lines.find(r=>r.key==='ziya').points;
for(const [i,pt] of trunk.entries()){
 const [x,y]=pt;
 if(y>341.9||y<331.5)continue;
 const dx=trunk[i+1][0]-trunk[i-1][0],dy=trunk[i+1][1]-trunk[i-1][1],l=Math.hypot(dx,dy);
 let bars=0,water=false;
 for(let j=-48;j<=48;j++){
  const v=get(x-dy*j/(l*scale),y+dx*j/(l*scale));
  if((v&1)&&!water)bars++;
  water=!!(v&1);
 }
 profiles.push([x,y,bars]);
}
fs.writeFileSync(folder+'navigation-check.json',JSON.stringify({routes,profiles})+'\n');
console.log('Navigation',routes.inland,routes.marine,routes.outside,routes.missing.length,routes.missing.slice(0,2));
console.log('Hai single channel',profiles.filter(a=>a[2]===1).length,'of',profiles.length);
assert.ok(profiles.length>=15&&profiles.every(row=>row[2]===1));
assert.equal(routes.outside+routes.missing.length,0);
