// Review files only. Never used as production art.
const sharp=require('sharp'),fs=require('node:fs')
const b='build/art37/'
const rows=require('../../docs/verification/art37/base.json')
const best=JSON.parse(fs.readFileSync(b+'best.json'))
const angles=k=>best[k].gap/best[k].side
const ids=Object.keys(best)
const check=ids.filter(i=>angles(i)>.12||angles(i)<.03||best[i].match<.75||best[i].eye<.36||best[i].eye>.62||best[i].chin>.84||best[i].span>.31)
async function sheet(keys,n,w,file,compare=false){
 const s=w+3,l=[]
 for(const [j,k] of keys.entries()){
  const t=best[k],index=j*(compare?2:1)
  for(const rev of compare?[0,1]:[1]){
   const src=rev?b+'chips/'+t.source+'.webp':b+'old/'+k
   const x=(index+rev-1+(compare?1:0))%n*s,y=Math.floor(index/n)*(s+16)
   l.push({input:await sharp(src).resize(w).png().toBuffer(),left:x,top:y})
   const label=rev?k+' '+t.source:k
   l.push({input:Buffer.from('<svg width="'+w+'" height="16"><text font-size="12" x="1" y="12" fill="white">'+label+'</text></svg>'),left:x,top:y+w})
  }
 }
 if(l.length)await sharp({create:{width:n*s,height:Math.ceil(keys.length*(compare?2:1)/n)*(s+16),channels:3,background:'#153534'}}).composite(l).jpeg({quality:92}).toFile(b+'peek/'+file+'.jpg')
}
async function main(){
 fs.mkdirSync(b+'peek',{recursive:true})
 for(let j=0;j<check.length;j+=72)await sheet(check.slice(j,j+72),8,139,'flags'+j)
 const groups=new Map()
 for(const i in rows){const k=rows[i].key;if(!groups.has(k))groups.set(k,[]);groups.get(k).push(i)}
 const alts=[...groups.values()].filter(g=>g.length>1).flat().filter(i=>best[i])
 for(let j=0;j<alts.length;j+=35)await sheet(alts.slice(j,j+35),10,128,'same'+j,true)
 console.log('flags',check.length,'alternates',alts.length)
}
main().catch(e=>{console.error(e);process.exitCode=1})
