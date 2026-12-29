const fs=require('fs'),sharp=require('sharp')
const {b,rows,get}=require('./plan.cjs')
const {selected,trials}=get(b+'selection')
async function show(tag,spec,width=160,cols=4,lines=5){
 const span=width*2+8
 for(let s=0;s<spec.length;s+=cols*lines){
  const layers=[]
  const part=spec.slice(s,s+cols*lines)
  for(const [j,[a,c,label]] of part.entries()){
   const left=j%cols*span,top=Math.floor(j/cols)*(width+20)
   for(const [i,file] of [a,c].entries()){
    const input=await sharp(b+file+'.webp').resize(width).png().toBuffer()
    layers.push({left:left+i*width,top,input})
   }
   const input=Buffer.from('<svg width="'+span+'" height="20"><text y="13" font-family="monospace" font-size="12" fill="#d3e7dd">'+label+'</text></svg>')
   layers.push({left,top:top+width,input})
  }
  await sharp({create:{width:cols*span,height:(width+20)*Math.ceil(part.length/cols),channels:3,background:'#1e2c27'}}).composite(layers).jpeg({quality:93}).toFile(b+'review/'+tag+Math.floor(s/(cols*lines))+'.jpg')
 }
}
async function main(){
 const ids=Object.keys(selected)
 const pair=i=>['old/'+i,'chips/'+selected[i],selected[i]+' '+i]
 const pairs=get(b+'pairs').map(([s,i,j])=>['chips/'+selected[i],'chips/'+selected[j],s+' '+selected[i]+' '+selected[j]])
 await show('pairs',pairs)
 const risk=k=>{const t=trials[selected[k]];return (1-t.match)*100+Math.max(t.drift.eyes,t.drift.chin)+Math.max(t.drift.x,t.drift.y)}
 await show('risk',ids.slice().sort((a,c)=>risk(c)-risk(a)).slice(0,40).map(pair))
 await show('home',ids.filter(i=>rows[i].pool==='home').map(pair))
 await show('large',ids.filter((i,n)=>n%141===0).map(pair),274,2,3)
 await show('small',ids.map(i=>[...pair(i).slice(0,2),selected[i]]),40,14,18)
 console.log(ids.length,pairs.length)
}
main().catch(e=>{console.error(e);process.exitCode=1})
