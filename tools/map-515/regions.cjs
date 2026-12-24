// Read each transparent atlas at native resolution. Exclude isolated fragments
// belonging to adjacent cells. Never rescale, repaint or flatten silhouettes.
'use strict';
const sharp=require('sharp'),fs=require('node:fs'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const input=process.env.MAP515_RAW||'build/m515/raw/',output='game/assets/regional/';
const grid={
 towns1:'bactria gandhara ganges oasis southern lanka steppe highland taiga',
 towns2:'yayoi fortress samhan pyu mekong cham islands upland woodland',
 kushan:'gandhara mathura taxila ganges',
 quays:'yayoi korea samhan india lanka indus pyu mekong islands'
};
async function split(key,ids){
 const bytes=fs.readFileSync(input+key+'.png');
 const {data,info:{width:w,height:h,channels}}=await sharp(bytes).raw().toBuffer({resolveWithObject:true});
 assert.equal(channels,4);
 const n=Math.sqrt(ids.length);
 const chart={sha256:crypto.createHash('sha256').update(bytes).digest('hex'),w,h,sprites:{}};
 // Assign connected opaque components by their centroid, not by nominal
 // grid lines. Small dock piles and fence posts can lie outside a cell.
 const labels=new Uint8Array(w*h),queue=new Uint32Array(w*h);
 const parts=[];
 for(let i=0;i<labels.length;i++){
  if(labels[i]||data[4*i+3]<25)continue;
  queue[0]=i;labels[i]=255;
  let used=1,sx=0,sy=0;
  for(let j=0;j<used;j++){
   const p=queue[j],x=p%w,y=Math.floor(p/w);
   sx+=x;sy+=y;
   for(const t of [p-w,p+w,x?p-1:-1,x<w-1?p+1:-1]){
    if(t<0||t>=labels.length||labels[t]||data[4*t+3]<25)continue;
    queue[used++]=t;labels[t]=255;
   }
  }
  const tile=Math.floor(n*sx/used/w)+n*Math.floor(n*sy/used/h);
  if(used>2000)parts.push([tile,used]);
  if(used>=12)for(let j=0;j<used;j++)labels[queue[j]]=tile+1;
 }
 console.log(key,w,h,parts);
 for(let i=0;i<ids.length;i++){
  // The Kushan study supersedes two early designs.
  if(key==='towns1'&&[1,2].includes(i))continue;
  // Two studies have no corresponding GIS landing in this edition.
  if(key==='quays'&&['korea','indus'].includes(ids[i]))continue;
  const name=(key==='quays'?'port-':'town-')+ids[i];
  let l=w,r=0,t=h,b=0;
  for(let j=0;j<labels.length;j++)if(labels[j]===i+1){
    const x=j%w,y=Math.floor(j/w);
    l=Math.min(l,x);r=Math.max(r,x);t=Math.min(t,y);b=Math.max(b,y);
  }
  const width=r-l+1,height=b-t+1;
  if(width<140||width>w*1.26/n||height>h*1.26/n)throw Error(name+' '+[l,t,width,height]);
  const side=Math.max(width,height)+6,pixels=Buffer.alloc(side*side*4);
  for(let y=t;y<=b;y++)for(let x=l;x<=r;x++){
   const pos=y*w+x;
   if(labels[pos]!==i+1)continue;
   const p=(y-t+Math.floor((side-height)/2))*side+x-l+Math.floor((side-width)/2);
   pixels.writeUInt32LE(data.readUInt32LE(4*pos),4*p);
  }
  chart.sprites[name]={l,t,width,height,side};
  await sharp(pixels,{raw:{width:side,height:side,channels:4}}).webp({quality:96,alphaQuality:100,effort:4,smartSubsample:true}).toFile(output+name+'.webp');
 }
 return chart;
}
(async()=>{
 fs.mkdirSync(output,{recursive:true});
 const result={};
 for(const [key,layout] of Object.entries(grid))result[key]=await split(key,layout.split(' '));
 fs.writeFileSync('docs/verification/map-515/icons.json',JSON.stringify(result,null,1)+'\n');
})().catch(e=>{console.error(e);process.exitCode=1});
