#!/usr/bin/env node
'use strict';
// Offline art build. The campaign and realm grid never read colours back from this painting.
const fs = require('node:fs');
const path = require('node:path');
const {createHash} = require('node:crypto');
const {chromium} = require('../tools/browser-tests/node_modules/playwright');
const root = __dirname;
const read = name => fs.readFileSync(path.join(root, name));
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const ground = 'map-source/regional-land.png', water = 'map-source/hydrology-ground.png';
const bitmap = 'assets/map-regions.webp', receipt = 'map-source/regional-render.json';
const heights = 'map-source/regional-metres.zlib';
const inputs = ['render_regional_map.cjs', ground, water, 'map-relief.js', heights,
                'build_regional_relief.py','map-source/elevation-tiles.sha256','config/water-corrections.json'];
require('./map-relief.js');

// Keep the same two-pixel world grid as the realm layer. Recover rivers from
// the clean water raster under bridges and castles, never from road colours.
async function paint({grid, land, hydro, levels}) {
  const {width:w, height:h, step} = grid;
  const W = w*step, H = h*step, scale = 2;
  const canvas = document.createElement('canvas');
  canvas.width = W*scale;
  canvas.height = H*scale;
  const ctx = canvas.getContext('2d', {willReadFrequently:true});
  async function texture(src) {
    const image = new Image();
    image.src = src;
    await image.decode();
    return image;
  }
  const atlas = await texture(land), streams = await texture(hydro);
  if (step!==2 || W!==1352 || H!==1024 || streams.naturalWidth!==W || streams.naturalHeight!==H
      || atlas.naturalWidth!==1448 || atlas.naturalHeight!==1086) throw Error('Unexpected regional source dimensions');
  ctx.drawImage(streams,0,0);
  const pixels = ctx.getImageData(0,0,W,H).data;
  const ocean = new Uint8Array(w*h), river = new Uint8Array(w*h);
  let n=0;
  for (const ch of atob(grid.runs)) {
    const run=ch.charCodeAt(0);
    for (let i=0;i<=(run&63);i++,n++) {
      const p=4*step*(Math.floor(n/w)*W+n%w);
      ocean[n]=Number(run<64);
      river[n]=Number(!ocean[n] && ((pixels[p]===0 && pixels[p+1]===42 && pixels[p+2]===248) ||
                          (pixels[p]===33 && pixels[p+1]===69 && pixels[p+2]===255)));
    }
  }
  if (n!==ocean.length) throw Error('Incomplete world grid');
  // Signed distance at cell centres. Interpolation softens the two-pixel
  // stair steps without moving any land/sea or river sample across the bank.
  function field(mask) {
    const d = new Float32Array(n).fill(1000);
    for(const sign of [1,-1]) {
      for(let i=sign===1?0:n-1;i>=0&&i<n;i+=sign) {
        const x=i%w, prev=i-w*sign;
        function edge(j,length) {
          if(j>=0 && j<n)
            d[i]=Math.min(d[i],mask[j]===mask[i]?d[j]+length:length/2);
        }
        edge(prev,2);
        if (x>0) edge(prev-1,Math.SQRT2*2);
        if (x<w-1) edge(prev+1,Math.SQRT2*2);
        if (sign===1?x>0:x<w-1) edge(i-sign,2);
      }
    }
    for(let i=0;i<n;i++) if(!mask[i]) d[i]*=-1;
    // Soften only the bank, keeping even a one-cell tributary on its
    // original side. Deep-water distances drive the shelf colouring.
    const smooth=d.slice();
    for(let i=w+1;i<n-w-1;i++) {
      if(Math.abs(d[i])>4 || !(i%w) || i%w===w-1) continue;
      const mean=(4*d[i]+2*(d[i-w]+d[i+w]+d[i-1]+d[i+1])+
                  d[i-w-1]+d[i-w+1]+d[i+w-1]+d[i+w+1])/16;
      // Preserve tiny islands, spits and single-cell bars against chroma
      // bleed from the water on three or four sides of the same cell.
      const sides=mask[i-w]+mask[i+w]+mask[i-1]+mask[i+1];
      smooth[i]=mask[i]?Math.max(sides<=1?1.47:.94,mean):Math.min(sides>=3?-1.62:sides===2?-1.06:-.88,mean);
    }
    return smooth;
  }
  const coast=field(ocean), channels=field(river);
  const mix=(a,b,t)=>a+(b-a)*t;
  const clamp=x=>Math.max(0,Math.min(1,x));
  function sample(data,x,y) {
    const u=Math.max(0,Math.min(w-1,x/step-.5)), v=Math.max(0,Math.min(h-1,y/step-.5));
    const a=Math.floor(u), b=Math.floor(v), i=a+w*b;
    const dx=Number(a<w-1), dy=b<h-1?w:0;
    return mix(mix(data[i],data[i+dx],u-a),mix(data[i+dy],data[i+dy+dx],u-a),v-b);
  }
  // Deterministic paper grain, broad washes and wind ripples. No game RNG.
  function grain(x,y) {
    let h=Math.imul(x,374761393)+Math.imul(y,668265263);
    h=Math.imul(h^(h>>>13),1274126177);
    return ((h^(h>>>16))>>>0)/4294967296-.5;
  }
  function noise(x,y) {
    const i=Math.floor(x), j=Math.floor(y);
    return mix(mix(grain(i,j),grain(i+1,j),x-i),mix(grain(i,j+1),grain(i+1,j+1),x-i),y-j);
  }
  ctx.scale(scale,scale);
  ctx.drawImage(atlas,0,0,W,H);
  // The painting supplies brushwork only. Sample meadow, lowland fields,
  // rock and woodland separately, so an arbitrary painted ridge cannot
  // cross a real valley. Broad forms and lighting come from the DEM.
  const terrain=ctx.getImageData(0,0,canvas.width,canvas.height).data;
  const metres=new Uint16Array(Uint8Array.from(atob(levels),ch=>ch.charCodeAt(0)).buffer);
  if(metres.length!==W*H)throw Error('Incomplete elevation grid');
  function height(x,y) {
    const a=Math.max(0,Math.min(W-2,Math.floor(x))),b=Math.max(0,Math.min(H-2,Math.floor(y)));
    const p=b*W+a,u=clamp(x-a),v=clamp(y-b);
    return mix(mix(metres[p],metres[p+1],u),mix(metres[p+W],metres[p+W+1],u),v);
  }
  function mirror(t,size) {
    return size-Math.abs(size-((t%(size*2)+size*2)%(size*2)));
  }
  function brush(x,y,left,top,across,down) {
    return 4*(Math.floor((top+mirror(y,down))*scale)*canvas.width+Math.floor((left+mirror(x,across))*scale));
  }
  // Soft regional limits guide pigments, not ridge positions. Use the relief
  // range rather than absolute altitude so high basins can remain level.
  function oval(x,y,cx,cy,rx,ry) {
    return clamp((1-((x-cx)/rx)**2-((y-cy)/ry)**2)*1.6);
  }
  function landform(x,y,k,speckle,fine) {
    const z=height(x,y);
    const broken=noise(x/13,y/12), wash=noise(x/48,y/33);
    const h=x+wash*27, t=y+broken*15;
    const loess=Math.max(oval(h,t,538,226,160,98),oval(h,t,416,277,124,65),
                         oval(h,t,591,183,109,76))*clamp((z-460)/440)*clamp((2200-z)/660);
    const north=clamp((242-y)/120), west=clamp((457-x)/174);
    const dry=clamp((223-y-.16*x+wash*36)/85)*west;
    const wu=clamp((y-334)/199);
    const nw=height(x-4,y-3), ne=height(x+4,y-3), se=height(x+4,y+3), sw=height(x-4,y+3);
    const high=Math.max(nw,ne,sw,se,z), low=Math.min(nw,ne,sw,se,z);
    const rough=clamp((high-low-55)/510);
    const rugged=clamp(.77*rough+clamp((z-520)/1250)*.56+broken*.14)*(1-.65*loess);
    const dx=height(x+1,y)-height(x-1,y), dy=height(x,y+1)-height(x,y-1);
    const gradient=.86*dx+.61*dy;
    const ridge=z-(nw+ne+se+sw)*.25;
    const shade=clamp(.5+(gradient+.47*(se-nw)+ridge*.7)/(800+z*.22-loess*380))-.5;
    const shadow=clamp((nw-z-110)/(550+z*.2));
    const relief=shade*76-shadow*25+clamp((ridge+30)/340)*15;
    const snow=clamp((z-3390+ridge*.45)/1070)*clamp((381-x)/149);
    const dune=dry*(1-rugged)*clamp((2550-z)/690)*clamp((142-y+.23*x)/62);
    const wood=clamp(.38+wu*.55+wash*.18);
    const upland=clamp((z-150)/640);
    const u=x+noise(x/37,y/49)*24,v=y+noise(x/29,y/26)*10;
    const plain=brush(u+.19*y,v,729,289,507,211);
    const grass=brush(u,v,406,3,400,89);
    const sand=brush(u,v,2,1,272,111);
    const rock=brush(u*1.2,v*1.2,284,341,355,79);
    const forest=brush(u+.2*y,v,269,603,713,372);
    const arid=clamp(north+upland*.8-wu);
    const piedmont=clamp((z-110)/460)*clamp((high-low)/220);
    const woods=clamp(rugged*1.1+piedmont*.25);
    const amber=loess*(.87+.13*broken);
    for(let c=0;c<3;c++) {
      let valley=mix(terrain[plain+c],terrain[grass+c],arid);
      valley=mix(valley,terrain[forest+c],wu*.16+upland*wu*.54);
      const mountain=mix(terrain[rock+c],terrain[forest+c],wood)*.8+[98,111,76][c]*.2;
      let base=mix(valley,mountain,woods);
      // Loess is dissected into tableland, rounded interfluves and ravines.
      // A pale warm wash on the divides and darker gullies follows curvature.
      const earth=[181,143,82][c]+wash*30+broken*23+fine*24+ridge*.035;
      base=mix(base,earth,amber);
      base=mix(base,terrain[sand+c]*.74+[193,149,81][c]*.26,dune);
      base=mix(base,[189,192,189][c]+fine*23,snow);
      const tone=[-4,2,6][c]+wu*[-12,1,10][c]+upland*[-4,-2,3][c];
      rgb[k+c]=base+tone+relief*(1+loess*.42)+fine*10+speckle*8;
    }
  }
  const layer=ctx.createImageData(canvas.width,canvas.height), rgb=layer.data;
  for(let j=0,k=0;j<canvas.height;j++) {
    const y=(j+.5)/scale;
    for(let i=0;i<canvas.width;i++,k+=4) {
      rgb[k+3]=255;
      const x=(i+.5)/scale, d=sample(coast,x,y), r=sample(channels,x,y);
      const speckle=grain(i,j);
      const fine=noise(x/3,y/2);
      const shore=d+.36*fine+.14*speckle;
      if(shore>0) {
        const brush=noise(x/18,y/9), swell=noise(x/74,y/56);
        const depth=Math.max(0,shore*(1+.21*brush+.35*swell));
        const shelf=Math.exp(-depth/26), shallows=Math.exp(-depth/5.4);
        const streak=noise(x/6,y*1.4+3*brush);
        const wave=clamp((streak-.28)*7)*clamp(.36+swell+brush);
        const wash=9*speckle+11*fine+13*brush+23*swell+11*streak+wave*46;
        const foam=clamp(1.2-shore)*54+clamp(1-Math.abs(depth-3.6))*23;
        rgb[k]=28+25*shelf+6*shallows+wash+foam*.85;
        rgb[k+1]=82+51*shelf+35*shallows+wash+foam*.98;
        rgb[k+2]=108+43*shelf+33*shallows+wash+foam*.94;
      } else {
        landform(x,y,k,speckle,fine);
        const edge=clamp((shore+2.55)/2.1);
        const shadow=clamp(1-Math.abs(shore+.52)*2);
        const value=4*speckle-shadow*60;
        rgb[k]=mix(rgb[k],207,edge)+value;
        rgb[k+1]=mix(rgb[k+1],187,edge)+value;
        rgb[k+2]=mix(rgb[k+2],148,edge)+value;
        // Slate shadows stay distinct from the deep blue of narrow streams.
        rgb[k]=Math.max(rgb[k],rgb[k+2]-21);
      }
      if (r>-1.55 && d<=0) {
        const channel = r+.30*fine+.09*speckle;
        const water=clamp((channel+.32)*1.85);
        const bank=clamp(1-Math.abs(channel+.64)*1.1)*.56;
        const v=6*speckle+8*fine+7*noise(x/14,y/8);
        const deep=clamp((channel-.55)/2.5);
        rgb[k]=mix(mix(rgb[k],211,bank),37-14*deep,water)+v;
        rgb[k+1]=mix(mix(rgb[k+1],200,bank),125-29*deep,water)+v;
        rgb[k+2]=mix(mix(rgb[k+2],160,bank),176-28*deep,water)+v;
      }
    }
  }
  ctx.putImageData(layer,0,0);
  return {webp:canvas.toDataURL('image/webp',.94).split(',')[1],
          pixels:[canvas.width,canvas.height],sea:ocean.reduce((a,b)=>a+b),water:river.reduce((a,b)=>a+b)};
}

async function main() {
  const browser=await chromium.launch({channel:'chromium'});
  try {
    const page=await browser.newPage();
    const data=name=>'data:image/png;base64,'+read(name).toString('base64');
    const levels=require('node:zlib').inflateSync(read(heights)).toString('base64');
    const {webp,...stats}=await page.evaluate(paint,{grid:global.GameMapRelief,land:data(ground),hydro:data(water),levels});
    const output=Buffer.from(webp,'base64');
    if(output.toString('ascii',8,12)!=='WEBP' || output.length>4*1024*1024) throw Error('Invalid map format or size');
    const campaign=JSON.parse(read('data/campaigns/200-01.json'));
    const positions=campaign.cities.map(c=>[c.id,c.position,campaign.city_coordinates[c.id].map(v=>Math.round(v*1e6))]);
    const anchors=sha(JSON.stringify(positions)+'\n');
    const record={schema:'regional-map-v1',chromium:browser.version(),...stats,anchors,
      inputs:Object.fromEntries(inputs.map(key=>[key,sha(read(key))])),output:bitmap,sha256:sha(output),bytes:output.length};
    if(process.argv.includes('--check')) {
      if(sha(read(bitmap))!==record.sha256 || read(receipt).toString()!==JSON.stringify(record,null,2)+'\n')
        throw Error('Regional map differs from checked-in rendering');
    } else {
      fs.writeFileSync(path.join(root,bitmap),output);
      fs.writeFileSync(path.join(root,receipt),JSON.stringify(record,null,2)+'\n');
    }
    console.log(JSON.stringify(record));
  } finally { await browser.close(); }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
