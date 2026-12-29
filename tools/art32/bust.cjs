// Find the top of each headdress on a light plate. Preserve the maximum
// available shoulder fabric below it. No padding, stretching or face rotation.
module.exports = function bust(p,width,height,cols,rows,seams,i){
 const W=width/cols, cx=Math.round((i%cols+.5)*W), j=Math.floor(i/cols)
 const start=seams[j]+2,end=seams[j+1]-2
 let crown=start
 for(;crown<start+.42*height/rows;crown++){
  let n=0
  for(let x=cx-Math.round(W*.34);x<cx+W*.34;x++)if(p[crown*width+x]<165)n++
  if(n>=3) break
 }
 const size=Math.min(Math.floor(W)-4,end-start,Math.round((end-crown)/.935))
 const top=Math.max(start,Math.min(end-size,crown-Math.round(size*.065)))
 return [cx-Math.round(size/2),top,size]
}
