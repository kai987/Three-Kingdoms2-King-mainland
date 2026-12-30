// Assemble the new painted crown supports over the five original square portraits.
// Layout coordinates refer to the central 82% of the source width.
'use strict';
const sharp=require('sharp');
const fs=require('node:fs');
const path=require('node:path');
const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const {base,read,original,chosen,sheet,width:W,height:H}=require('./reference.cjs');
const input=process.env.ART44_INPUT||'build/art44/input';
const stock=process.env.ART40_INPUT||'build/art40/input';
const proof='docs/verification/art44/';
const hash=b=>createHash('sha256').update(b).digest('hex');
// Allow the far rim to sit lower without shortening the rear strands.
// Keep the painted panel's original texture scale.
const renderHeight=496,grainHeight=462;
const sun={
 c:[503,184],a:[154,-50],u:[124,18],drop:191,pin:[256,315,691],
 patch:'M137 92H856V363H140Z',
 seat:'M390 222 Q398 181 508 184 Q606 183 618 220 L618 278 H390Z',
 hair:'M388 257 L381 289 Q311 328 296 436H650V227Z'
};
const plan=[
 {c:[507,114],a:[0,-38],u:[239,0],drop:211,pin:[178,299,714],
  patch:'M163 46H864V327H159Z',
  seat:'M382 154 Q398 111 507 111 Q614 110 629 153 L640 210H375Z',
  hair:'M383 152V210 Q300 226 274 380H740 Q725 238 634 210V146Z'},
 {c:[500,134],a:[155,-47],u:[120,12],drop:198,pin:[195,304,690],
  patch:'M184 37H886V319H407L355 360H187Z',
  seat:'M384 167 Q395 135 476 123 Q587 108 614 145 L616 221H385Z',
  hair:'M385 178V243 Q324 293 313 371H593V166Z'},
 sun,sun,
 {c:[505,119],a:[38,-39],u:[230,3],drop:207,pin:[194,291,732],
  patch:'M123 55H891V316H125Z',
  seat:'M377 147 Q397 119 496 116 Q610 113 634 145 L643 240H367Z',
  hair:'M373 147 L349 277 Q316 308 284 399H733 L641 270 L636 148Z'}
];
const svg=body=>Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="'+W+'" height="'+renderHeight+'">'+body+'</svg>');
const empty=()=>sharp({create:{width:W,height:renderHeight,channels:4,background:'#0000'}});
const mask=(d,s)=>sharp(svg('<path fill="white" d="'+d+'"/>')).blur(s).png().toBuffer();
function rim({c,a,u},side,t){
 return c.map((v,i)=>v+side*a[i]+t*u[i]*(side === 1 ? 1 : .93));
}
async function panel(b){
 const [p,q,r,s]=[1,-1].flatMap(side=>[-1,1].map(t=>rim(b,side,t)));
 const [x,y]=rim(b,1,0);
 const d='M'+r+' L'+p+' Q'+[x,y-9]+' '+q+' L'+s+' Z';
 const grain=await sharp(path.join(stock,'support-1.png')).extract({left:1025,top:530,width:509,height:490})
   .resize(W,grainHeight,{fit:'fill'}).extend({bottom:renderHeight-grainHeight,extendWith:'copy'}).png().toBuffer();
 const edge=(w,color,dy)=>'<path stroke-linejoin="round" fill="none" d="'+d+'" stroke="'+color+'" stroke-width="'+w+'" transform="translate(0,'+dy+')"/>';
 const gild=svg(edge(10,'#351b06',-2)+edge(7,'#84572a',-3)+edge(2,'#e6af64',-5)+edge(1,'#fce4a0',-6)+edge(2,'#503019',-2)+edge(.9,'#dc9842',-.5));
 return sharp(grain).composite([{input:svg('<path fill="white" d="'+d+'"/>'),blend:'dest-in'},{input:gild}]).png().toBuffer();
}
async function strands(b,side,log){
 const h=Math.round(b.drop),w=side<0?10:12;
 const layers=[],pieces=[];
 let thread='';
 for(const [i,y] of [100,236,372,508,642,769,894,1016,1133,1251,1367,1485].entries()){
   const bead=sharp(path.join(stock,'ornament.png')).extract({left:b.coral?735:224,top:y-33,width:66,height:66}).resize(w,w);
   if(side<0)bead.linear([.82,.82,.82,1],[0,0,0,0]);
   pieces.push({input:await bead.png().toBuffer(),left:0,top:Math.round((h-w-4)*i/11)+4});
 }
 const beads=await sharp({create:{width:w,height:h,channels:4,background:'#0000'}}).composite(pieces).png().toBuffer();
 for(let i=0;i<12;i++){
   const t=(i+.5)/6-1,pt=rim(b,side,t);
   const x=Math.round(pt[0]),y=Math.round(pt[1]-(side===1?4.5*(1-t*t):0));
   assert(y>=0&&y+h<=renderHeight,'clipped ceremonial strand');
   log.push([x,y,h]);
   thread+='<path stroke="#412511" stroke-width="2.4" d="M'+x+' '+y+'v'+(h-5)+'"/><path stroke="#bf9251" stroke-width="1" d="M'+(x-.35)+' '+y+'v'+(h-5)+'"/>';
   layers.push({input:beads,left:x-w/2,top:y});
 }
 assert.equal(layers.length,12);
 layers.unshift({input:svg(thread)});
 if(side<0)layers.push({input:await mask(b.hair,1.6),blend:'dest-out'});
 return empty().composite(layers).png().toBuffer();
}
async function apply(id,cap,info){
 const index=chosen.indexOf(id),b=plan[index],bytes=read(id);
 const side=(await sharp(bytes).metadata()).width,w=Math.round(side*.82);
 const clean=await sharp(cap).extract({left:0,top:index*H,width:W,height:H})
   .extend({bottom:renderHeight-H,extendWith:'copy'}).png().toBuffer();
 const crop=async(d,s)=>sharp(clean).composite([{input:await mask(d,s),blend:'dest-in'}]).png().toBuffer();
 const layers=[await crop(b.patch,4)];
 if(b===sun){
   // Three old strings continue across the sky beyond the painted study.
   const sky=await sharp(clean).extract({left:135,top:276,width:172,height:86}).resize(172,184,{fit:'fill'}).png().toBuffer();
   const patch=await empty().composite([{input:sky,left:135,top:276}]).png().toBuffer();
   layers.push(await sharp(patch).composite([{input:await mask('M153 310H299L279 443H155Z',4),blend:'dest-in'}]).png().toBuffer());
 }
 const [y,x0,x1]=b.pin;
 const pin='M'+x0+' '+(y-10)+'H'+x1+'v20H'+x0+'Z';
 layers.push(await strands(b,-1,info.rear),await crop(pin,1.1),await panel(b),await crop(b.seat,1.3),await strands(b,1,info.front));
 const overlay=await empty().composite(layers.map(input=>({input,left:0,top:0}))).png().toBuffer();
 const scaled=await sharp(overlay).resize(w).png().toBuffer();
 const result=await sharp(bytes).composite([{input:scaled,top:0,left:Math.floor((side-w)/2)}]).removeAlpha()
    .webp({quality:97,effort:5,smartSubsample:true}).toBuffer();
 Object.assign(info,{id,side,old:hash(bytes),sha:hash(result),center:b.c,frontMid:rim(b,1,0),rearMid:rim(b,-1,0),
   topOfHat:Math.round((b.c[1]+b.a[1]-b.u[1]-8)*w/W)});
 assert(info.topOfHat/side>=.05 && info.topOfHat/side<=.10);
 return result;
}
async function run(){
 const mode=process.argv[2],install=mode==='--install',trial=mode==='--preview';
 const manifest={},thumbs={};
 assert(hash(await sheet())===hash(fs.readFileSync(path.join(input,'heads.png'))));
 const cap=await sharp(path.join(input,'supports.png')).resize(W,H*5,{fit:'fill'}).png().toBuffer();
 function write(p,bytes,id){
  if(trial)fs.writeFileSync('build/art44/work/'+id+'.webp',bytes);
  else if(install)fs.writeFileSync(p,bytes);
  else assert(bytes.equals(fs.readFileSync(p)),p);
 }
 for(const id of chosen){
  const file='/'+base[id].path;
  const info=manifest[file]={front:[],rear:[]};
  const bytes=await apply(id,cap,info);
  write('game'+file,bytes,id);
  if(file.includes('/later/'))continue;
  const thumb='game'+file.replace('imperial/','imperial/thumb/');
  const small=await sharp(bytes).resize(176).webp({quality:93,effort:5,smartSubsample:true}).toBuffer();
  thumbs[thumb]={id,old:hash(original(thumb)),sha:hash(small)};
  write(thumb,small,id+'-thumb');
 }
 if(!trial)for(const [k,v] of Object.entries({portraits:manifest,thumbs})){
   const f=proof+k+'.json';
   if(install)fs.writeFileSync(f,JSON.stringify(v,null,2)+'\n');
   else assert.deepEqual(v,JSON.parse(fs.readFileSync(f,'utf8')));
 }
 console.log('Portraits',chosen.length,'thumbs',Object.keys(thumbs).length,mode||'replayed');
}
module.exports={panel,strands,mask,rim,renderHeight};
if(require.main===module)run().catch(e=>{console.error(e);process.exitCode=1});
