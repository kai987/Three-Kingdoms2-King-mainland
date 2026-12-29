// The painter supplies the face, robe, scene and lacquered crown seat in one exposure.
// Use the same short-rim geometry and jade samples as the accepted ceremony plates.
'use strict';
const {createHash}=require('node:crypto');
const {execFileSync}=require('node:child_process');
const fs=require('node:fs');
const path=require('node:path');
const assert=require('node:assert/strict');
const sharp=require('sharp');
const base=require('../../docs/verification/art37/base.json');
const {panel,strands,mask,rim,renderHeight}=require('../art44/portraits.cjs');
const src=process.env.ART45_INPUT||'build/art45/input';
const out='build/art45/work/';
const proof='docs/verification/art45/';
const revision='85cd3992c78348f87f7dc67e23c5c3e14775b860';
const original=p=>execFileSync('git',['show',revision+':'+p],{maxBuffer:16<<20});
const hash=b=>createHash('sha256').update(b).digest('hex');
const crowns={
 1170:{c:[510,193],a:[0,-55],u:[187,0],drop:202,
   seat:'M426 239 C433 209 584 207 594 240 L596 301 H426Z',
   hair:'M426 234V288 Q345 311 345 403 V496 H675 V402 Q666 314 594 286V234Z',pin:[277,338,683]},
 1173:{c:[465,174],a:[132,-65],u:[130,17],drop:200,
   seat:'M388 216 C390 187 515 178 541 203 L542 288 H388Z',
   hair:'M389 210V264 Q333 290 327 411 V496 H633 V204Z',pin:[255,308,612]},
 1177:{c:[490,168],a:[128,-61],u:[134,18],drop:202,
   seat:'M405 213 C405 171 551 168 573 203 L576 271 H405Z',
   hair:'M405 207V273 Q342 307 341 404 V496 H648 V199Z',pin:[246,308,656]},
};
crowns[1178]=crowns[1177];
// Source, observed y of top contour on the 1,254 px canvas (computed for
// ceremonies), and native crop origin. No resampling of a face.
const side=1080;
const choice={
 1169:['1169b',104,90,20],1170:['1170b',null,87,76],1171:['1171',81,87,0],
 1172:['1172b',150,86,72],1173:['1173',null,72,26],1174:['1174b',195,89,116],
 1175:['1175b',176,88,99],1176:['1176',94,90,16],1177:['1177',null,82,24],
 1178:['1178',null,82,24],1179:['1179b',178,90,103],1180:['1180',87,82,6]
};
async function regalia(bytes,b,row){
 const front=[],rear=[];
 const [y,x1,x2]=b.pin;
 const back=await strands(b,-1,rear);
 const visible=await sharp(back).composite([{input:await mask('M'+x1+' '+(y-6)+'H'+x2+'v12H'+x1+'Z',1.4),blend:'dest-out'}]).png().toBuffer();
 const plate=await sharp(await panel(b)).composite([{input:await mask(b.seat,1.4),blend:'dest-out'}]).png().toBuffer();
 const overlay=await sharp(visible).composite([{input:plate},{input:await strands(b,1,front)}]).png().toBuffer();
 const scaled=await sharp(overlay).resize(row.native).png().toBuffer();
 Object.assign(row,{front,rear,center:b.c,frontMid:rim(b,1,0),rearMid:rim(b,-1,0),
   topOfHat:Math.round((b.c[1]+b.a[1]-Math.abs(b.u[1])-8)*row.native/1024)});
 for(const [x,y,h] of [...front,...rear])assert(x>0&&x<1024&&y>0&&y+h<=renderHeight);
 return sharp(await sharp(bytes).composite([{input:scaled,top:0,left:0}]).png().toBuffer());
}
async function assemble(){
 const manifest={},thumbs={};
 const installed=require('../../docs/verification/art45/installed.json');
 const legacy=require('../../docs/verification/art45/thumbs.json');
 const mode=process.argv[2];
 assert(['--check','--install','--preview'].includes(mode));
 const preview=mode==='--preview';
 const write=(file,data,before,previous)=>{
   if(preview)return;
   const now=fs.readFileSync(file);
   if(mode==='--install'&&!now.equals(data)&&[before,previous].includes(hash(now)))fs.writeFileSync(file,data);
   else assert(now.equals(data),file);
 };
 fs.mkdirSync(out,{recursive:true});
 for(const [key,[source,topOfHat,left,top]] of Object.entries(choice)){
   const id=Number(key),b=base[id],file='game/'+b.path;
   if(preview&&process.argv[3]&&!process.argv.slice(3).includes(key))continue;
   const bytes=fs.readFileSync(path.join(src,source+'.png'));
   const {width:native,height}=await sharp(bytes).metadata();
   assert.equal(native,1254);assert.equal(native,height);
   const input=hash(bytes);
   assert.equal(input,JSON.parse(fs.readFileSync(path.join(src,source+'.json'))).sha256);
   const row=manifest['/'+b.path]={id,key:b.key,group:b.group,source,input,old:hash(original(file)),native,left,top,side,mirror:b.mirror,topOfHat};
   const hat=crowns[id];
   assert.equal(!!hat,b.group.toLowerCase().includes('royal'));
   const image=hat?await regalia(bytes,hat,row):sharp(bytes);
   row.topOfHat-=top;
   const data=await image.extract({left,top,width:side,height:side}).removeAlpha().webp({quality:96,effort:5,smartSubsample:true}).toBuffer();
   row.sha=hash(data);
   fs.writeFileSync(out+id+'.webp',data);
   if(!preview)assert(row.topOfHat/side>=.05&&row.topOfHat/side<=.10,key);
   write(file,data,row.old,hat&&installed['/'+b.path]?.sha);
   if(!['painting','royal'].includes(b.group))continue;
   const thumb=path.join(path.dirname(file),'thumb',path.basename(file));
   const small=await sharp(data).resize(176).webp({quality:93,effort:5,smartSubsample:true}).toBuffer();
   thumbs[thumb]={id,old:hash(original(thumb)),sha:hash(small)};
   write(thumb,small,thumbs[thumb].old,hat&&legacy[thumb]?.sha);
 }
 if(!preview){
   assert.equal(Object.keys(thumbs).length,6);
   for(const [name,data] of Object.entries({installed:manifest,thumbs})){
     const f=proof+name+'.json';
     if(mode==='--install')fs.writeFileSync(f,JSON.stringify(data,null,2)+'\n');
     else assert.deepEqual(data,JSON.parse(fs.readFileSync(f)));
   }
 }
 console.log(mode,Object.keys(manifest).length,'portraits,',Object.keys(thumbs).length,'legacy thumbnails');
}
module.exports={regalia,choice,base,original,revision,hash};
if(require.main===module)assemble().catch(e=>{console.error(e);process.exitCode=1});
