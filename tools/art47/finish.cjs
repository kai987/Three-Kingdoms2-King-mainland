// Shared oil studies. Keep silk geometry separate from light and material so
// that a change in exposure never moves the attachments or shortens a drop.
'use strict';
const sharp=require('sharp'),fs=require('node:fs'),assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const path=require('node:path');
const root=process.env.ART51_INPUT||'build/art51/input';
const svg=(w,h,body)=>Buffer.from(`<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="${w}" height="${h}">${body}</svg>`);
const image=buf=>'data:image/png;base64,'+buf.toString('base64');
async function materials(){
 const data=fs.readFileSync(path.join(root,'regalia.png'));
 const hash=createHash('sha256').update(data).digest('hex');
 assert.equal(hash,'582089ff15ad49343643f5193fd855ef7a5c37a4f1743ad537b68d01393a1c4d');
 const sample=(left,top,width,height)=>sharp(data).extract({left,top,width,height});
 // Seen from below: silk dyed vermilion, in the shadow of black lacquer.
 const wood=await sample(8,10,510,205).linear([1.86,1.03,1.02],[33,11,12]).png().toBuffer();
 const gilt=await sample(0,599,1254,75).resize(796,24,{fit:'fill'}).png().toBuffer();
 const stones=[];
 for(const y of [815,1065])for(const x of [118,322,527,732,936,1140]){
   const im=sample(x-91,y-91,182,182).resize(46,46);
   // Retain each stone's bounce light and paint texture; the red and white
   // studies have different shadow temperatures.
   if(y===815)im.linear([1.07,1.16,1.33],[-11,-9,-5]);
   else im.linear([1.02,.89,.9],[2,0,0]);
   const buf=await im.png().toBuffer();
   stones.push(`<image id="s${stones.length}" x="-1" y="-1" width="2" height="2" xlink:href="${image(buf)}"/>`);
 }
 return {wood:image(wood),gilt:image(gilt),stones:stones.join('')};
}
let stock;
const palette=()=>stock??=materials();

// The four worn gilt mouldings follow the actual corners. The lit bevel
// faces the sky; the opposite rim and joints fall into the seat shadow.
async function panel(width,height,corners,{frontMid,light=1,flip=false}){
 const {wood,gilt}=await palette();
 const [p,q,s,r]=corners;
 const middle=(a,b)=>a.map((v,k)=>(v+b[k])/2);
 const c=middle(frontMid,middle(r,s));
 const parts=[],defs=[];
 const control=frontMid.map((v,k)=>2*v-(p[k]+q[k])/2);
 const d0='M'+p+' Q'+control+' '+q;
 const d=d0+' L'+s+' L'+r+'Z';
 const xs=[...corners,control].map(a=>a[0]),ys=[...corners,control].map(a=>a[1]);
 const x=Math.min(...xs)-2,y=Math.min(...ys)-2,w=Math.max(...xs)-x+2,h=Math.max(...ys)-y+2;
 defs.push(`<clipPath id="plate"><path d="${d}"/></clipPath>
 <radialGradient id="contact"><stop stop-color="#090503" stop-opacity=".94"/><stop offset="1" stop-color="#0f0b08" stop-opacity="0"/></radialGradient>`);
 parts.push(`<g clip-path="url(#plate)"><image x="${x}" y="${y}" width="${w}" height="${h}" preserveAspectRatio="none" xlink:href="${wood}"/>
 <path d="${d}" fill="none" stroke="#142422" stroke-width="29" opacity=".78"/>
 <path d="${d}" fill="none" stroke="#44614a" stroke-width="22" opacity=".57"/>
 <ellipse cx="${c[0]}" cy="${c[1]+9}" rx="${w*.36}" ry="${h*.59}" fill="url(#contact)"/></g>`);
 // Tile a painted gold band along each edge, with a different exposure on
 // the return faces. No uniform luminous vector outline.
 for(let i=0;i<4;i++){
   let a=corners[i],b=corners[(i+1)%4];
   if(a[0]>b[0])[a,b]=[b,a];
   const len=Math.hypot(b[0]-a[0],b[1]-a[1]),angle=Math.atan2(b[1]-a[1],b[0]-a[0])*180/Math.PI;
   const line=i?'M'+a+' L'+b:d0;
   const mid=middle(a,b);
   const gain=light*(mid[1]<c[1]?.98:.81)*(1+(flip?1:-1)*.22*(mid[0]-c[0])/w);
   defs.push(`<pattern id="edge${i}" patternUnits="userSpaceOnUse" width="${len+22}" height="21" patternTransform="translate(${a}) rotate(${angle}) translate(-11 -9.5)">
     <image width="${len+22}" height="21" preserveAspectRatio="none" xlink:href="${gilt}" transform="${flip?'translate('+(len+22)+' 0) scale(-1 1)':''}"/></pattern>`);
   parts.push(`<path d="${line}" fill="none" stroke="#25160c" stroke-width="10"/>
   <path d="${line}" fill="none" stroke="url(#edge${i})" stroke-width="9" opacity="${gain}"/>`);
 }
 return sharp(svg(width,height,`<defs>${defs.join('')}</defs><g stroke-linecap="round" transform="translate(0 -2)">${parts.join('')}</g>`)).blur(.5).png().toBuffer();
}

// Use the original light direction in each painting, before any UI mirror.
// Each line is [anchor X, anchor Y, drop, tilt, diameter, local exposure].
async function curtain(w,h,lines,{coral,flip,rear,seed}){
 const {stones}=await palette(),parts=[];
 for(const [i,[x,y,drop,angle,width,light]] of lines.entries()){
   const phase=seed*.73+i*2.73+(rear?1.8:0);
   const opacity=rear?.83:.96;
   parts.push(`<g transform="translate(${x} ${y}) rotate(${-angle})" opacity="${opacity}">
    <path d="M0 0V${drop-4}" stroke="#3c2114" stroke-width="2.3" opacity=".85"/>
    <path d="M-.5 0V${drop-4}" stroke="#d2a868" stroke-width="1.05" opacity=".78"/>`);
   for(let j=0;j<12;j++){
     const t=j/11,s=phase+j*4.63;
     const radius=width*.5*(.94+.055*Math.sin(s)+(j===11?.1:0));
     const yy=radius+3+t*(drop-2*radius-3)+Math.sin(t*Math.PI)*1.34*Math.sin(s*.8);
     const xx=.47*Math.sin(s*.79)*Math.sin(t*Math.PI);
     // The first knots sit in shade. Let individual highlights turn in and
     // out of the key light. The terminal stone always ends at the full drop.
     const k=Math.min(1,light*(.94+.09*Math.sin(s*2.3))*(1-.24*Math.exp(-t*7)));
     const stone=(coral?6:0)+Math.floor(3+2.99*Math.sin(s*3.72));
     parts.push(`<g transform="translate(${xx} ${yy}) rotate(${11*Math.sin(s)}) scale(${flip?-radius:radius} ${radius})">
       <circle cx=".05" cy=".07" r="1.04" fill="#2e1a12" opacity=".64"/>
       <use xlink:href="#s${stone}" clip-path="url(#disc)" opacity="${k}"/></g>`);
   }
   parts.push('</g>');
 }
 return sharp(svg(w,h,`<defs><clipPath id="disc"><circle r="1"/></clipPath>${stones}</defs>${parts.join('')}`)).blur(rear?.68:.4).png().toBuffer();
}
module.exports={panel,curtain};
