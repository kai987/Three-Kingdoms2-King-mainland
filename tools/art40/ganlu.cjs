// Coordinates are local to the 1000 x 840 detail of the existing 4K painting.
// Two moving curtains share the tilt of the original, not the static court pose.
'use strict';
const sharp = require('sharp');
const fs = require('node:fs');
const {execFileSync} = require('node:child_process');
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const base='37b1b31262404ebcb72f503c2819a8c865b86cb5';
const crop={left:2840,top:50,width:1000,height:840};
const hash=b=>createHash('sha256').update(b).digest('hex');
const original=large=>execFileSync('git',['show',base+':game/assets/loading/history/'+(large?'4k/':'')+'ganlu.webp'],{maxBuffer:4<<20});
const svg=(body,scale=1)=>Buffer.from(`<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="${1000*scale}" height="${840*scale}" viewBox="0 0 1000 840">${body}</svg>`);
// Each row is the two control points and free end of a silk cord. Keep the
// displaced, crossing tips here: the old picture captures the instant of impact.
const motion={
  front:{rim:[[353,253],[541,257]],curves:[
    [311,311,235,369,170,383], [319,324,255,350,201,393],
    [332,321,261,381,165,413], [343,321,281,369,220,396],
    [366,322,267,391,188,425], [375,327,271,390,214,411],
    [389,325,281,384,236,404], [395,350,292,375,211,443],
    [418,344,311,381,241,424], [427,351,296,377,259,449],
    [451,359,335,381,281,430], [467,347,357,385,303,451]
  ]},
  rear:{rim:[[543,490],[711,495]],curves:[
    [570,553,597,606,631,621], [581,563,613,597,651,608],
    [583,551,607,615,673,628], [595,560,643,604,686,608],
    [611,561,656,615,712,617], [626,553,668,595,721,595],
    [637,558,702,614,750,606], [659,552,706,585,765,582],
    [672,558,733,580,781,570], [688,547,755,578,806,554],
    [709,549,766,561,829,541], [736,549,791,544,848,514]
  ]}
};
function paths({rim:[a,b],curves}){
  assert.equal(curves.length,12);
  return curves.map((c,i)=>{
    const p=a.map((n,k)=>n+(b[k]-n)*(i+.5)/12);
    return [p,c.slice(0,2),c.slice(2,4),c.slice(4)];
  });
}
function point([p,q,r,s],t){
  const u=1-t;
  return p.map((v,k)=>v*u**3+3*q[k]*t*u*u+3*r[k]*t*t*u+s[k]*t**3);
}
// Reuse highlights and shadow from the actual terminal beads, with the same
// direction of sunset light. Render at double scale before fitting the detail.
async function curtain(detail,sweeps){
  const swatches=[[292,444,6],[255,439,6],[305,431,5],[194,429,8]];
  const beads=await Promise.all(swatches.map(async ([x,y,r],i)=>{
    const png=await sharp(detail).extract({left:x-r,top:y-r,width:r*2,height:r*2}).png().toBuffer();
    return `<image id="b${i}" x="-1" y="-1" width="2" height="2" xlink:href="data:image/png;base64,${png.toString('base64')}"/>`;
  }));
  const layers=[];
  for(const [name,arc] of Object.entries(motion)){
    const front=name==='front';
    (sweeps?.[name]||paths(arc)).forEach((s,i)=>{
      const [p,a,b,c]=s, d=`M${p}C${a} ${b} ${c}`;
      layers.push(`<g opacity="${.80+.16*(i%4)/3}"><path d="${d}" fill="none" stroke="#82421b" stroke-width="1.9"/><path d="${d}" fill="none" stroke="#e4ae65" stroke-width="1.06"/>`);
      for(let j=0;j<12;j++){
        const t=(j+.27+.13*Math.sin(i*4+j*3)*(j<11?1:0))/11.27;
        const [x,y]=point(s,t);
        const end=j===11;
        const r=(front?1:.88)*(end?6.66+1.09*Math.sin(i*4):3.58+.68*t+.48*Math.sin(i*2+j*8));
        const index=end?[3,1,0][i%3]:(j+2*i)%3;
        layers.push(`<g transform="translate(${x} ${y}) scale(${r})" clip-path="url(#disc)"><use xlink:href="#b${index}"/></g>`);
      }
      layers.push('</g>');
    });
  }
  return sharp(svg(`<defs><clipPath id="disc"><circle r="1"/></clipPath>${beads.join('')}</defs>${layers.join('')}`,2)).resize(1000,840).blur(.84).png().toBuffer();
}
async function paint(plate,detail,finish,sweeps){
  // Follow the two curtains separately. The actor's hair, face, gold plaque,
  // canopy fringe and the guard must remain outside the painted area.
  const shape='M330 230 L550 236 L731 486 L786 501 L853 501 L874 537 L771 627 L627 647 L599 593 L596 545 L591 513 L583 492 L596 453 L548 398 L539 379 L535 360 L471 352 L451 384 L359 393 L316 460 L147 452 L145 365 L317 299 Z';
  const mask=await sharp(svg('<path fill="white" d="'+shape+'"/>')).blur(3).png().toBuffer();
  const clean=await sharp(plate).resize(1000,840,{fit:'fill'}).removeAlpha().blur(.84).png().toBuffer();
  const beads=await curtain(detail,sweeps);
  if(sweeps){
    // The old restoration mask ends at the original tips. Keep that mask for
    // the painted background only. New strands continue past it behind the hair.
    const hair=await sharp(svg('<path fill="white" d="M220 446 L583 446 V492 L591 513 L596 545 L599 593 L627 647 L629 715 H220Z"/>')).blur(2).png().toBuffer();
    const layer=await sharp(await finish(beads)).composite([{input:hair,blend:'dest-out'}]).png().toBuffer();
    return sharp(clean).ensureAlpha().composite([{input:mask,blend:'dest-in'},{input:layer}]).png().toBuffer();
  }
  return sharp(clean).composite([{input:finish?await finish(beads):beads},{input:mask,blend:'dest-in'}]).png().toBuffer();
}
// The lossless outputs keep the original decoded pixels everywhere else,
// including both eyes, the expression and the point of impact.
async function validate(before,after,large) {
  const read=src=>sharp(src).removeAlpha().raw().toBuffer();
  const [a,b]=await Promise.all([read(before),read(after)]);
  const w=large?3840:1672;
  assert.equal(a.length,b.length);
  const [left,top,right,bottom]=large?[2978,273,3761,746]:[1296,118,1639,326];
  const [x0,y0,x1,y1]=large?[3100,519,3410,680]:[1350,226,1484,296];
  let count=0;
  for(let i=0;i<a.length;i+=3){
    if(a[i]===b[i] && a[i+1]===b[i+1] && a[i+2]===b[i+2])continue;
    const x=i/3%w,y=Math.floor(i/3/w);
    assert(x>=left && y>=top && x<=right && y<=bottom,'edit outside crown');
    assert(x<x0 || x>x1 || y<y0 || y>y1,'changed face '+[x,y]);
    count++;
  }
  assert(count>0 && count<.016*a.length/3,'Ganlu edit area');
  console.log('Ganlu',w,'changed pixels',count,'of',a.length/3);
}
async function render(plate,before,finish,sweeps){
  const uhd=original(true),standard=original(false);
  assert.deepEqual([hash(standard),hash(uhd)],before);
  const input=JSON.parse(fs.readFileSync(plate.replace(/\.png$/,'.json'),'utf8'));
  assert.equal(input.baseline,base);
  const reference=await sharp('game/assets/loading/history/record-183.webp').resize(540).png().toBuffer();
  const detail=await sharp(uhd).extract(crop).png().toBuffer();
  assert.deepEqual(input.referenceHashes,[hash(detail),hash(reference)]);
  const overlay=await paint(plate,detail,finish,sweeps);
  const small=await sharp(overlay).resize(435,366,{fit:'fill'}).png().toBuffer();
  const encode=(file,input,left,top)=>sharp(file).composite([{input,left,top}]).removeAlpha()
    .webp({lossless:true,effort:3}).toBuffer();
  const result={overlay,standard:await encode(standard,small,1237,22),uhd:await encode(uhd,overlay,crop.left,crop.top)};
  await validate(standard,result.standard,false);
  await validate(uhd,result.uhd,true);
  return result;
}
module.exports={motion,paths,original,render};
