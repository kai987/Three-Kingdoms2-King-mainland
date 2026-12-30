const fs=require("node:fs"),sharp=require("sharp");
const d="docs/verification/map-519/",b="build/m519/";
const rows=fs.readFileSync(d+"baseline.jsonl","utf8").trim().split("\n").map(JSON.parse);
const ids=rows.map(x=>x.num);
async function review(name,nums,n,s){
 const layers=await Promise.all(nums.map(async(j,i)=>({input:await sharp(b+"old/game"+rows[j].path).resize(s).toBuffer(),left:i%n*s,top:Math.floor(i/n)*s})));
 await sharp({create:{width:n*s,height:Math.ceil(nums.length/n)*s,channels:3,background:'#000'}}).composite(layers).jpeg({quality:93}).toFile(b+name+'.jpg')
}
(async()=>{
 for (let i=0;i<ids.length;i+=150)await review("set"+i,ids.slice(i,i+150),15,68);
 await review("women",ids.filter(i=>['women','additional'].includes(rows[i].review)),8,119)
 await review("age",[17,23,86,91,265,377,494,521,543,548,627,629,652,737,823,941,1061,1071,1084,123],5,136)
})().catch(e=>{console.error(e);process.exitCode=1})
