// Liu Bian in the middle distance. Keep the old red board and the bowed pose.
'use strict';
const sharp=require('sharp');
const fs=require('node:fs');
const path=require('node:path');
const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const {execFileSync}=require('node:child_process');
const revision='3adc6678d4a2e117f28bdc349791584d1734e710';
const original=large=>execFileSync('git',['show',revision+':game/assets/loading/history/'+(large?'4k/':'')+'record-007.webp'],{maxBuffer:6<<20});
const hash=b=>createHash('sha256').update(b).digest('hex');
const crop={left:1548,top:340,width:570,height:530};
const rim={front:[[237,134],[305,128]],rear:[[306,95],[374,89]]};
const centre=side=>rim[side][0].map((v,k)=>(v+rim[side][1][k])/2);
const svg=d=>Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="1140" height="1060" viewBox="0 0 570 530"><path d="'+d+'" fill="white"/></svg>');
// Archived art40 comparison only. Current covers supply art47/strings.cjs.
async function curtain(dir,side){
 const front=side==='front',h=front?244:183,w=front?9:8;
 const strip=await sharp(path.join(dir,'ornament.png')).extract({left:224,top:0,width:66,height:1517}).png().toBuffer();
 const [a,b]=rim[side],layers=[];
 let silk='';
 for(let i=0;i<12;i++){
  const t=(i+.5)/12;
  const [x,y]=a.map((v,k)=>Math.round(2*(v+(b[k]-v)*t)));
  const angle=front?1.7:-10;
  silk+='<path stroke="#b0834e" stroke-width="1.9" d="M'+x+' '+y+'l'+(front?-4:31)+' '+(h-5)+'"/>';
  const input=await sharp(strip).resize(w,h,{fit:'fill'}).rotate(angle,{background:'#0000'})
    .linear(front?[1,1,.92,1]:[.82,.78,.69,1],[0,0,0,0]).png().toBuffer();
  layers.push({input,left:x-Math.floor(w/2)-(front?7:0),top:y});
 }
 assert.equal(layers.length,12);
 layers.unshift({input:Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="1140" height="1060">'+silk+'</svg>')});
 // Follow the far edge of the board and the contour of the black crown.
 if(!front)layers.push({input:svg('M376 91 L340 113 L345 179 Q370 186 382 226 H290V77H376Z'),blend:'dest-out'});
 return sharp({create:{width:1140,height:1060,channels:4,background:'#0000'}}).composite(layers).png().toBuffer();
}
async function render(plate,before,strings=curtain){
 const uhd=original(true),standard=original(false);
 assert.deepEqual([hash(standard),hash(uhd)],before);
 const meta=JSON.parse(fs.readFileSync(plate.replace(/\.png$/,'.json'),'utf8'));
 assert.equal(meta.baseline,revision);
 const ref=await sharp('game/assets/loading/history/record-183.webp').resize(540).png().toBuffer();
 assert.deepEqual(meta.referenceHashes,[hash(await sharp(uhd).extract(crop).png().toBuffer()),hash(ref)]);
 const mask=await sharp(svg('M212 119 L299 78 L386 72 L430 255 L384 248 L359 222 L322 235 L312 251 L277 254 L274 277 L210 279Z')).blur(3.9).png().toBuffer();
 const dir=path.dirname(plate);
 const clean=await sharp(plate).resize(1140,1060,{fit:'fill'}).png().toBuffer();
 const layer=await sharp(clean).composite([{input:await strings(dir,'rear')},{input:await strings(dir,'front')},{input:mask,blend:'dest-in'}]).png().toBuffer();
 const overlay=await sharp(layer).resize(570,530).blur(.66).png().toBuffer();
 const small=await sharp(overlay).resize(248,231,{fit:'fill'}).png().toBuffer();
 async function apply(file,input,left,top,eyeLine){
  const result=await sharp(file).composite([{input,left,top}]).removeAlpha().webp({lossless:true,effort:3}).toBuffer();
  const pixels=f=>sharp(f).removeAlpha().raw().toBuffer();
  const [a,b]=await Promise.all([pixels(file),pixels(result)]);
  const width=left===674?1672:3840;
  let count=0;
  for(let i=0;i<a.length;i+=3){
   if(a[i]===b[i] && a[i+1]===b[i+1] && a[i+2]===b[i+2])continue;
   const x=(i/3%width-left)*3840/width,y=(Math.floor(i/3/width)-top)*3840/width;
   assert(x>195&&x<443&&y>59&&y<292,'outside Liu Bian detail');
   assert(x<284 || y<eyeLine,'over eyes '+[x,y,width]);
   count++;
  }
  assert(count>0&&count<.006*a.length/3);
  console.log('Liu Bian',width,'changed pixels',count);
  return result;
 }
 return {overlay,standard:await apply(standard,small,674,148,268),uhd:await apply(uhd,overlay,1548,340,268)};
}
module.exports={render,centre,crop,rim};
