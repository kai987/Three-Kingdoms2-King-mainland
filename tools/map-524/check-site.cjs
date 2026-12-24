'use strict';
// Validate decoded highlights on the final WebPs in addition to reviewing both complete portraits.
const fs=require('node:fs'),crypto=require('node:crypto'),sharp=require('sharp'),assert=require('node:assert/strict');
const b='build/m524/',d='docs/verification/map-524/';
const rows=JSON.parse(fs.readFileSync(d+'results.json'));
const root=b+'site';
const expected=new Map(fs.readFileSync('docs/verification/map-523/people.jsonl','utf8').trim().split('\n').map(line=>{
 const r=JSON.parse(line);return [r.path,r.hashes.at(-1)];
}));
for(const r of rows)expected.set(r.path,r.sha);
assert.equal(expected.size,1265);
for(const [asset,hash] of expected){
 assert.equal(crypto.createHash('sha256').update(fs.readFileSync(root+asset)).digest('hex'),hash,asset);
}
for(const file of ['app.js','portraits.js','officer-paintings.js','court-rulers.js','portraits.css']){
 assert(fs.readFileSync(root+'/'+file).equals(fs.readFileSync('game/'+file)),file);
}
async function measure(path,xs,tip){
 const {data,info}=await sharp(path).removeAlpha().raw().toBuffer({resolveWithObject:true});
 assert.equal(info.width,1254);
 // The terminal gold bead has a bright, compact specular reflection. Take the brightest
 // spot on each side of the last white pearl and look for the dark edge below it.
 return xs.map(x=>{
  let best=-Infinity,location;
  for(let y=tip-5;y<=tip+4;y++){
   let contrast=0;
   for(let u=x-3;u<=x+3;u++){
    const at=v=>data[(v*info.width+u)*3+1];
    contrast+=at(y)-at(y+9);
   }
   if(contrast>best){best=contrast;location=y}
  }
  return [x,location,Math.round(best/7)];
 });
}
(async()=>{
 const checks=[];
 for(const r of rows.filter(r=>r.n===1222)){
  const xs=r.year?[440,488,533,578,624,670,713,758,800,843,886,929]:[439,487,534,579,625,670,715,758,800,842,884,926];
  const render=await measure(root+r.path,xs,r.year?343:345);
  const ys=render.map(p=>p[1]);
  const delta=Math.max(...ys)-Math.min(...ys);
  const draft=await measure(b+'tiles/'+(r.year?'sunlatefix':'sun2fix')+'-1222.webp',xs,r.year?343:345);
  const beads=a=>a.filter(p=>p[2]>=45).length;
  checks.push({path:r.path,render,draft,delta,found:beads(render),draftFound:beads(draft)});
 }
 console.log(JSON.stringify(checks));
 for(const c of checks)assert(c.found===12&&c.draftFound<12&&c.delta<=6);
 fs.writeFileSync(d+'site.json',JSON.stringify({assets:expected.size,checks},null,1)+'\n');
})().catch(e=>{console.error(e);process.exitCode=1});
