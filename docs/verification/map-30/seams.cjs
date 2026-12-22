const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const assert=require('node:assert/strict'),fs=require('node:fs');
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const page=await browser.newPage();
  const rows=[];
  for(const [key,n] of [['eqc',6],['laea',4]]){
   const edges=new Map();
   for(let j=0;j<n;j++)for(let i=0;i<n;i++){
    const id=key+'-'+i+'-'+j;
    const bytes=fs.readFileSync('game/assets/map-detail/'+id+'.webp');
    const sample=await page.evaluate(async src=>{
     const image=new Image();image.src=src;await image.decode();
     const canvas=document.createElement('canvas'),ctx=canvas.getContext('2d',{willReadFrequently:true});
     const w=canvas.width=image.width,h=canvas.height=image.height;
     ctx.drawImage(image,0,0);
     const edge=(x,y,a,b)=>Array.from(ctx.getImageData(x,y,a,b).data);
     return {left:edge(0,0,2,h),right:edge(w-2,0,2,h),top:edge(0,0,w,2),bottom:edge(0,h-2,w,2)};
    },'data:image/webp;base64,'+bytes.toString('base64'));
    function compare(neighbour,a,b){
     assert.equal(a.length,b.length);
     let sum=0;
     for(let p=0;p<a.length;p++){
      if(p%4===3){assert.equal(a[p],255);assert.equal(b[p],255)}
      else sum+=Math.abs(a[p]-b[p]);
     }
     rows.push([neighbour,id,sum,a.length*3/4]);
    }
    const west=key+'-'+(i-1)+'-'+j,north=key+'-'+i+'-'+(j-1);
    if(i)compare(west,edges.get(west).right,sample.left);
    if(j)compare(north,edges.get(north).bottom,sample.top);
    edges.set(id,{right:sample.right,bottom:sample.bottom});
   }
  }
  assert.equal(rows.length,84);
  fs.writeFileSync('build/m30/seams.json',JSON.stringify(rows,null,1)+'\n');
  console.log(rows.length,'opaque shared edges. Maximum mean channel difference',Math.max(...rows.map(r=>r[2]/r[3])));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
