// Measure row seams, then frame each head independently. The original plates stay untouched.
const sharp=require('sharp')
module.exports=async function frames(path,cols,rows){
 const {data:p,info:{width:w,height:h}}=await sharp(path).greyscale().raw().toBuffer({resolveWithObject:true})
 const W=w/cols,H=h/rows
 const breaks=[0]
 for(let i=1;i<rows;i++){
  let best=-1,j
  for(let y=Math.round((i-.21)*H);y<(i+.21)*H;y++){
   let energy=0
   for(let x=0;x<w;x++)energy+=Math.abs(p[y*w+x]-p[(y-1)*w+x])
   if(energy>best){j=y;best=energy}
  }
  breaks.push(j)
 }
 breaks.push(h)
 return function frame(i){
  const row=Math.floor(i/cols),cx=Math.round((i%cols+.5)*W)
  const min=breaks[row]+2,max=breaks[row+1]-2
  let first=min
  for(;first<min+.45*H;first++){
   let count=0
   for(let x=cx-Math.round(W*.34);x<cx+W*.34;x++)if(p[first*w+x]<155)count++
   if(count>=3)break
  }
  const top=Math.max(min,first-Math.ceil(H*.026))
  const side=Math.min(Math.floor(W)-5,Math.round(H*.78),max-top)
  return {top,left:cx-Math.round(side/2),width:side,height:side}
 }
}
