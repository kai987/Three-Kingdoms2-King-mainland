// Offline only. Sample the published wide chart through the game's own inverse
// projection. A one-world-unit grid also serves the four-times detail crop.
'use strict';
const fs=require('node:fs'),path=require('node:path');
const read=name=>fs.readFileSync(path.join(__dirname,name));
const layers=['spring.webp','summer.webp','autumn.webp','winter.webp','land.png'];
const common=['campaign_crop.cjs','map-extent.js'];
const seasonal=layers.map(name=>'assets/map-wide-'+name);
const background='assets/map-wide.webp';

async function crop(page,filename){
 if(!await page.evaluate(()=>!!globalThis.GameMapExtent)){
  await page.addScriptTag({path:path.join(__dirname,'map-geography.js')});
  await page.addScriptTag({path:path.join(__dirname,'map-extent.js')});
 }
 const mask=filename.endsWith('.png'),scale=filename===background?4:1;
 const src='data:image/'+(mask?'png':'webp')+';base64,'+read(filename).toString('base64');
 return page.evaluate(async ({src,mask,scale})=>{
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
  canvas.width=W*scale;canvas.height=H*scale;
  const output=ctx.createImageData(W*scale,H*scale),dest=output.data;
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
   for(let dy=0;dy<scale;dy++){
    const f=(dy+.5)/scale;
    let u=top[0]*(1-f)+bottom[0]*f,v=top[1]*(1-f)+bottom[1]*f;
    let p=(y*scale+dy)*W*scale*4;
    for(let x=1;x<=W;x++){
     const right=top[2*x]*(1-f)+bottom[2*x]*f,down=top[2*x+1]*(1-f)+bottom[2*x+1]*f;
     for(let dx=0;dx<scale;dx++,p+=4){
      const t=(dx+.5)/scale,a=u+(right-u)*t,b=v+(down-v)*t;
      if(a<0||a>=sw-1||b<0||b>=sh-1)throw Error('Crop extends outside the wide chart');
      const i=Math.floor(a),j=Math.floor(b),m=a-i,n=b-j,k=(j*sw+i)*4,l=k+sw*4;
      // Interpolate premultiplied colour to keep transparent coasts clean.
      const A=(1-m)*(1-n)*source[k+3],B=m*(1-n)*source[k+7],
            C=(1-m)*n*source[l+3],D=m*n*source[l+7],alpha=A+B+C+D;
      if(!alpha)continue;
      dest[p+3]=alpha;
      for(let ch=0;ch<3;ch++)dest[p+ch]=(A*source[k+ch]+B*source[k+4+ch]+C*source[l+ch]+D*source[l+4+ch])/alpha;
     }
     u=right;v=down;
    }
   }
   top=bottom;
  }
  ctx.putImageData(output,0,0);
  const webp=canvas.toDataURL(mask?'image/png':'image/webp',scale===1?.86:.94).split(',')[1];
  if(scale===1)return {webp};
  const thumb=document.createElement('canvas');
  thumb.width=W;thumb.height=H;
  const ink=thumb.getContext('2d');
  ink.imageSmoothingQuality='high';
  ink.drawImage(canvas,0,0,W,H);
  return {webp,preview:thumb.toDataURL('image/webp',.86).split(',')[1],
   pixels:[canvas.width,canvas.height],sourcePixels:[sw,sh],projection:'laea'};
 },{src,mask,scale});
}
module.exports={crop,common,background,seasonal};
