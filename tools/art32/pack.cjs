// Pack from source plates. Use actual row boundaries and leave clothing visible.
const fs=require('node:fs'), sharp=require('sharp'), assert=require('node:assert/strict')
const {execFileSync}=require('node:child_process')
const dir='build/art32/'
const base='67972ff840e5d31b6e815f5a55954e839a031080'
const roster=JSON.parse(execFileSync('git',['show',base+':docs/verification/art31/portraits.json']))
const boxes={}, side=274
const bust=require('./bust.cjs')
const adjusted=require('./framing.json')
async function tiles(sheet,frames){
 const file=dir+'raw/'+sheet+'.png'
 const {data,info}=await sharp(file).removeAlpha().raw().toBuffer({resolveWithObject:true})
 for(const [key,i,...square] of frames){
  const [left,top,width]=adjusted[key]||square
  assert(!boxes[key],key)
  boxes[key]=[sheet,i,left,top,width,side]
  await sharp(data,{raw:info}).extract({left,top,width,height:width}).resize(side)
   .webp({quality:95,smartSubsample:true}).toFile(dir+'pack/'+key+'.webp')
 }
}
async function plate(sheet,cols,rows,ids){
 const {data,info:{width,height}}=await sharp(dir+'raw/'+sheet+'.png').greyscale().raw().toBuffer({resolveWithObject:true})
 const w=width/cols,h=height/rows,seams=[0],frames=[]
 // Actual horizontal row seams sometimes differ from ideal spacing by several pixels.
 for(let j=1;j<rows;j++){
  let best=-1,line
  for(let y=Math.round((j-.21)*h);y<(j+.21)*h;y++){
   let delta=0
   for(let x=0;x<width;x++)delta+=Math.abs(data[y*width+x]-data[(y-1)*width+x])
   if(delta>best){best=delta;line=y}
  }
  seams.push(line)
 }
 seams.push(height)
 for(let i=0;i<cols*rows;i++){
  const key=sheet+'-'+String(i+1).padStart(2,'0')
  if(ids || /^(faces[M-X]|bust)/.test(sheet)){
   if(ids&&!ids.has(i))continue
   frames.push([ids?ids.get(i):key,i,...bust(data,width,height,cols,rows,seams,i)])
   continue
  }
  const row=Math.floor(i/cols),start=seams[row]
  const size=Math.min(Math.round(w),seams[row+1]-start)-4
  const left=Math.round(Math.round(i%cols*w)+(w-size)/2)
  frames.push([key,i,left,start+2,size])
 }
 await tiles(sheet,frames)
}
async function run(){
 fs.mkdirSync(dir+'pack',{recursive:true})
 fs.writeFileSync(dir+'base.json',JSON.stringify(roster))
 const regional=new Map()
 for(const [path,key,,,sheet,i,x,y,size] of Object.values(roster)){
  if(!path.startsWith('frontier/bust/local-'))continue
  if(!regional.has(sheet))regional.set(sheet,[])
  regional.get(sheet).push([key,i,x,y,size])
 }
 for(const [sheet,frames] of regional){
  if(sheet==='ito2')await tiles(sheet,frames)
  else await plate(sheet,7,7,new Map(frames.map(([k,i])=>[i,k])))
 }
 for(const sheet of ['homefull','homefull2','homefull3','homefull4','homefull5'])await plate(sheet,5,4)
 for(const [ids,c,r] of [['ABDO',5,4],['VWXCEFT',4,3],['GHIJ',3,3],['KLU',3,2],['MNPQRS',5,5]]){
  for(const id of ids)await plate('faces'+id,c,r)
 }
 for(const [ids,n] of [['ABCDEF',6],['GIJK',5],['HLMNO',4]]){
  for(const id of ids)await plate('bust'+id,n,n)
 }
 for(const key of Object.keys(adjusted))assert(boxes[key])
 fs.writeFileSync(dir+'boxes.json',JSON.stringify(boxes))
 console.log(Object.keys(boxes).length+' candidate frames')
}
run().catch(e=>{console.error(e);process.exitCode=1})
