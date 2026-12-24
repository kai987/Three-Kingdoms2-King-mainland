'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict'),crypto=require('node:crypto'),sharp=require('sharp');
const z='build/m512/',base=z+'tiles/',before=process.env.MAP511_TILES||'game/assets/map-426/';
const W=2496,H=2400,N=14,core=i=>i%N>=2&&i/N>=2;
const hash=f=>crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex');
const rows=fs.readFileSync(z+'selection.tsv','utf8').trim().split('\n').slice(1).map(s=>s.split('\t'));
const chips=[],edges=[],seams=[],images=new Set();
const wait=()=>new Promise(resolve=>setTimeout(resolve,1000));
sharp.concurrency(1);
async function inspect(i){
 const [n,key,mode]=rows[i],file=base+key+'.webp';
 assert.equal(i,+n);assert.equal(key,'eqc-'+(i%N-2)+'-'+(Math.floor(i/N)-2));
 for(let t=0;!fs.existsSync(file)&&t<1800;t++)await wait();
 const {data,info}=await sharp(file).raw().toBuffer({resolveWithObject:true});
 assert.deepEqual([info.width,info.height,info.channels],[W+2,H+2,3]);
 const sha=hash(file);
 // The conservative 6-cell survey margin includes deep water on the west
 // edge. Where it misses the actual bank, a fresh encode can be identical.
 const same=sha===hash(before+key+'.webp');
 if(mode==='unchanged')assert(same,key);
 else if(same){
  console.log('No pixel change after repaint',key);
  assert.equal(key,'eqc--2-5');
 }
 images.add(sha);
 const edge=(x,y,dx,dy,count)=>{
  const out=Buffer.alloc(count*3);
  for(let p=0;p<count;p++){
   const j=((y+p*dy)*(W+2)+x+dx*p)*3;
   out[p*3]=data[j];out[p*3+1]=data[j+1];out[p*3+2]=data[j+2];
  }
  return out;
 };
 edges[i]=[edge(1,1,1,0,W),edge(1,H,1,0,W),edge(1,1,0,1,H),edge(W,1,0,1,H)];
 if(core(i)){
  const input=await sharp(data,{raw:{width:W+2,height:H+2,channels:3}}).extract({left:1,top:1,width:W,height:H}).resize(468,450).png().toBuffer();
  chips.push({input,left:(i%N-2)*468,top:(Math.floor(i/N)-2)*450});
 }
}
function compare(a,b,dir){
 const x=edges[a][dir+1],y=edges[b][dir];
 let d=0;
 for(let j=0;j<x.length;j++)d+=Math.abs(x[j]-y[j]);
 const kind=core(a)!==core(b)?'join':core(a)?'core':'rim';
 seams.push([rows[a][1],rows[b][1],kind,(d/x.length).toFixed(4)]);
}
(async()=>{
 for(const mode of ['core','rim','unchanged']){
  const work=rows.map((r,i)=>r[2]===mode?i:-1).filter(i=>i>=0);
  async function processRows(){while(work.length)await inspect(work.shift())}
  await Promise.all([processRows(),processRows()]);
  console.log(mode,'finished',images.size,'distinct images');
 }
 assert.equal(images.size,196);assert.equal(chips.length,144);
 for(let i=0;i<rows.length;i++){
  if(i+N<rows.length)compare(i,i+N,0);
  if(i%N<N-1)compare(i,i+1,2);
 }
 fs.writeFileSync(z+'seams.tsv',['first\tsecond\ttype\tmean_absolute_RGB',...seams.map(s=>s.join('\t'))].join('\n')+'\n');
 assert.equal(seams.length,364);
 for(const type of ['core','rim','join']){
  const values=seams.filter(p=>p[2]===type).map(p=>+p[3]);
  console.log(type,values.length,'mean',(values.reduce((a,b)=>a+b)/values.length).toFixed(4),'max',Math.max(...values));
  if(type==='join')assert.equal(values.length,24);
 }
 const name='world.webp';
 await sharp({create:{width:5616,height:5400,channels:3,background:'#173837'}}).composite(chips).webp({quality:89,effort:4}).toFile(base+name);
 for(let t=0;!fs.existsSync(z+'panels.tsv')&&t<1800;t++)await wait();
 const {width,height}=await sharp(base+'expanded.webp').metadata();
 assert.deepEqual([width,height],[6552,6300]);
 const report=fs.readFileSync(z+'panels.tsv','utf8').trim().split('\n').filter(s=>!s.startsWith(name+'\t'));
 assert.equal(report.length,198);
 report.push([name,'overview',hash(before+name),hash(base+name)].join('\t'));
 fs.writeFileSync(z+'panels.tsv',report.join('\n')+'\n');
 console.log('Two overviews verified');
})().catch(e=>{console.error(e);process.exitCode=1});
