const fs=require('node:fs'),sharp=require('sharp'),crypto=require('node:crypto');
const d='docs/verification/map-524/', b='build/m524/';
const roster=fs.readFileSync('docs/verification/map-523/people.jsonl','utf8').trim().split('\n').map(JSON.parse);
const sets=JSON.parse(fs.readFileSync(d+'sets.json'));
(async()=>{for(const [key,ids] of Object.entries(sets)){
  const full={sun_even:'sun2fix',sun_late_even:'sunlatefix'}[key];
  if(full){
    fs.copyFileSync(b+'raw/'+full+'.png',b+'ref/'+key+'.png');
    continue;
  }
  const parent={cao2:'cao',liu2:'liu',sun2:'sun',sunlate:'sun',hao2:'hao',yuan2:'yuan',sun2fix:'sun2',sunlatefix:'sunlate'}[key];
  if(parent||key==='sima'||key==='liu_yin'){
    const src=parent?b+'raw/'+parent+'.png':b+'old/game'+roster[ids[0]].path;
    await sharp(src).resize(700).jpeg({quality:97,chromaSubsampling:'4:4:4'}).toFile(b+'ref/'+key+'.jpg');
    continue;
  }
  const n=Math.sqrt(ids.length),size=n===1?700:n===2?424:318;
  const layers=await Promise.all(ids.map(async (i,k)=>{
    const r=roster[i],source=fs.readFileSync('build/m524/old/game'+r.path);
    if(crypto.createHash('sha256').update(source).digest('hex')!==r.hashes.at(-1))throw Error(r.name);
    return {input:await sharp(source).resize(size,size).png().toBuffer(),left:k%n*size,top:Math.floor(k/n)*size};
  }));
  await sharp({create:{width:n*size,height:n*size,channels:3,background:'#000'}}).composite(layers).jpeg({quality:97,chromaSubsampling:'4:4:4'}).toFile(b+'ref/'+key+'.jpg');
}})().catch(e=>{console.error(e);process.exitCode=1});
