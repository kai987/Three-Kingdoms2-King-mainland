// Assemble a reference sheet for the art tool. No game file is written.
const sharp=require('sharp'),fs=require('fs');
const revision=[518,519,520].includes(Number(process.env.TK2_PORTRAITS))?Number(process.env.TK2_PORTRAITS):517;
const d='docs/verification/map-'+revision+'/', b='build/m'+revision+'/';
const base=fs.readFileSync(d+'baseline.jsonl','utf8').trim().split('\n').map(JSON.parse);
const plan=JSON.parse(fs.readFileSync(d+'sheets.json'));
(async()=>{for(const [key,{n,ids}] of Object.entries(plan)){
 if(key==='p22'||(process.argv[2]&&!key.startsWith(process.argv[2])))continue;
 const size=Math.floor(1248/n);
 const layers=await Promise.all(ids.map(async (id,i)=>({
 input:await sharp(b+'old/game'+base[id].path).resize(size,size).png().toBuffer(),left:i%n*size,top:Math.floor(i/n)*size})));
 const file=b+'ref/'+key+'.png'
 await sharp({create:{width:n*size,height:n*size,channels:3,background:'#000'}}).composite(layers).png().toFile(file);
 await sharp(file).resize(336).jpeg().toFile(b+'ref/'+key+'.jpg')
}})()
