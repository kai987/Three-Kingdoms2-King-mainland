// Paired fixed 32px blocks, grouped by the baseline's detail, with the
// same coordinates on both sides. Exclude the overlap on each edge.
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const base=process.argv[2]||'build/m36/base';
const median=a=>a.slice().sort((a,b)=>a-b)[Math.floor(a.length/2)];
const avg=a=>a.reduce((s,v)=>s+v,0)/a.length;
const round=v=>+v.toFixed(3);
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const page=await browser.newPage();
  const rows=[];
  for(const name of fs.readdirSync('game/assets/map-detail').filter(f=>f.endsWith('.webp')).sort()){
   const input=[base,'game'].map(root=>'data:image/webp;base64,'+fs.readFileSync(root+'/assets/map-detail/'+name,'base64'));
   const pair=await page.evaluate(async input=>Promise.all(input.map(async src=>{
    const im=new Image();im.src=src;await im.decode();
    const c=document.createElement('canvas'),w=c.width=im.width,h=c.height=im.height;
    const ctx=c.getContext('2d');ctx.drawImage(im,0,0);
    const px=ctx.getImageData(0,0,w,h).data,L=new Float32Array(w*h);
    let sum=0;
    for(let p=0,k=0;p<L.length;p++,k+=4){
     if(px[k+3]!==255)throw Error('Transparent terrain');
     sum+=L[p]=.299*px[k]+.587*px[k+1]+.114*px[k+2];
    }
    const edges=[];
    for(let y=1;y+32<h;y+=32)for(let x=1;x+32<w;x+=32){
     let d=0;
     for(let j=y;j<y+32;j++)for(let p=j*w+x;p<j*w+x+32;p++)
       d+=Math.abs(L[p-1]-L[p+1])+Math.abs(L[p-w]-L[p+w]);
     edges.push(d/2048);
    }
    return {l:sum/(w*h),edges};
   })),input);
   const [a,b]=pair;
   assert.equal(a.edges.length,b.edges.length);
   const q=a.edges.slice().sort((a,b)=>a-b)[Math.floor(a.edges.length/4)];
   const weak=pair.map(o=>round(avg(o.edges.filter((_,i)=>a.edges[i]<=q))));
   const regular=pair.map(o=>round(avg(o.edges.filter((_,i)=>a.edges[i]>q))));
   rows.push({name,blocks:a.edges.length,weak,regular,mean:pair.map(o=>round(o.l))});
  }
  assert.equal(rows.length,52);
  for(const projection of ['eqc','laea']){
   const group=rows.filter(r=>r.name.startsWith(projection));
   const gain=key=>[0,1].map(i=>median(group.map(r=>r[key][i])));
   const bias=round(avg(group.map(r=>Math.abs(r.mean[0]-r.mean[1]))));
   const weak=gain('weak'),regular=gain('regular');
   console.error({projection,weak,regular,bias,improved:group.filter(r=>r.weak[1]>r.weak[0]).length});
   assert(bias<4&&weak[1]>weak[0]);
  }
  console.log(JSON.stringify(rows,null,1));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
