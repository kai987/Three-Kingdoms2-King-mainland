'use strict';
const {drop}=require('../art47/board.cjs');
const {data}=require('./fittings.cjs');
const lerp=(a,b,t)=>a+t*(b-a);
const clamp=(x,max=1)=>Math.max(0,Math.min(max,x));
const smooth=x=>clamp(x)**2*(3-2*clamp(x));
function rim([x,y,X,Y,bow=0],t){
 return [lerp(x,X,t),lerp(y,Y,t)+4*bow*t*(1-t)];
}
function outline(i,y) {
 const head=data[i][3];
 let k=1;
 while(k<head.length-1 && y>head[k][0])k++;
 const a=head[k-1],b=head[k],t=clamp((y-a[0])/(b[0]-a[0]));
 return [lerp(a[1],b[1],t),lerp(a[2],b[2],t)];
}
// Horizontal hairpins pass in front of the far cords. The projection of
// each pin is a gilded shaft and an enlarged end (all in study pixels).
const pins={1:[205,620,231,6,13],7:[182,256,276,6,18],8:[166,264,254,6,16],
 9:[175,264,258,6,14],12:[593,544,255,7,12],13:[584,530,244,6,13],14:[573,515,251,5,11],
 15:[193,284,251,7,19],16:[235,300,271,6,12],18:[234,291,229,5,11]};
function uncovered(i,x,y){
 const [a,b]=outline(i,y),fade=i<19?3:1;
 let d=Math.max(a-x,x-b);
 if(pins[i]){
   const [p,q,h,r,R]=pins[i];
   if(x>=Math.min(p,q)&&x<=Math.max(p,q)) d=Math.min(d,Math.abs(y-h)-r);
   d=Math.min(d,Math.hypot(x-p,y-h)-R);
 }
 return smooth(.5+d/fade);
}
function rows(i){
 const [front,rear,four,,,tilt=0]=data[i];
 return [front,rear].map((edge,side)=>Array.from({length:12},(_,j)=>{
   const t=j/11,phase=i*1.37+side+j*.8;
   const points=[rim(edge,t)],length=drop(four,!!side);
   // One fixed arc length per course. Vary the free first interval a
   // fraction of a knot without moving the anchor or changing the drop.
   const shift=.045*Math.sin(phase*2);
   for(let k=1;k<=12;k++){
     const u=(k-.5)/12;
     let degrees=tilt+(i<19?.53:.92)*Math.sin(phase)+.26*Math.sin(phase*2+u*3);
     if(i===30) degrees+=side?9+22*t+(9+76*t)*u+20*Math.sin(u*3.2):-(24-8*t+55*u);
     const a=degrees*Math.PI/180;
     const ds=length/12*(1+(k===1?shift:-shift/11));
     const [x,y]=points[k-1];
     points.push([x+ds*Math.sin(a),y+ds*Math.cos(a)]);
   }
   return points.map(p=>p.map(n=>+n.toFixed(4)));
 }));
}
module.exports={lerp,clamp,smooth,rim,outline,uncovered,rows};
