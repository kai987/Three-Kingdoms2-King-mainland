// Contact sheets for review only. Use the game's displayed orientation.
const sharp=require('sharp'),fs=require('fs')
const {dir,docs,base,old,range}=require('./plan.cjs')
const {clusters,pairs,strong}=require('./choices.cjs')
const {kin}=require('../../docs/verification/art55/policy.json')
const {selected}=require('./results.cjs').collect()
const out=dir+'check/'
const cache=new Map()
async function tile(i,size,now){
 const src=now&&selected[i]?selected[i].source:i,key=src+'-'+size
 if(!cache.has(key)){
   const pic=sharp(typeof src==='string'?dir+'chips/'+src+'.webp':old(i))
   if(base[i].mirror)pic.flop()
   cache.set(key,await pic.resize(size).png().toBuffer())
 }
 return cache.get(key)
}
async function board(rows,name,cols,w){
 if(!rows.length)return
 const W=cols*(2*w+7),H=Math.ceil(rows.length/cols)*(w+19),layers=[]
 let labels=''
 for(const [k,[a,b,label]] of rows.entries()){
   const x=k%cols*(2*w+7),y=Math.floor(k/cols)*(w+19)
   for(const [j,[i,now]] of [a,b].entries()){
     layers.push({input:await tile(i,w,now),left:x+j*w,top:y})
   }
   labels+='<text x="'+(x+3)+'" y="'+(y+w+13)+'" font-size="12" fill="#e4d0a8">'+label+'</text>'
 }
 layers.push({input:Buffer.from('<svg width="'+W+'" height="'+H+'">'+labels+'</svg>'),top:0,left:0})
 await sharp({create:{width:W,height:H,channels:3,background:'#192120'}}).composite(layers).jpeg({quality:91,chromaSubsampling:'4:4:4'}).toFile(out+name+'.jpg')
}
async function main(){
 const batch=process.argv[2]
 const nums=Object.keys(strong).map(Number).filter(n=>!kin[n])
 const list=range.filter(i=>selected[i]&&(!batch||new RegExp(batch).test(selected[i].source)))
 for(let i=0;i<list.length;i+=40){
   await board(list.slice(i,i+40).map(j=>[[j,false],[j,true],j+'  '+selected[j].source]),'change'+i,4,134)
 }
 if(batch)return
 const used=nums.map(n=>{
  const [o,a,b]=pairs[n-1]
  return [[a,true],[b,true],'#'+o+'   '+a+' / '+b]
 })
 for(let k=0;k<used.length;k+=50)await board(used.slice(k,k+50),'pair'+k,5,106)
 if(fs.existsSync(docs+'audit.json')){
  const {review}=require('./report.cjs')
  const high=review.filter(t=>t.after>.885).sort((a,b)=>b.after-a.after)
  await board(high.map(t=>[[t.i,true],[t.j,true],t.original+' '+t.i+' / '+t.j]),'remaining',4,149)
 }
 if(fs.existsSync(dir+'near.json')){
  const near=JSON.parse(fs.readFileSync(dir+'near.json')).map(([i,j,s])=>[[i,true],[j,true],i+' / '+j+'    '+s])
  for(let i=0;i<near.length;i+=60)await board(near.slice(i,i+60),'near'+i,6,94)
 }
 console.log('Versions',list.length,'paired:',used.length)
}
main().catch(e=>{console.error(e);process.exitCode=1})
