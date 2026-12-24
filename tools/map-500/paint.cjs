// A GIS renderer, in world pixels. No tiled or reflected samples of the land art.
const fs=require('node:fs'), sharp=require('sharp'), assert=require('node:assert/strict');
const root='build/m500/', out=root+'site/', art='art/map-500/', assets='game/assets/';
const W=1536,H=1024,N=W*H;
const clamp=x=>Math.max(0,Math.min(1,x)), blend=(a,b,v)=>a+(b-a)*v;
function smooth(q){q=clamp(q);return q*q*(3-2*q)}
function hash(i,j) {
 let n=Math.imul(i,172753)^Math.imul(j,111391);
 n=Math.imul(n^n>>>16,0x45d9f3b);n=Math.imul(n^n>>>16,0x45d9f3b);
 return ((n^n>>>16)>>>0)/4294967296;
}
function noise(x,y){
 const i=Math.floor(x),j=Math.floor(y),u=smooth(x-i),v=smooth(y-j);
 return blend(blend(hash(i,j),hash(i+1,j),u),blend(hash(i,j+1),hash(i+1,j+1),u),v)-.5;
}
async function texture(key){
 const {data,info}=await sharp(art+key+'.png').removeAlpha().raw().toBuffer({resolveWithObject:true});
 assert.deepEqual([info.width,info.height,info.channels],[W,H,3]);return data;
}
// Reconstruct the original view using tile interiors, never their 1 px bleed.
async function previous({name,origin:[x,y]}){
 const panels=[];
 for(let i=Math.floor(x/156);i<Math.ceil((x+96)/156);i++)
 for(let j=Math.floor(y/150);j<Math.ceil((y+64)/150);j++){
  const a=(156*i-x)*16,b=(150*j-y)*16,left=Math.max(0,a),top=Math.max(0,b);
  const input=await sharp(assets+'map-426/eqc-'+i+'-'+j+'.webp').extract({
    left:1+left-a,top:1+top-b,width:Math.min(W,a+2496)-left,height:Math.min(H,b+2400)-top
  }).png().toBuffer();
  panels.push({input,left,top});
 }
 await sharp({create:{width:W,height:H,channels:3,background:'#120810'}})
   .composite(panels).webp({quality:96}).toFile(out+name+'-426.webp');
}

// Build a switchable road layer at native density. Dappled tree shade
// extends over the verge. Keep the crown broken, with no raised outline.
async function verge(key,material,sdf){
 const bytes=fs.readFileSync(root+key+'.roads');
 const field=new Float32Array(bytes.buffer,bytes.byteOffset,N);
 const rgba=Buffer.alloc(4*N);
 for(let i=0;i<N;i++){
  const x=i%W,y=Math.floor(i/W),d=field[i];
  if(d>=17||sdf[i]>0)continue;
  const n=noise(x/6,y/5),b=noise(x/20,y/17),c=noise(x/2,y/2),fleck=hash(x,y)-.5;
  const local=material[3*i+1];
  const shadow=clamp((134-local)/95);
  const radius=2.38+.85*n+.55*b+.36*c;
  const dirt=smooth((radius+.98-d)/1.65);
  const edge=smooth((11+6*n+4*c+2*b+fleck*3-d)/7);
  const bright=27*b+16*n+13*c+25*fleck;
  const shade=shadow*(.16+.15*smooth(d/8));
  const strip=clamp(1-Math.abs(d-radius-1)/1.7);
  for(let k=0;k<3;k++){
   const earth=[229,191,132][k]*(1-shade)+bright;
   const low=[137,129,64][k]*(1-shade)+bright*1.65-22*strip;
   rgba[4*i+k]=Math.round(255*clamp(blend(low,earth,dirt)/255));
  }
  rgba[4*i+3]=Math.round(255*clamp(Math.max(.94*dirt,edge*(.56+.24*shadow+.2*c))));
 }
 await sharp(rgba,{raw:{width:W,height:H,channels:4}}).png().toFile(out+key+'-roads.png');
}
async function paint(key,water) {
 const land=await texture(key),atlas=JSON.parse(fs.readFileSync(root+key+'.json'));
 const result=Buffer.alloc(3*N);
 const bytes=fs.readFileSync(root+key+'.bin');
 const sdf=new Float32Array(bytes.buffer,bytes.byteOffset,N),height=new Float32Array(bytes.buffer,bytes.byteOffset+4*N,N);
 const pools=new Float32Array(bytes.buffer,bytes.byteOffset+8*N,N);
 const north=key==='mobei',south=key==='ganges';
 const sand=north?[206,165,98]:south?[216,185,126]:[185,154,104];
 const deep=north?[17,29,28]:south?[21,34,31]:[4,20,34];
 // Signed shoreline: form a shadowed cut face where the near bank drops
 // southward, grassy shelves and fine sand on low, shallower floodplains.
 for(let y=0;y<H;y++)for(let x=0;x<W;x++){
  const i=y*W+x,d=sdf[i],q=3*i;
  const grain=(hash(x,y)-.5),v=noise(x/44,y/40),a=noise(x/12,y/8),b=noise(x/3,y/2);
  const dx=Math.min(6,W-1-x,x),dy=Math.min(6,H-1-y,y)*W;
  const gx=sdf[i+dx]-sdf[i-dx],gy=sdf[i+dy]-sdf[i-dy];
  const slope=smooth(Math.hypot(height[i+dx]-height[i-dx],height[i+dy]-height[i-dy])/85);
  const top=clamp(gy/12), sun=clamp((-gx-gy)/15);
  const light=(height[i+dx]+height[i+dy]-height[i-dx]-height[i-dy]);
  const cliff=clamp(.08+.58*top+slope*.55+.52*v+a*.55);
  const shelf=clamp(south?.72+a*.5+v:.45+v+a*.8);
  const edge=2.6+cliff*7+shelf*6+b*2+a*4;
  const shoal=smooth(1-d/(11+shelf*12+v*8));
  const fringe=smooth((d+edge+1.8)/4);
  const foam=smooth(1-Math.abs(d-1.25-a+b)/1.8)*(.56+grain*.42+b*.38);
  const ripple=noise(x/16,y/1.8)*9+noise(x/55,y/6)*6;
  const tint=(Math.tanh(light/110)*10+grain*4+v*4);
  const dark=(.7+cliff*.23)*smooth((d+edge*.55+2)/3.2);
  const glint=clamp(.39+sun*.48+v*.43+b*.3);
  const under=clamp((edge+d)/edge);
  const bankLight=44*a+65*b+grain*48+34*v+(1-under)*34;
  const waterIndex=q;
  for(let c=0;c<3;c++){
   let rgb=land[q+c]+tint;
   const bank=sand[c]*(1-dark*.70+sun*.19)+bankLight;
   rgb=blend(rgb,bank,fringe*(.8+grain*.2));
   if(d>-.8){
    const deepTone=water[waterIndex+c]*1.11+deep[c];
    const shallow=(c===0?100:c===1?151:148)+(south&&c===0?22:0);
    let blue=blend(deepTone,shallow,shoal*glint*.77)+ripple+v*13+a*7;
    blue-=top*shoal*35+cliff*smooth(1-d/5)*24;
    blue+=foam*(c===0?129:114);
    rgb=blend(rgb,blue,smooth((d+.8)/1.55));
   }
   rgb=blend(rgb,land[q+c]*.93+6,pools[i]*(.84+.10*a));
   result[q+c]=Math.round(clamp(rgb/255)*255);
  }
 }
 const material=await require('./register.cjs')(await texture(key+'-banks'),result,sdf,W,H);
 await sharp(material,{raw:{width:W,height:H,channels:3}}).webp({quality:97,effort:5}).toFile(out+key+'.webp');
 await sharp(result,{raw:{width:W,height:H,channels:3}}).png().toFile(root+key+'-guide.png');
 await verge(key,material,sdf);
 await previous(atlas);
 // Transfer a hydro mask to the client for correctly clipping roads and vessels.
 const mask=Buffer.alloc(N/8);
 for(let i=0;i<N;i++)if(sdf[i]>0)mask[i>>3]|=1<<(i&7);
 await require('./fit.cjs')(atlas,mask);
 fs.writeFileSync(out+key+'.json',JSON.stringify(atlas)+'\n');
 fs.writeFileSync(out+key+'.mask',mask);
}
(async()=>{
 const water=await texture('water');
 for(const key of ['jiangling','mobei','ganges'])await paint(key,water);
 for(const f of ['index.html','map.js','map.css'])fs.copyFileSync(__dirname+'/'+f,out+f);
 for(const file of ['map-426/normal.webp','map-426/large.webp','map-river-boat.webp','court-inscription.woff','court-inscription-text.woff2'])
  fs.copyFileSync(assets+file,out+file.split('/').pop());
})().catch(e=>{console.error(e);process.exit(1)});
