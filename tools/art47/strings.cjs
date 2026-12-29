'use strict';
// Reuse the painted caps, masks and two short rims from art40. The new jade
// and coral strands are positioned in the coordinate system of the
// assembly layers (2x study pixels). Lengths are measured along each thread.
const sharp=require('sharp');
const assert=require('node:assert/strict');
const {boards:studies}=require('../art40/regalia.cjs');
const {drop,attachment,rim,layout}=require('./board.cjs');
const young=require('../art40/shaodi.cjs');
const finish=require('./finish.cjs');
// Hair width at the temples, projected half-length toward the brow and
// half-width across it. The first two vectors follow the tilt of the head.
// 062 and 143 previously showed the underside with a top-view winding.
const fittings={
  'record-004':[270,[-162,26],[54,-22]], 'record-062':[198,[128,15],[60,34]],
  'record-068':[218,[147,-38],[46,16]],  'record-106':[165,[96,-22],[48,14]],
  'spring-town':[165,[-111,-29],[41,-17]],'record-143':[218,[-139,49],[39,-34]],
  'record-020':[282,[-155,-67],[68,-19]],'record-154':[267,[158,-52],[60,20]],
  'record-163':[226,[153,-53],[49,16]], 'record-188':[249,[-157,-49],[54,-20]]
};
const boards=Object.fromEntries(Object.entries(studies).map(([id,b])=>{
  const [head,a,u]=fittings[id], board={...b,head,a,u};
  if(id==='record-020')board.c=[282,126];
  if(id==='record-062')board.hair='M211 240 Q130 270 134 378 L250 388Z';
  return [id,board];
}));
function oilPanel(_,b){
  const {corners,frontMid}=layout(b),twice=pt=>pt.map(n=>2*n);
  return finish.panel(1024,1024,corners.map(twice),{frontMid:twice(frontMid),light:1.04,flip:b.a[0]<0});
}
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
  const gap=2*(q[0]-p[0])/12;
  const length=drop(bowed?244:2*b.drop,rear);
  const [drift,swing,frontLight,backLight]=profile[id];
  const light=rear?backLight:frontLight;
  const layers=[],lines=[];
  let prev;
  for(let i=0;i<12;i++){
    const t=(i+.5)/12;
    const [x,y]=bowed?p.map((v,k)=>2*(v+(q[k]-v)*t)):attachment(b,side,t*2-1).map(v=>v*2);
    // Adjacent strands share the broad motion but respond at different phases.
    const phase=(b?.tile??12)*.83+side*.57;
    const angle=(bowed&&rear?9:drift)+swing*(.94*Math.sin(.72*i+phase)+.39*Math.sin(2.39*i+phase));
    const a=angle*Math.PI/180;
    const tip=[x+Math.sin(a)*length,y+Math.cos(a)*length];
    if(rear&&!bowed){
      // The crown and a descending rear thread must project to opposite
      // sides of the short edge, or the panel will cover the attachment.
      const cross=(dx,dy)=>(q[0]-p[0])*dy-(q[1]-p[1])*dx;
      assert(cross(b.c[0]-p[0],b.c[1]-p[1])*cross(tip[0]-x,tip[1]-y)<0,id+' hidden rear anchors');
    }
    assert(tip[0]>0&&tip[0]<w&&tip[1]<h&&y>=0&&(!prev||tip[0]>prev),id+' crossed or clipped');
    prev=tip[0];
    const gain=light*(.95+.09*Math.cos(i*.87+phase)+.06*Math.sin(i*3.4));
    log.push([id,key,i+1,...[x,y,...tip,length,angle,gain].map(n=>n.toFixed(3))].join(','));
    if(!bowed){
      lines.push([x,y,length,angle,Math.min(gap*.82,length*.041),gain]);
      continue;
    }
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
  }
  const layer=sharp(bowed?xml(w,h,layers.join('')):
    await finish.curtain(w,h,lines,{coral,flip:b.a[0]<0,rear,seed:b.tile}));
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
      const scale=drop(232,end==='rear')/length;
      return [p,q,r,s].map(pt=>pt.map((v,k)=>p[k]+(v-p[k])*scale));
    });
  }
  return sweeps;
}
// Preserve the gold sunset reflected in Cao Mao's beads.
const finishGanlu=beads=>sharp(beads).linear([.94,.94,.95,.86],[0,0,0,0]).png().toBuffer();
module.exports={boards,strings,oilPanel,finishGanlu,ganluSweeps};
