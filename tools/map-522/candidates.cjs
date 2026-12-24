const sharp=require('sharp'),fs=require('fs');
const b='build/m522/',ps=JSON.parse(fs.readFileSync('docs/verification/map-521/review.json')).people,old=fs.readFileSync('docs/verification/map-520/selection.jsonl','utf8').trim().split('\n').map(JSON.parse);
const cand=ps.filter(r=>r.action==='对照候选').sort((a,b)=>a.order-b.order);
async function thumb(i,w){
 const [x,y,s,m]=old[i].frame, n=ps[i].side;
 return sharp(b+'old/game'+ps[i].path).extract({left:Math.round((x-.4*s)*n/1000),top:Math.round((y-.5*s)*n/1000),width:Math.round(.8*s*n/1000),height:Math.round(s*n/1000)}).flop(!!m).resize(w,w*1.25).png().toBuffer()
}
(async()=>{
for(let t=0;t<3;t++){
 const w=84,group=cand.slice(t*26,t*26+26),layers=[];
 for(const [ix,r] of group.entries()){
 const dx=ix%2*550,dy=Math.floor(ix/2)*112;
 let ids=[r.n,...r.near.map(x=>x[0]).slice(0,5)];
 layers.push({input:Buffer.from('<svg width="44" height="105"><text x="2" y="58" font-size="15" fill="#ffeaaa">'+r.n+'</text></svg>'),left:dx,top:dy});
 for(let j=0;j<ids.length;j++)layers.push({input:await thumb(ids[j],w),left:dx+40+j*w+(j?4:0),top:dy});
 }
 await sharp({create:{width:1100,height:13*112,channels:3,background:'#162a29'}}).composite(layers).jpeg({quality:94}).toFile(b+'pick'+t+'.jpg');
}
})();
