/* Interpolate on the arc-length samples used by map-558, before fitting.
 * Each signed reference shares a single fit with its reverse. */
'use strict';
(function(root){
 const quant=x=>{
  const y=x*64,k=Math.floor(y);
  return (y-k===.5?k+(k&1):Math.round(y))/64;
 };
 function fit(table,offset,count,strength){
  const points=new Float64Array(count*2);
  for(let i=0,o=offset;i<count;i++,o+=4){
   points[2*i]=table[o]+strength*table[o+2];
   points[2*i+1]=table[o+1]+strength*table[o+3];
  }
  function gradient(i){
   if(i<=1)return points[i+2]-points[i];
   if(i>=points.length-2)return points[i]-points[i-2];
   return (points[i+2]-points[i-2])/2;
  }
  const curve=[points[0],points[1]];
  function segment(a,b){
   const span=(b-a)/2,scale=span/3;
   const x=points[a],y=points[a+1],u=points[b],v=points[b+1];
   const x1=x+gradient(a)*scale,y1=y+gradient(a+1)*scale;
   const x2=u-gradient(b)*scale,y2=v-gradient(b+1)*scale;
   for(let i=1;i<span;i++){
    const t=i/span,k=1-t,w=k*k*k,p=3*k*k*t,q=3*k*t*t,r=t*t*t;
    const dx=w*x+p*x1+q*x2+r*u-points[a+i*2];
    const dy=w*y+p*y1+q*y2+r*v-points[a+i*2+1];
    if(dx*dx+dy*dy>.045**2){
     const mid=a+2*Math.floor(span/2);
     segment(a,mid);segment(mid,b);return;
    }
   }
   curve.push(quant(x1),quant(y1),quant(x2),quant(y2),quant(u),quant(v));
  }
  segment(0,points.length-2);
  return curve;
 }
 function engine(index,samples){
  const fixed=[new Map(),new Map()],live=new Map();
  let last=-1;
  function pair(key,value){
   const store=value===0?fixed[0]:value===100?fixed[1]:live;
   if(store===live&&value!==last){live.clear();last=value;}
   if(!store.has(key)){
    const [line,curve,offset,count]=index[key];
    const a=value===0?line:value===100?curve:fit(samples,offset,count,value/100);
    const unit=value===0?32:value===100?64:1;
    const p=[];
    for(let i=0;i<a.length;i+=2)p.push(a[i]/unit+' '+a[i+1]/unit);
    const path=()=>value===0?'L'+p.slice(1).join('L'):'C'+p.slice(1).join(' ');
    const forward=path();
    p.reverse();
    store.set(key,[forward,path()]);
   }
   return store.get(key);
  }
  return (parts,value)=>parts.map(s=>typeof s==='number'?pair(Math.abs(s),value)[+(s<0)]:s).join('');
 }
 root.BorderCurves={engine,fit};
})(globalThis);
