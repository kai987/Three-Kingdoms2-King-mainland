'use strict';
const sharp=require('sharp'),fs=require('fs');
const b='build/d22/',out='build/m315/public/d22/',plan=require('../../../build/d22/plan.json');
const scale=3,w=1248*scale,h=1200*scale;
fs.mkdirSync(out,{recursive:true});
const svg=s=>Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="'+w+'" height="'+h+'" viewBox="0 0 1248 1200">'+s+'</svg>');
const path=ps=>'M'+ps.map(p=>p.join(' ')).join('L');
let seed=20810;
function rand(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296}
const clamp=x=>Math.min(1,Math.max(0,x));
const rgb=(a,b,f)=>a+(b-a)*clamp(f);
function trail(r){
 const ps=r.ps.map(([x,y],i)=>{
  if(!i||i===r.ps.length-1)return [x,y];
  const s=.15*Math.sin(x*.31+y*.2)+.085*Math.sin(x*1.1-y*.43);
  return [x+s,y+.8*s];
 });
 return path(ps);
}
function bridge({a,z,length:L,id}){
 const rot=Math.atan2(z[1]-a[1],z[0]-a[0])*180/Math.PI;
 const main=L>=23;
 const w=id?(plan.ferries.some(p=>p[0]===z[0]&&p[1]===z[1])?3.6:2.75):main?5.1:4.1;
 const n=Math.ceil(L/1.08),stride=L/n;
 let details='';
 for(let k=0;k<n;k++){
  const hue=['#d1a16b','#c79357','#b7814b','#d1a064'][Math.floor(rand()*4)];
  details+='<rect x="'+k*stride+'" y="'+(-w*.5)+'" width="'+(stride-.12)+'" height="'+w+'" fill="'+hue+'"/>';
 }
 for(let side of [-1,1]){
  const v=side*w*.47;
  details+='<path d="M0 '+v+'h'+L+'" stroke="#4b301d" stroke-width=".78"/><path d="M0 '+(v-.24)+'h'+L+'" stroke="#ffdfa4" stroke-width=".3"/>';
  for(let i=0;i<=Math.ceil(L/4);i++){
   const x=i*L/Math.ceil(L/4);
   details+='<circle cx="'+x+'" cy="'+v+'" r=".58" fill="#543421"/><circle cx="'+(x-.1)+'" cy="'+(v-.3)+'" r=".4" fill="#edd19b"/>';
  }
 }
 return '<g transform="translate('+a.join(' ')+') rotate('+rot+')"><path d="M0 1.1h'+L+'" stroke="#061917" opacity=".6" stroke-width="'+(w+1.1)+'"/><path d="M0 0h'+L+'" stroke="#4b3327" stroke-width="'+(w+.6)+'"/>'+details+'</g>';
}
function jetties(){
 const code=fs.readFileSync('game/map-harbours.js','utf8');
 const defs=code.slice(code.indexOf('<defs>'),code.indexOf('</defs>')+7);
 return (defs+plan.ports.map(({kind,p,id})=>{
  const s=kind==='sea'?.34:.208;
  const city=plan.towns.find(t=>id.startsWith(t.id+'@'));
  const dir=city&&city.p[0]>p[0]?-1:1;
  return '<use href="#quay-'+kind+'" transform="translate('+p.join(' ')+') scale('+s*dir+' '+s+')"/>';
 }).join('')).replaceAll(' href=',' xlink:href=');
}
const names={fanyang:'涿',qi:'齊',wei:'鄴',shanyang:'山陽',bohai:'渤海',beihai:'北海',dongjun:'東郡',yan:'燕',dai:'代',liaoxi:'遼西',changshan:'常山',zhongshan:'中山',anping:'安平',pingyuan:'平原',jinan:'濟南',jiyin:'濟陰',dongping:'東平',zhao:'趙',julu:'鉅鹿',hejian:'河間',qinghe:'甘陵',langya:'琅邪',taishan:'泰山',lu:'魯',youbeiping:'右北平',lean:'樂安',chengyang:'城陽',dongguan:'東莞'};
async function props(){
 const images=[];
 for(const {p:[x,y],tier,id} of plan.towns){
  const giant=tier==='giant',size=giant?86:({yan:46,fanyang:44,liaoxi:43,jiyin:45,shanyang:48,langya:52})[id]||54;
  let f=sharp('game/assets/map-fort-'+tier+'.webp');
  if(!giant)f=f.flop();
  const img=await f.resize(size*scale).png().toBuffer({resolveWithObject:true});
  images.push({input:img.data,left:Math.round(x*scale-img.info.width/2),top:Math.round(y*scale-img.info.height/2)});
 }
 for(const {kind,p:[x,y],size} of plan.boats){
  const img=await sharp('game/assets/map-'+kind+'.webp').resize(size*scale).png().toBuffer({resolveWithObject:true});
  images.push({input:img.data,left:Math.round(x*scale-img.info.width*.5),top:Math.round(y*scale-img.info.height*.5)});
 }
 return images;
}
(async()=>{
 const dry=fs.readFileSync(b+'banks.raw');
 const mask=await sharp(svg('<g fill="none" stroke="white" stroke-linecap="round" stroke-linejoin="round">'+
  plan.lines.map(r=>'<path stroke-width="'+(r.port?1.9:2.85)+'" d="'+trail(r)+'"/>').join('')+'</g>')).extractChannel('alpha').raw().toBuffer();
 const blur=radius=>sharp(mask,{raw:{width:w,height:h,channels:1}}).blur(radius).greyscale().raw().toBuffer();
 const shoulder=await blur(5),near=await blur(1.45),ground=await sharp(b+'surface.png').removeAlpha().raw().toBuffer();
 for(let i=0;i<mask.length;i++){
  const x=i%w,y=i/w|0;
  if(!shoulder[i]||dry[(y/3|0)*1248+(x/3|0)])continue;
  const grain=rand()-.5;
  const e=Math.sin(x*.033+y*.061)+Math.sin(x*.072-y*.013);
  const lit=(ground[i*3+1]-108)*.29+grain*16+e*6;
  const shade=shoulder[i]/255,core=clamp((.72*near[i]+.28*mask[i])/255+grain*.08);
  const ruts=near[i]>172&&near[i]<225?-11:near[i]>235?3:0;
  for(let k=0;k<3;k++){
   const a=ground[i*3+k];
   const base=rgb(a,[117,86,45][k]+grain*18,shade*1.28);
   ground[i*3+k]=Math.max(0,Math.min(255,rgb(base,[215,172,111][k]+lit+ruts,core*.94)));
  }
 }
 const spans=svg(plan.decks.concat(plan.gangways).map(bridge).join(''));
 const roads=await sharp(ground,{raw:{width:w,height:h,channels:3}}).composite([{input:spans}]).removeAlpha().png().toBuffer();
 const quays=svg(jetties());
 const finished=await sharp(roads).composite([{input:quays},...await props()]).png().toBuffer();
 const save=(img,file)=>sharp(img).removeAlpha().webp({quality:94,smartSubsample:true,effort:4}).toFile(out+file+'.webp');
 await Promise.all([save(finished,'d22'),save(roads,'roads'),save(b+'surface.png','terrain'),save(b+'guide.png','original')]);
 await sharp(finished).resize(1248).png().toFile(b+'review.png');
 await sharp(finished).removeAlpha().png().toFile(b+'D2-2.png');
 fs.writeFileSync(out+'control.json',JSON.stringify({towns:plan.towns.map(({p,id,a,b})=>({p,id,a,b,name:names[id]})),ports:plan.ports,ferries:plan.ferries,boats:plan.boats,passes:plan.passes,forks:plan.forks,bridges:plan.decks.map(({a,z})=>a.map((v,i)=>(v+z[i])/2))}));
})();
