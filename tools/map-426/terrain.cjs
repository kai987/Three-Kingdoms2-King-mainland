// Project the game's landscape texture atlas into the GIS coordinate grid.
// Every function of position is evaluated in global pixels (including gutters).
'use strict';
const sharp=require('sharp'),fs=require('node:fs');
sharp.cache(false);sharp.concurrency(1);
const dir='game/assets/map-426/',tmp='build/m426/',w=2498,h=2402,size=w*h;
const clamp=x=>Math.max(0,Math.min(1,x)),mix=(a,b,t)=>a+(b-a)*t;
const ease=x=>{x=clamp(x);return x*x*(3-2*x)};
function hash(x,y){
 let n=Math.imul(43813,x)^Math.imul(y,357239);
 n=Math.imul(n^n>>>16,0x45d9f3b);n=Math.imul(n^n>>>16,0x45d9f3b);
 return ((n^n>>>16)>>>0)/4294967296;
}
function noise(x,y){
 const i=Math.floor(x),j=Math.floor(y),u=ease(x-i),v=ease(y-j);
 return mix(mix(hash(i,j),hash(i+1,j),u),mix(hash(i,j+1),hash(i+1,j+1),u),v)-.5;
}
function repeat(x){const r=Math.floor(Math.abs(x))%1212;return r<606?r:1211-r}
function index(u,v){return 3*((10+repeat(v))*1254+10+repeat(u))}
const half=627*3,lower=half*1254;
const summits=JSON.parse(fs.readFileSync(tmp+'peaks.json'));
function reliefArt(i,j,fields,result,ridges){
 const x0=2496*i-1,y0=2400*j-1;
 for(const [cx,cy,kind,z,relief] of summits){
  const x=cx*2-x0,y=cy*2-y0;
  if(x< -340||x>w+340||y< -290||y>h+290)continue;
  const size=clamp(.16+relief/1250+z/9200),flip=hash(cx,cy)>.5;
  const span=Math.round((258+size*368)*(.78+.46*hash(cy,cx)));
  const tall=Math.round(span*(kind===2?.28:.43)*(.88+hash(cx+1,cy)*.28));
  const left=Math.round(x-span*.5),top=Math.round(y-tall*.56),tilt=(hash(cy+4,cx)-.5)*.26;
  const u0=(kind%3)*591,v0=Math.floor(kind/3)*296;
  for(let a=0;a<span;a++){
   const col=left+a;
   if(col<0||col>=w)continue;
   const u=u0+Math.floor((flip?span-1-a:a)*590/span);
   const start=top+Math.round(tilt*(a-span*.5));
   for(let b=0;b<tall;b++){
    const row=start+b;
    if(row<0||row>=h)continue;
    const v=v0+Math.floor(b*295/tall),offset=4*(1774*v+u);
    if(ridges[offset+3]===0)continue;
    const k=((j%2)*1200+Math.floor((row+1)/2))*w+(i%2)*1248+Math.floor((col+1)/2);
    const alpha=.88*ridges[offset+3]/255*ease((fields[5][k]-5)/8)*ease(fields[6][k]/16)*
      ease((fields[1][k]-2)/9)*ease(fields[2][k]/65)*ease((tall-b)/(.38*tall))*ease(Math.min(a,span-a)/(.19*span));
    if(!alpha)continue;
    const pos=3*(row*w+col);
    for(let c=0;c<3;c++)result[pos+c]=Math.round(mix(result[pos+c],ridges[offset+c]*(c===2?.85:1.02),alpha));
   }
  }
 }
}
async function draw(i,j,paint,ridges){
 const key=i+'-'+j,fields=fs.readFileSync(tmp+(i>>1)+'-'+(j>>1)+'.bin');
 if(fields.length!==size*7)throw Error(key);
 const [sea,land,rise,height,shading,road,sites]=Array.from({length:7},(_,n)=>fields.subarray(size*n,size*(n+1)));
 // Interpolate the original 1/8-unit GIS fields, then synthesise the
 // pigments, lithology, grain and vegetation at 1/16, before encoding.
 const result=Buffer.alloc(size*3);
 let treesOnRoad=0,centres=0;
 for(let row=0;row<h;row++)for(let col=0;col<w;col++){
  const p=row*w+col,x=(2496*i+col-1.5)/2,y=(2400*j+row-1.5)/2;
  const u0=(i%2)*1248+(col+.5)/2,v0=(j%2)*1200+(row+.5)/2;
  const k0=Math.floor(v0)*w+Math.floor(u0),fx=u0%1,fy=v0%1;
  const sample=t=>mix(mix(t[k0],t[k0+1],fx),mix(t[k0+w],t[k0+w+1],fx),fy);
  const a=noise(x/119,y/101),b=noise(x/31+66,y/34),c=noise(x/8,y/7),grain=hash(x*2+.5,y*2+.5)-.5;
  const coast=sample(sea)-sample(land),s=Math.max(0,coast),l=Math.max(0,-coast),z=sample(height),light=sample(shading)-128;
  let r,g,blue;
  if(s){
   const depth=ease(s/115),inlet=ease(s/14);
   const water=index(x*.82+a*16,y*.95+b*3+noise(x/76,y/44)*5)+lower+half;
   const streak=(paint[water]+paint[water+1]-137)*(.24-.045*depth);
   const foam=clamp((2.3-s+grain*2+c*2)/3);
   // Read sub-unit wet cells as shaded shallows, without changing
   // the GIS classification or trimming navigable centre lines.
   const shade=ease((sample(rise)+z*.1-60)/140)*(1-ease(s/7));
   const t=streak+foam*(35-shade*27)+a*12+b*7-shade*34;
   r=22+45*(1-inlet)+t;g=101+36*(1-inlet)-31*depth+t;blue=116+21*(1-inlet)-29*depth+t*.88-shade*23;
  }else{
   const ridge=ease((sample(rise)+b*52+c*17-36)/130);
   const dry=Math.max(ease((3050-y+a*410+b*80)/760)*ease((11090-x)/1800),ease((5100-x)/2400)*ease((6600-y+a*500)/1400));
   const snow=ease((z-199+light*.26+b*30)/52);
   const field=ease((x-7100)/1760)*ease((y-2740)/700)*ease((5650-y)/1470);
   const u=x*.84+14*a+1.2*b,v=y*.86+noise(x/101,y/133)*11+.7*c;
   const paddies=index(u,v),forest=index(x*.92-12*a,y*.94+5*b)+half;
   const peak=index(x*1.27+12*a+1.5*b,y*1.32-9*a+noise(x/53,y/68)*2)+lower;
   const farms=ease(.20+field*.72+a*1.15-b*.52+c*.35);
   // Restrict forest canopies and stone outcrops to the two sides. A
   // low grass verge remains even where a future opening uses another road.
   const canopy=ease((sample(road)-4.5)/(4+2*b+2*c))*ease(sample(sites)/13);
   if(sample(road)<=4){centres++;if(canopy!==0)treesOnRoad++}
   const bank=ease((6-l+grain*3+c*6+b*3)/6);
   const trail=107+grain*41+c*38+b*38+a*19+light*.56+farms*18;
   const lit=light*(.30+ridge*.18)+a*10+grain*8;
   for(let k=0;k<3;k++){
    const grove=mix(paint[forest+k],paint[paddies+k],farms);
    const high=paint[peak+k];
    let value=mix(grove,high,ridge);
    const stone=paint[peak]*.35+paint[peak+1]*.55+paint[peak+2]*.1;
    value=mix(value,stone*(k===0?1.16:k===1?.98:.68)+(k===0?46:k===1?32:15),dry*.92);
    value=mix(value,stone*.77+104+k*8,snow);
    value=value*.88+lit+(k===0?12:k===1?14:18);
    const carpet=trail*(k===0?.96:k===1?.965:.485)+(dry*20);
    value=mix(carpet,value,canopy);
    value=mix(value,(k===0?141:k===1?123:88)+(grain*39+c*47+b*40+light*.35),bank*(.86-ridge*.36));
    if(k===0)r=value;else if(k===1)g=value;else blue=value;
   }
  }
  const q=p*3;
  result[q]=Math.round(255*clamp(r/255));
  result[q+1]=Math.round(255*clamp(g/255));
  result[q+2]=Math.round(255*clamp(blue/255));
 }
 if(treesOnRoad)throw Error(key);
 reliefArt(i,j,[sea,land,rise,height,shading,road,sites],result,ridges);
 const raw={width:w,height:h,channels:3};
 await sharp(result,{raw}).webp({quality:87,effort:3}).toFile(dir+'eqc-'+key+'.webp');
 await sharp(result,{raw}).extract({left:1,top:1,width:w-2,height:h-2}).resize(468,450).png().toFile(tmp+key+'.png');
 console.log(key,centres,treesOnRoad);
}
(async()=>{
 const paint=await sharp('game/map-source/valleys.png').removeAlpha().raw().toBuffer();
 const ridges=await sharp('game/map-source/ridges.png').ensureAlpha().raw().toBuffer();
 const layers=[];
 const jobs=[];
 for(const i of [6,7,5,4,8,9,3,2,0,1,10,11])for(const j of [3,2,4,5,1,0,6,7,8,9,10,11]){
  jobs.push([i,j]);
  layers.push({input:tmp+i+'-'+j+'.png',left:i*468,top:j*450});
 }
 if(process.argv[2]!==undefined){
  for(const [i,j] of jobs.filter((_,n)=>n%4===Number(process.argv[2])))await draw(i,j,paint,ridges);
  return;
 }
 await sharp({create:{width:5616,height:5400,channels:3,background:'#134655'}}).composite(layers).webp({quality:86}).toFile(dir+'world.webp');
 await sharp('game/assets/map-fort-outpost.webp').extend({top:8,bottom:8,left:4,right:4,background:'#00000000'}).webp({lossless:true}).toFile(dir+'outpost.webp');
 for(const key of ['normal','large','giant'])
  await sharp('art/map-400-forts/'+(key==='giant'?'axis/':'towns/')+key+'.png').resize({width:{normal:464,large:576,giant:672}[key],height:{normal:304,large:432,giant:496}[key],fit:'contain',background:'#00000000'}).webp({quality:95}).toFile(dir+key+'.webp');
})().catch(e=>{console.error(e);process.exitCode=1});
