const fs=require("node:fs"),sharp=require("sharp");
const d="docs/verification/map-520/",b="build/m520/";
const rows=fs.readFileSync(d+"baseline.jsonl","utf8").trim().split("\n").map(JSON.parse);
const ids=rows.map(x=>x.num);
async function review(name,nums,n,s){
 const layers=await Promise.all(nums.map(async(j,i)=>({input:await sharp(b+"old/game"+rows[j].path).resize(s).toBuffer(),left:i%n*s,top:Math.floor(i/n)*s})));
 await sharp({create:{width:n*s,height:Math.ceil(nums.length/n)*s,channels:3,background:'#000'}}).composite(layers).jpeg({quality:93}).toFile(b+name+'.jpg')
}
(async()=>{
 await review("women",ids.filter(i=>['women','additional'].includes(rows[i].review)),8,119)
})().catch(e=>{console.error(e);process.exitCode=1})
