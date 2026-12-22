// Use the same painted pixels on both sides of the zoom transition.
// The seasonal masks continue to use the game's own inverse projection.
'use strict';
const fs=require('node:fs'),path=require('node:path');
const read=name=>fs.readFileSync(path.join(__dirname,name));
const layers=['spring.webp','summer.webp','autumn.webp','winter.webp','land.png'];
const common=['campaign_crop.cjs','map-extent.js'];
const seasonal=layers.map(name=>'assets/map-wide-'+name);
const background='assets/map-wide.webp';

// Assemble the regional overview from its native detail tiles. Projecting
// the lossy wide overview again can erase narrow channels at the edge.
async function regionalOverview(page){
 await page.evaluate(()=>{
  const c=document.createElement('canvas');
  c.width=5408;c.height=4096;
  globalThis.regionalInk=c.getContext('2d',{willReadFrequently:true});
 });
 const sourceTiles={};
 for(let y=0;y<4;y++)for(let x=0;x<4;x++){
  const file=`assets/map-detail/laea-${x}-${y}.webp`;
  const bytes=read(file);
  sourceTiles[file]=require('node:crypto').createHash('sha256').update(bytes).digest('hex');
  await page.evaluate(async({x,y,src})=>{
   const tile=new Image();
   tile.src=src;
   await tile.decode();
   if(tile.width!==2706||tile.height!==2050)throw Error('Unexpected Lambert detail size');
   const ctx=globalThis.regionalInk;
   // Exclude the one-pixel overlap. Each sample averages a 2x2 cell.
   ctx.drawImage(tile,1,1,2704,2048,x*1352,y*1024,1352,1024);
  },{x,y,src:'data:image/webp;base64,'+bytes.toString('base64')});
 }
 return page.evaluate(sourceTiles=>{
  const canvas=globalThis.regionalInk.canvas;
  delete globalThis.regionalInk;
  const thumb=document.createElement('canvas');
  thumb.width=1352;thumb.height=1024;
  const ink=thumb.getContext('2d');
  ink.imageSmoothingQuality='high';
  ink.drawImage(canvas,0,0,thumb.width,thumb.height);
  return {webp:canvas.toDataURL('image/webp',.94).split(',')[1],
   preview:thumb.toDataURL('image/webp',.86).split(',')[1],
   pixels:[canvas.width,canvas.height],sourcePixels:[10816,8192],sourceTiles,projection:'laea'};
 },sourceTiles);
}

async function crop(page,filename){
 if(filename===background)return regionalOverview(page);
 if(!await page.evaluate(()=>!!globalThis.GameMapExtent)){
  await page.addScriptTag({path:path.join(__dirname,'map-geography.js')});
  await page.addScriptTag({path:path.join(__dirname,'map-extent.js')});
 }
 const mask=filename.endsWith('.png');
 const src='data:image/'+(mask?'png':'webp')+';base64,'+read(filename).toString('base64');
 return page.evaluate(async ({src,mask})=>{
  const image=new Image();
  image.src=src;
  await image.decode();
  const {width,height,fromBase}=GameMapExtent;
  const sw=image.naturalWidth,sh=image.naturalHeight,W=1352,H=1024;
  if(sw*height!==sh*width)throw Error('Wide chart aspect ratio changed');
  const canvas=document.createElement('canvas'),ctx=canvas.getContext('2d',{willReadFrequently:true});
  canvas.width=sw;canvas.height=sh;
  ctx.drawImage(image,0,0);
  const source=ctx.getImageData(0,0,sw,sh).data;
  canvas.width=W;canvas.height=H;
  const output=ctx.createImageData(W,H),dest=output.data;
  const line=y=>{
   const values=new Float64Array((W+1)*2);
   for(let x=0;x<=W;x++){
    const [u,v]=fromBase([x,y]);
    values[2*x]=u*sw/width-.5;
    values[2*x+1]=v*sh/height-.5;
   }
   return values;
  };
  let top=line(0);
  for(let y=0;y<H;y++){
   const bottom=line(y+1);
   const f=.5;
   let u=top[0]*(1-f)+bottom[0]*f,v=top[1]*(1-f)+bottom[1]*f;
   let p=y*W*4;
   for(let x=1;x<=W;x++,p+=4){
    const right=top[2*x]*(1-f)+bottom[2*x]*f,down=top[2*x+1]*(1-f)+bottom[2*x+1]*f;
    const a=(u+right)*.5,b=(v+down)*.5;
    u=right;v=down;
    if(a<0||a>=sw-1||b<0||b>=sh-1)throw Error('Crop extends outside the wide chart');
    const i=Math.floor(a),j=Math.floor(b),m=a-i,n=b-j,k=(j*sw+i)*4,l=k+sw*4;
    // Interpolate premultiplied colour to keep transparent coasts clean.
    const A=(1-m)*(1-n)*source[k+3],B=m*(1-n)*source[k+7],
          C=(1-m)*n*source[l+3],D=m*n*source[l+7],alpha=A+B+C+D;
    if(!alpha)continue;
    dest[p+3]=alpha;
    for(let ch=0;ch<3;ch++)dest[p+ch]=(A*source[k+ch]+B*source[k+4+ch]+C*source[l+ch]+D*source[l+4+ch])/alpha;
   }
   top=bottom;
  }
  ctx.putImageData(output,0,0);
  return {webp:canvas.toDataURL(mask?'image/png':'image/webp',.86).split(',')[1]};
 },{src,mask});
}
module.exports={crop,common,background,seasonal};
