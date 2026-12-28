// Layout guides only. Empty space is for the painter to restore headdresses and settings.
const fs=require('fs'),sharp=require('sharp'),crypto=require('crypto')
const d='docs/verification/art37/',b='build/art37/'
const read=k=>JSON.parse(fs.readFileSync(d+k+'.json'))
const base=read('base'),pages=read('first')
if(fs.existsSync(d+'retakes.json'))Object.assign(pages,read('retakes'))
async function run(){
 fs.mkdirSync(b+'ref',{recursive:true})
 for(const key of process.argv.length>2?process.argv.slice(2):Object.keys(pages)){
  const {grid:g,ids}=pages[key],s=Math.floor(1254/g),layers=[]
  for(const [j,id] of ids.entries()){
   const r=base[id],prev=pages[key].source?.[j]
   const data=prev ? fs.readFileSync(b+'chips/'+prev+'.webp') :
    require('node:child_process').execFileSync('git',['show','24f7a1bdc18b4fa65e2ce7fc0e1d053da56f791c:game/'+r.path],{maxBuffer:8388608})
   if(!prev&&crypto.createHash('sha256').update(data).digest('hex')!==r.sha)throw Error(String(id))
   const pilot=key==='a036'||key.startsWith('a')&&+key.slice(1)<=11
   const edge=pilot&&r.edge==='完整'
   const w=prev?Math.round(.71*s):Math.round(s*(edge?1:!pilot?(r.edge==='完整'?.88:Math.max(.58,Math.min(.68,.31/(r.chin-r.eye)))):Math.max(.61,Math.min(.77,.36/(r.chin-r.eye)))))
   const x=Math.floor((s-w)/2),y=prev?Math.round(s*.20):edge?0:Math.max(0,Math.min(s-w,Math.round(s*(pilot?.70:.715)-r.chin*w)))
   layers.push({input:await sharp(data).resize(w).png().toBuffer(),left:j%g*s+x,top:Math.floor(j/g)*s+y})
  }
  await sharp({create:{width:s*g,height:s*g,channels:3,background:'#516464'}}).composite(layers).png().toFile(b+'ref/'+key+'.png')
 }
}
run().catch(e=>{console.error(e);process.exitCode=1})
