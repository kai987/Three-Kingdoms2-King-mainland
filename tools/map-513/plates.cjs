'use strict';
const fs=require('fs'), sharp=require('sharp'),assert=require('assert/strict');
const z='build/m513/',d='docs/verification/map-513/';
const rows=JSON.parse(fs.readFileSync(d+'baseline.json'));
const xy=fs.readFileSync('tools/map-513/centres.txt','utf8').trim().split(/\s+/);
assert.equal(xy.length,208);
const large=[4,7,13,14,27,43,56,59,72,73,84,88,130,134,147,151,153,157,162,174,176,182,193,198];
const rest=rows.map(r=>r.n).filter(n=>xy[n-1]!=='-'&&!large.includes(n));
assert.equal(rest.length,180);
const groups=[];
for(const [numbers,side] of [[rest,3],[large,2]]){
 for(let i=0;i<numbers.length;i+=side*side)groups.push({side,numbers:numbers.slice(i,i+side*side)});
}
const clamp=(v,max)=>Math.max(0,Math.min(max,v));
async function main(){
 fs.mkdirSync(z+'plates',{recursive:true});
 for(const [j,{side,numbers}] of groups.entries()){
  const patches=[],size=1254/side,tile=side===3?182:273;
  const slots=[];
  for(const [i,n] of numbers.entries()){
   const row=rows[n-1];
   const [x,y]=xy[n-1].split(',').map(Number);
   const left=clamp(Math.round(x*19.2-size/2),3840-size),top=clamp(Math.round(y*2160/112-size/2),2160-size);
   const input=await sharp(z+'old/'+row.id+'.webp').extract({left,top,width:size,height:size}).resize(tile,tile).png().toBuffer();
   patches.push({input,left:i%side*tile,top:Math.floor(i/side)*tile});
   slots.push({n,id:row.id,left,top,size});
  }
  const id=String(j+1).padStart(2,'0');
  await sharp({create:{width:tile*side,height:tile*side,channels:3,background:'#2b281a'}}).composite(patches).png().toFile(z+'plates/'+id+'.png');
  groups[j]={id,side,slots};
 }
 const slots=JSON.stringify(groups,null,1)+'\n';
 if(process.env.VERIFY_ART)assert.equal(fs.readFileSync(d+'slots.json','utf8'),slots);
 else fs.writeFileSync(d+'slots.json',slots);
}
main().catch(e=>{console.error(e);process.exitCode=1});
