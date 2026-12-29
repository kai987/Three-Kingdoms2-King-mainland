'use strict';
// Reuse the painted caps, masks and two short rims from art40. The new jade
// and coral strands are positioned in the coordinate system of the
// assembly layers (2x study pixels). Lengths are measured along each thread.
const sharp=require('sharp');
const assert=require('node:assert/strict');
const {rim}=require('../art40/regalia.cjs');
const young=require('../art40/shaodi.cjs');
const input=process.env.ART47_INPUT||'build/art47/input';
const profile={
  // drift (degrees towards image right), swing, light on front and rear
  'record-004':[ 1.6,1.3,.90,.82], 'record-062':[-1.8,1.2,.92,.76],
  'record-068':[ 1.5,1.5,.89,.79], 'record-106':[ 2.3,1.4,.88,.74],
  'spring-town':[ -2,1.6,.91,.76], 'record-143':[ 3.6,1.6,.89,.81],
  'record-020':[-2.5,1.4,.90,.79], 'record-154':[ 1.8,1.5,.87,.74],
  'record-163':[-5.2,2.1,1.02,.95],'record-188':[-1.6,1.3,.88,.81],
  'record-007':[-1.7,1.4,.90,.77]
};
const xml=(w,h,body)=>Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="'+w+'" height="'+h+'">'+body+'</svg>');
const material=new Map();
async function strip(coral){
  if(!material.has(coral)){
    const file=input+'/strand.png';
    const {width,height,hasAlpha}=await sharp(file).metadata();
    assert.deepEqual([width,height,hasAlpha],[1024,1536,true]);
    const buf=await sharp(file).extract({left:coral?757:199,top:0,width:68,height:1509}).png().toBuffer();
    material.set(coral,buf);
  }
  return material.get(coral);
}
async function strings(id,b,side,log){
  const rear=side<0, bowed=id==='record-007', coral=!!b?.coral;
  const key=rear?'rear':'front';
  const [w,h]=bowed?[1140,1060]:[1024,1024];
  const [p,q]=bowed?young.rim[key]:rim(b,side);
  const gap=2*(q[0]-p[0])/(bowed?12:11);
  // Both short edges carry the same full drop, before any hair occlusion.
  const length=bowed?244:2*b.drop;
  const [drift,swing,frontLight,backLight]=profile[id];
  const light=rear?backLight:frontLight;
  const layers=[];
  let prev;
  for(let i=0;i<12;i++){
    const t=bowed?(i+.5)/12:i/11;
    const [x,y]=p.map((v,k)=>2*(v+(q[k]-v)*t));
    // Adjacent strands share the broad motion but respond at different phases.
    const phase=(b?.tile??12)*.83+side*.57;
    const angle=(bowed&&rear?9:drift)+swing*(.94*Math.sin(.72*i+phase)+.39*Math.sin(2.39*i+phase));
    const a=angle*Math.PI/180;
    const tip=[x+Math.sin(a)*length,y+Math.cos(a)*length];
    assert(tip[0]>0&&tip[0]<w&&tip[1]<h&&y>=0&&(!prev||tip[0]>prev),id+' crossed or clipped');
    prev=tip[0];
    const gain=light*(.95+.09*Math.cos(i*.87+phase)+.06*Math.sin(i*3.4));
    const width=Math.min(gap*.83,length*.048)*(1+.046*Math.sin(i*2.7));
    // Change only the bit of bare cord before the first knot. The full
    // drop stays fixed, including the last bead. Keep the silk legible.
    const trim=Math.round(24+22*Math.sin(i*2.17+phase));
    const atlas=await strip(coral);
    const silk=await sharp(atlas).extract({left:32,top:0,width:4,height:50}).resize(12,1509,{fit:'fill'}).png().toBuffer();
    const threaded=await sharp(atlas).composite([{input:silk,left:28,top:0,blend:'dest-over'}]).png().toBuffer();
    const texture=await sharp(threaded).extract({left:0,top:trim,width:68,height:1509-trim})
      .linear([gain,gain,gain*(coral?1.01:.99),rear?.84:.91],[0,0,0,0])
      .resize(Math.ceil(width*2),Math.ceil(length*2),{fit:'fill'}).png().toBuffer();
    const sprite='<image x="'+(-width/2)+'" y="0" width="'+width+'" height="'+length+
      '" preserveAspectRatio="none" transform="translate('+x+' '+y+') rotate('+(-angle)+
      ')" xmlns:xlink="http://www.w3.org/1999/xlink" xlink:href="data:image/png;base64,'+texture.toString('base64')+'"/>';
    layers.push(sprite);
    log.push([id,key,i+1,...[x,y,...tip,length,angle,gain].map(n=>n.toFixed(3))].join(','));
  }
  const layer=sharp(xml(w,h,layers.join('')));
  const mask=bowed?'M376 91 L340 113 L345 179 Q370 186 382 226 H290V77H376Z':b.hair;
  if(rear&&mask)layer.composite([{input:xml(w,h,'<path transform="scale(2)" d="'+mask+'" fill="white"/>'),blend:'dest-out'}]);
  return layer.png().toBuffer();
}
// Keep the impact pose and both directions of motion. Scale each cubic
// about its own attachment by arc length, never by endpoint displacement.
function ganluSweeps(){
  const {motion,paths}=require('../art40/ganlu.cjs');
  const sweeps={};
  for(const [end,arc] of Object.entries(motion)){
    sweeps[end]=paths(arc).map(([p,q,r,s],i)=>{
      // Stagger the free ends slightly to keep neighboring beads apart.
      const offsets=end==='front'?[-3,5,-6,3,-17,0,8,9,-13,6,-12,0]:[0,6,-6];
      s[1]+=offsets[i]||0;
      let length=0;
      const steps=512;
      for(let j=0;j<steps;j++){
        const t=(j+.5)/steps,u=1-t;
        const speed=p.map((v,k)=>3*u*u*(q[k]-v)+6*u*t*(r[k]-q[k])+3*t*t*(s[k]-r[k]));
        length+=Math.hypot(...speed)/steps;
      }
      const scale=232/length;
      return [p,q,r,s].map(pt=>pt.map((v,k)=>p[k]+(v-p[k])*scale));
    });
  }
  return sweeps;
}
// Preserve the gold sunset reflected in Cao Mao's beads.
const finishGanlu=beads=>sharp(beads).linear([.94,.94,.95,.86],[0,0,0,0]).png().toBuffer();
module.exports={strings,finishGanlu,ganluSweeps};
