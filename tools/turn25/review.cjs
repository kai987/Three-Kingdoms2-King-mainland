// Index the flagged pairs from highest to lowest score, with a gutter between pairs.
const sharp=require('sharp'), fs=require('node:fs'), crypto=require('node:crypto');
const d='docs/verification/turn25/';
const report=JSON.parse(fs.readFileSync(d+'near.json'));
const frames=require('../../docs/verification/turn25/after.json');
const pairs=Object.values(report).flat().sort((a,b)=>b[2]-a[2]);
(async()=>{
 const keys=new Map();
 for(const file of new Set(pairs.flatMap(r=>r.slice(0,2)))){
  const buf=fs.readFileSync(file),[,,,sha,,mirror]=frames[file];
  if(crypto.createHash('sha256').update(buf).digest('hex')!==sha)throw Error(file);
  keys.set(file,await sharp(buf).flop(mirror).resize(76).png().toBuffer());
 }
 for(let start=0;start<pairs.length;start+=98){
  const rows=pairs.slice(start,start+98);
  const images=rows.flatMap((pair,i)=>pair.slice(0,2).map((file,j)=>({
   input:keys.get(file),top:Math.floor(i/7)*82,left:(i%7)*170+j*77
  })));
  await sharp({create:{width:7*170-17,height:Math.ceil(rows.length/7)*82-6,channels:3,background:'#0d2727'}}).composite(images).jpeg({quality:93}).toFile(d+'review-'+(1+start/98)+'.jpg');
 }
})();
