// Independently check the published line segments, including their finishes.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const root=process.argv[2]||'game';
const css=fs.readFileSync(root+'/court.css','utf8');
const names=['court/frame.svg',...fs.readdirSync(root+'/assets/controls').sort().map(n=>'controls/'+n)];
let count=0;
for(const file of names){
 const raw=fs.readFileSync(root+'/assets/'+file,'utf8');
 assert(css.includes('assets/'+file),file+' is not referenced');
 const [,w,h]=raw.match(/viewBox="0 0 (\d+) (\d+)"/);
 if(file==='controls/back.svg'){
  assert.equal(w,'132');assert.equal(h,'46');
  // A ten-pixel inward arc at each corner, inset one pixel from the edge.
  assert(raw.includes('M11 1 H121 A10 10 0 0 0 131 11 V35 A10 10 0 0 0 121 45 H11 A10 10 0 0 0 1 35 V11 A10 10 0 0 0 11 1 Z'));
  continue;
 }
 const lines=[];
 for(const [_,finish,d] of raw.matchAll(/<path id="[^"]+" (.*?) d="([^"]+)"\/>/g)){
  assert.match(d,/^(?:[ML][\d.]+ [\d.]+ ?)+$/);
  let prev;
  for(const [,op,x,y] of d.matchAll(/([ML])([\d.]+) ([\d.]+)/g)){
   assert(+x<=w&&+y<=h,file);
   const pt=[+x,+y];
   if(op==='L')lines.push([finish,prev,pt]);
   prev=pt;
  }
 }
 assert(lines.length>0,file);
 const reflect=(lr,tb)=>lines.map(([paint,...p])=>paint+p.map(([x,y])=>
  [lr?w-x:x,tb?h-y:y].join(',')).sort().join('/')).sort();
 const direct=reflect(false,false);
 assert.deepEqual(reflect(true,false),direct,file+' horizontal');
 assert.deepEqual(reflect(false,true),direct,file+' vertical');
 count+=lines.length;
}
console.log(root,names.length-1,'dual-axis frames,',count,'segments, 1 scalloped return');
