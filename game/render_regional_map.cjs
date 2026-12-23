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
const heights = 'map-source/geographic-metres.zlib';
const peaks='map-source/ridges.png', forts='map-source/forts.png';
const atlas='config/atlas-28.json', extra='map-source/atlas-water.json';
const {crop,common,background}=require('./campaign_crop.cjs');
const inputs = [...common,background,'render_regional_map.cjs','config/southern-29.json','build_map_relief.py',atlas,extra,'build_atlas_water.py', ground, peaks, forts, water, 'map-relief.js', heights,
                'build_regional_relief.py','map-source/elevation-tiles.sha256','config/water-corrections.json',
                'map-geography.js','build_geography.py','geographic_routes.py','geographic_grid.py',
                'config/geographic-216.json','map-source/geographic-vectors.json','map-source/geographic-tiles.sha256'];
require('./map-geography.js');

// Keep the same two-pixel world grid as the realm layer. Use the compiled
// hydrography, including replacements for the retired river corridors.
async function paint({grid, land, valleys, woodlands, riparian, levels, ridges, geography, additions, towns, crossings}) {
  const {width:w, height:h, step} = grid;
  const wide = !!geography.extent;
  const W = w*step, H = h*step, scale = 8;
  // Convert only the decorative biome thresholds. Elevations, water and
  // ridge coordinates are sampled directly in the requested projection.
  const climateX=x=>wide?(x-1020)*1.13+676:x;
  const climateY=y=>wide?(y-639)*1.115+512:y;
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
  const atlas = await texture(land);
  const fields = await texture(valleys);
  if(fields.width!==1254||fields.height!==1254)throw Error('Unexpected valley atlas');
  // Keep a safe inset around each paint sample. Reflect the wave texture
  // at the ends, warping the reflection axes to avoid a visible tile grid.
  const foamCanvas=document.createElement('canvas');
  foamCanvas.width=foamCanvas.height=608;
  const waves=foamCanvas.getContext('2d');
  waves.drawImage(fields,636,636,608,608,0,0,608,608);
  const ripple=waves.getImageData(0,0,608,608).data;
  waves.drawImage(fields,10,636,608,608,0,0,608,608);
  const thicket=waves.getImageData(0,0,608,608).data;
  const reflect=i=>Math.abs((i+608)%1214-607);
  function current(i,j) {
    const u=reflect(Math.floor(i+68*noise(i/260,j/174)));
    const v=reflect(Math.floor(j+42*noise(j/189,i/178)));
    return ripple[4*(v*608+u)+1]-84;
  }
  if (step!==2 || W!==(wide?1872:1352) || H!==(wide?1800:1024) || atlas.naturalWidth!==1448 || atlas.naturalHeight!==1086)
    throw Error('Unexpected regional source dimensions');
  const ocean = new Uint8Array(w*h), river = new Uint8Array(w*h);
  let n=0;
  for (const ch of atob(grid.runs)) {
    const run=ch.charCodeAt(0);
    for (let i=0;i<=(run&63);i++,n++) {
      ocean[n]=Number(run<64);
    }
  }
  if (n!==ocean.length) throw Error('Incomplete world grid');
  for(const [start,length] of additions)river.fill(1,start,start+length);
  // Signed distance at cell centres. Interpolation softens the two-pixel
  // stair steps without moving any land/sea or river sample across the bank.
  function field(mask,w=grid.width,sea=mask===ocean) {
    const n=mask.length;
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
      let total=0,weights=0;
      for(let a=-2;a<=2;a++)for(let b=-2;b<=2;b++){
        const k=i+a*w+b;
        if(k<0||k>=n||Math.abs(k%w-i%w)>2)continue;
        const wt=(3-Math.abs(a))*(3-Math.abs(b));
        total+=d[k]*wt;weights+=wt;
      }
      const curve=.24*mean+.76*total/weights;
      // Leave room for the wave perturbation inside one-cell tidal inlets.
      const core=sea ? .80 : .52;
      smooth[i]=mask[i]?Math.max(core,curve):Math.min(-.88,curve);
    }
    // A narrow, sign-preserving pass rounds raster stair steps in the
    // close view. Every surveyed cell retains its original classification.
    {
      const softened=smooth.slice();
      for(let i=w+1;i<n-w-1;i++){
        if(Math.abs(smooth[i])>3||i%w===0||i%w===w-1)continue;
        const avg=(smooth[i]*4+smooth[i-w]+smooth[i+w]+smooth[i-1]+smooth[i+1])/8;
        const min=sea?.45:.52;
        softened[i]=mask[i]?Math.max(min,avg):Math.min(-min,avg);
      }
      return softened;
    }
    return smooth;
  }
  const coast=field(ocean), channels=field(river);
  const mix=(a,b,t)=>a+(b-a)*t;
  const clamp=x=>Math.max(0,Math.min(1,x));
  function sample(data,x,y,w=grid.width,h=grid.height) {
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
  // The source scroll is a palette of *whole* painted landscapes. Join pieces
  // along feathered, irregular seams rather than averaging unrelated ridges.
  const metres=new Uint16Array(Uint8Array.from(atob(levels),ch=>ch.charCodeAt(0)).buffer);
  if(metres.length!==W*H)throw Error('Incomplete elevation grid');
  const elevation=(x,y)=>metres[Math.max(0,Math.min(H-1,y))*W+Math.max(0,Math.min(W-1,x))];
  const rolling=(x,y)=> {
    const z=elevation(x,y),a=elevation(x-6,y-5),b=elevation(x+6,y-5),
          c=elevation(x-6,y+5),d=elevation(x+6,y+5);
    return Math.max(z,a,b,c,d)-Math.min(z,a,b,c,d);
  };
  const loess=(x,y,z)=>clamp((z-410)/360)*clamp((2220-z)/520)*
    clamp((1-((x-601)/122)**2-((y-227)/99)**2)*3);
  // Each tile is a rect of the art atlas in native pixels. The hinterland
  // has a different mix of vegetation from the valley floors.
  const pieces=[
    [[10,10,604,604]],  // cultivated plains
    [[399,3,444,96],[600,33,351,110]],                       // open steppe
    [[0,0,271,123],[16,0,301,103]],                         // dunes
    [[10,640,604,604]],// wooded hills
    [[640,10,604,604]],                  // basins
    [[324,300,352,160],[375,100,422,181],[974,6,449,209]], // rocky uplands
    [[1,222,140,350],[1,370,119,291]],                      // snowfields
    [[239,33,202,161],[162,90,202,127]],                   // dry foothills
  ];
  // Distance to the axes of the parallel Qilian ridges and the eastern
  // margin of the plateau. Preserve the low Hexi corridor between them.
  function distance(line,x,y) {
    let near=Infinity;
    for(let i=1;i<line.length;i++){
      const [a,b]=line[i-1], dx=line[i][0]-a,dy=line[i][1]-b;
      const t=clamp(((x-a)*dx+(y-b)*dy)/(dx*dx+dy*dy));
      near=Math.min(near,(x-a-t*dx)**2+(y-b-t*dy)**2);
    }
    return Math.sqrt(near);
  }
  const ranges=Object.entries(geography.ridges);
  const basin=geography.dry_basin[1];
  const crest=(x,y)=>Math.min(...ranges.map(([,line])=>distance(line[1],x,y)));
  const basinMask=new Float32Array(W*H),paddy=new Float32Array(W*H);
  // Distances in the equidistant source grid. Fade at the boundary
  // with the Dzungarian basin, Yinshan and the Greater Khingan.
  const plateauWeight=(x,y)=>wide?clamp(Math.min((x-386)/85,(1300-x)/116,
    (275-y)/56)):0;
  const steppe=new Float32Array(W*H),grainBelt=new Float32Array(W*H),valley=new Float32Array(W*H);
  const biome=new Uint8Array(W*H*2),weight=new Float32Array(W*H),light=new Float32Array(W*H);
  for(let y=0,p=0;y<H;y++)for(let x=0;x<W;x++,p++){
    const z=metres[p],rise=rolling(x,y),wet=noise(x/46,y/41),broken=noise(x/14,y/10);
    const north=climateY(y)+wet*87+broken*21,west=climateX(x)+wet*86+broken*18;
    const delta=(elevation(x+2,y)-elevation(x-2,y))*.64+(elevation(x,y+2)-elevation(x,y-2))*.43;
    const plateau=loess(west,north,z);
    const slope=clamp((rise-100)/560+broken*.25);
    let base=0,extra=west>393&&north>=176?3:5,k=slope;
    if(wide&&z>3030&&west<490){
      base=5;extra=6;k=clamp((z-3030)/1160);
    }else if(wide&&west<480+noise(x/110,y/84)*138&&north<232+wet*58){
      // Separate the Tarim, Dzungarian and Gobi dry basins with actual
      // high ground. Fade the sand into steppe, never along a tile edge.
      const sand=Math.max(1-Math.hypot((x-292)/204,(y-324)/69),
        .68-Math.hypot((x-393)/168,(y-140)/55),
        .91-Math.hypot((x-688)/299,(y-245+.13*(x-650))/103));
      const dune=clamp((sand+.11+.38*broken+.39*wet)*1.4)*clamp((2150-z)/840)*(1-slope);
      base=1;extra=dune>.06?2:z>1900?5:7;
      k=dune>.06?dune:clamp((z-1200)/1600+slope*.4+.18*wet);
    }else if(!wide&&west<450+noise(x/110,y/84)*122&&north<238){
      base=1;extra=7;k=clamp((rise-95)/450+(z-820)/1700);
      if(north<136+.12*climateX(x)&&z<2650){base=2;k=clamp(.2+k*.52+wet*.5+(north-65-.08*climateX(x))/118);}
    }else if(plateau>.18){
      base=1;extra=7;k=clamp(plateau*.37+broken*.35+slope*.15);
    }else if(z>3030&&west<464){
      base=5;extra=6;k=clamp((z-3030)/1160);
    }else if(north<176){
      base=1;k=clamp(k+(z-380)/1150);
    }else if(north>445||west<393){
      const humid=clamp((north-465)/176);
      base=west<478||north>590?4:0;
      extra=3;k=clamp((rise-50)/379+humid*.28+broken*.28+(z-300)/1330);
    }else if(z<330&&rise<135){
      extra=4;k=clamp(wet*1.8+broken*.43);
    }
    if(wide?x>446&&x<950&&y>185&&y<500:x<564&&y<318){
      const q=x+broken*7, r=y+wet*9+broken*5;
      const axis=crest(q,r);
      const margin=basin.slice(0,-1).map((pt,i)=>{
        const [a,b]=pt,[c,d]=basin[i+1];
        return ((c-a)*(r-b)-(d-b)*(q-a))/Math.hypot(c-a,d-b);
      });
      const salt=basinMask[p]=clamp((Math.min(...margin)+7)/14);
      if(salt>.06){
        base=7;extra=1;k=.55+.3*broken;
      }else if(axis<12+7*slope){
        base=5;extra=z>3400?6:7;k=z>3400?clamp((z-3400)/1200):.34;
      }else if(!wide && x<295 && r>60 && r<78+.49*x && z<2800){
        base=2;extra=1;k=.4+.4*wet;
      }
    }
    // Tropical floodplains use the paddy swatches, even when a steep
    // hillside immediately outside the valley raises the relief sample.
    // Follow lowland contours across the Gulf rather than tinting rectangular
    // source windows. Feather inland limits before sampling at display scale.
    const monsoon=wide?clamp((y-770)/145+wet*.22):(x>928&&x<1100&&y>830)?1:clamp(Math.min((x-130)/76,(800-x)/90,(y-714)/70+wet*.28));
    if(monsoon>0){
      paddy[p]=monsoon*clamp((235-z)/180);
      if(z<160){base=0;extra=4;k=mix(k,clamp(.14+z/240+wet*.35),monsoon);}
      else if(monsoon>.5){base=3;extra=5;k=clamp((z-1500)/2000);}
    }
    // The two Isan basins are slightly higher than the coastal deltas.
    // Keep their alluvial floors clear and the Phu Phan divide forested.
    const isan=wide?clamp(Math.min((x-710)/30,(905-x)/30,(y-930)/30,(1070-y)/26)):clamp(Math.min((x-320)/36,(530-x)/34,(y-826)/25));
    const floodplain=isan*clamp((270-z)/95);
    if(floodplain>0){
      paddy[p]=Math.max(paddy[p],floodplain);
      if(floodplain>.3){
        base=0;extra=4;k=mix(k,clamp(.28+wet*.32+(985-y)/122),floodplain);
      }
    }
    if(wide){
      // Gobi, Yinshan and the drier part of the Mongolian Plateau. Allow
      // forest to return towards the Khingan, Altai and northern taiga.
      const arid=steppe[p]=clamp(Math.min((x-480)/174,(1260-x)/206,
        (y-52)/95,(326-y)/66)+wet*.46+broken*.24)*clamp((3170-z)/490);
      if(arid>.53&&base!==2&&extra!==2){
        base=1;extra=7;k=clamp(.17+slope*.52+broken*.36);
      }
      const northland=plateauWeight(x,y);
      if(northland>0){
        // The western Altai are high and rocky. Wetter northern slopes
        // give way to grassland, then the gravel plains of the southern Gobi.
        const latitude=y+wet*38+broken*19;
        const gobi=clamp((latitude-92)/77)*clamp((1135-x)/213);
        const forest=clamp((117-latitude)/77)*clamp((x-609)/155)*clamp((2740-z)/730);
        const rock=clamp((rise-120)/670+(z-1800)/1950);
        const aridity=clamp(.24+gobi*.73+.17*broken-.5*forest);
        steppe[p]=mix(arid,aridity*clamp((3400-z)/805),northland);
        if(northland>.38){
          base=1;
          if(z>3060){base=5;extra=6;k=clamp((z-3060)/900);}
          else if(rock>.35){base=forest>.42?3:7;extra=5;k=clamp(.1+rock*.68);}
          else if(forest>.15){extra=3;k=forest*clamp(.08+slope*1.22+wet*.44);}
          else if(gobi>.36&&z<1910){extra=2;k=gobi*clamp(.29+.51*wet+.37*broken-rock);}
          else {extra=7;k=clamp(.1+rock+.24*broken);}
        }
      }
      // The wheat belt follows low ground down the alluvial plain.
      const plain=1-((x-1098)/144)**2-((y-468)/116)**2;
      const crop=grainBelt[p]=clamp(plain*2+.41*wet+.27*broken)
        *clamp((385-z)/190)*clamp((432-rise)/247);
      if(crop>.2){
        base=0;extra=4;k=clamp(.11+wet*.68+broken*.41)*(1-.68*crop);
      }
      const hollow=Math.max(elevation(x-5,y+6),elevation(x+5,y+6))-z;
      valley[p]=clamp((hollow-48)/392)*clamp((rise-170)/340)*(1-arid*.82);
    }
    // Multiscale hillshade reveals the drainage between actual crests.
    // The light follows the same north-west direction as the painted rocks.
    const northWeight=plateauWeight(x,y);
    const face=northWeight?clamp(.5+(elevation(x+1,y+1)-elevation(x-1,y-1))/720
       +(elevation(x+4,y+3)-elevation(x-4,y-3))/1510)-.5:0;
    biome[2*p]=base;biome[2*p+1]=extra;weight[p]=k;
    light[p]=Math.max(-33,Math.min(32,delta*.074))+wet*18+broken*8+face*46*northWeight;
  }
  // Weighted biome masks are sampled at artwork resolution. Only transitions
  // need a second texture. Avoid repeating rows or upside-down hills.
  const layer=ctx.createImageData(canvas.width,canvas.height),groundPixels=layer.data;
  const terrain=pieces.map((set,b)=>{
    const tile=document.createElement('canvas');
    const [tw,th]=[[920,543],[929,317],[620,384],[1200,886],[789,451],[947,618],[462,798],[720,436]][b];
    tile.width=tw;tile.height=th;
    const paper=tile.getContext('2d');
    paper.imageSmoothingQuality='high';
    // Tiles wrap across both axes. Overlap only a thin fringe at each edge.
    const cols=3,rows=4,dx=tw/cols,dy=th/rows,pad=20;
    const stamp=document.createElement('canvas');
    stamp.width=Math.ceil(dx)+2*pad;stamp.height=Math.ceil(dy)+2*pad;
    const ink=stamp.getContext('2d');
    for(let j=0;j<rows;j++)for(let i=0;i<cols;i++){
      const pick=(s)=>grain(i+17*b+s,j*67+s)+.5;
      const [left,top,width,height]=set[Math.floor(pick(1)*set.length)];
      const lush=b===0||b===3||b===4;
      const ratio=b===3?1.02+.23*pick(2):lush?1.22+.34*pick(2):.91+.18*pick(2);
      const sw=Math.min(width,(dx+2*pad)*ratio),sh=Math.min(height,(dy+2*pad)*ratio);
      ink.clearRect(0,0,stamp.width,stamp.height);
      ink.save();
      if(pick(7)>.5){ink.translate(stamp.width,0);ink.scale(-1,1);}
      ink.imageSmoothingQuality="high";
      ink.drawImage(lush?fields:atlas,left+(width-sw)*pick(4),top+(height-sh)*pick(5),sw,sh,0,0,stamp.width,stamp.height);
      ink.restore();
      ink.save();ink.globalCompositeOperation='destination-in';
      for(const [a,c] of [[stamp.width,0],[0,stamp.height]]){
        const fade=ink.createLinearGradient(0,0,a,c),e=pad/(a+c);
        fade.addColorStop(0,'transparent');fade.addColorStop(e,'black');
        fade.addColorStop(1-e,'black');fade.addColorStop(1,'transparent');
        ink.fillStyle=fade;ink.fillRect(0,0,stamp.width,stamp.height);
      }
      ink.restore();
      const x=Math.round(i*dx+j*dx*.37)%tw-pad,y=Math.round(j*dy)-pad;
      for(const u of [x,x-tw,x+tw])for(const v of [y,y-th,y+th])
        if(u<tw&&v<th&&u+stamp.width>0&&v+stamp.height>0)paper.drawImage(stamp,u,v);
    }
    return {tw,th,px:paper.getImageData(0,0,tw,th).data};
  });
  // Feather the biome *weights*, not the painted textures. This removes
  // square changes of terrain at projection cell boundaries.
  const tmp=new Float32Array(W*H);
  function smooth(values,r){
    for(let y=0;y<H;y++){
      const row=y*W;
      let total=0;
      for(let x=-r;x<W;x++){
        total+=values[row+Math.min(W-1,x+r)];
        if(x>r)total-=values[row+x-r-1];
        if(x>=0)tmp[row+x]=total/Math.min(2*r+1,x+r+1);
      }
    }
    for(let x=0;x<W;x++){
      let total=0;
      for(let y=-r;y<H;y++){
        total+=tmp[Math.min(H-1,y+r)*W+x];
        if(y>r)total-=tmp[(y-r-1)*W+x];
        if(y>=0)values[y*W+x]=total/Math.min(2*r+1,y+r+1);
      }
    }
  }
  smooth(light,1);smooth(basinMask,4);smooth(paddy,5);
  if(wide){smooth(steppe,3);smooth(grainBelt,3);smooth(valley,2);}
  for(const [band,tile] of terrain.entries()){
    const density=tile.density=new Float32Array(W*H);
    for(let p=0;p<density.length;p++){
      if(biome[2*p]===band)density[p]=1-weight[p];
      if(biome[2*p+1]===band)density[p]+=weight[p];
    }
    smooth(density,5);smooth(density,3);
  }
  for(let j=0,k=0;j<canvas.height;j++){
    const y=Math.floor(j/scale),dy=j/scale-y;
    for(let i=0;i<canvas.width;i++,k+=4){
      const x=Math.floor(i/scale),p=y*W+x,dx=i/scale-x;
      const u=i+Math.round(40*noise(i/249,j/303)+7*noise(i/66,j/70))+42;
      const v=j+Math.round(24*noise(j/189,i/224)+4*noise(j/61,i/79))+22;
      const right=x===W-1?0:1,down=y===H-1?0:W;
      const interpolate=a=>mix(mix(a[p],a[p+right],dx),mix(a[p+down],a[p+down+right],dx),dy);
      let r=interpolate(light),g=r,b=r;
      for(const {px,tw,th,density} of terrain){
        const amount=interpolate(density);
        if(amount<.0001)continue;
        const m=4*((v%th)*tw+u%tw);
        r+=px[m]*amount;g+=px[m+1]*amount;b+=px[m+2]*amount;
      }
      // Pale salt pans and alternating gravel fans at the eastern limit of
      // Qaidam. No extra snow on the low basin floor.
      if(wide?basinMask[p]>0:x<340&&y<320){
        const dry=interpolate(basinMask);
        const fan=clamp(.43+noise(i/64,j/17)+.7*noise(i/19,j/8));
        const sheen=fan*43+noise(i/23,j/3)*16;
        r=mix(r,166+sheen+r*.18,dry);g=mix(g,123+sheen+g*.25,dry);
        b=mix(b,73+sheen*1.55+b*.26,dry);
      }
      if(y>750){
        const verdure=interpolate(paddy);
        r-=verdure*23;g+=verdure*13;b+=verdure*4;
      }
      groundPixels[k]=r;groundPixels[k+1]=g;groundPixels[k+2]=b;groundPixels[k+3]=255;
    }
  }
  ctx.putImageData(layer,0,0);
  // Fit overlapping ridge paintings to the high ground, back to front.
  // No summit is placed from the decorative scroll's original geography.
  const wooded=await texture(woodlands);
  if(wooded.width!==1536||wooded.height!==1024)throw Error('Unexpected woodland atlas');
  const mountains=await texture(ridges),sites=[],counts=Array(9).fill(0);
  const northernPeaks=[];
  // Principal direction of the ridge from the local elevation gradients.
  function ridgeTilt(x,y){
    let xx=0,yy=0,xy=0;
    for(let j=y-6;j<=y+6;j+=2)for(let i=x-8;i<=x+8;i+=2){
      const a=elevation(i+1,j)-elevation(i-1,j);
      const b=elevation(i,j+1)-elevation(i,j-1);
      xx+=a*a; yy+=b*b; xy+=a*b;
    }
    // The oblique map foreshortens the north-south component.
    return .47*Math.sin(Math.atan2(-2*xy,yy-xx)*.5);
  }
  const placed=new Uint8Array(W*H);
  for(const spacing of [48,28]){
    for(let sy=2;sy<H;sy+=spacing)for(let sx=1;sx<W;sx+=spacing){
      let x,y,score=-Infinity;
      for(let j=sy;j<Math.min(H,sy+spacing);j+=3)for(let i=sx;i<Math.min(W,sx+spacing);i+=3){
        const p=j*W+i,z=metres[p];
        if(placed[p]||z<155||sample(coast,i,j)>-3||sample(channels,i,j)>-2)continue;
        const rise=rolling(i,j);
        if(rise<182&&z<1900)continue;
        const north=plateauWeight(i,j)>.25;
        // A high, flat steppe is not a mountain. Require a genuine
        // summit with local relief, rather than the tallest cell in a box.
        if(north&&(rise<260||z<1370||z<Math.max(elevation(i-2,j),elevation(i+2,j),
            elevation(i,j-2),elevation(i,j+2))))continue;
        const value=north?z+.32*rise:.63*z+rise*.49+grain(i,j)*183;
        if(value>score){score=value;x=i;y=j;}
      }
      if(x===undefined)continue;
      if(!wide&&((x>955&&x<1035&&y>825)||(x>=377&&x<=482&&y>=845&&y<=923)))continue;
      const z=elevation(x,y),rise=rolling(x,y),t=grain(x,y)+.5,u=grain(y,x)+.5;
      if((wide?x>446&&x<950&&y>185&&y<500:x<564&&y<318) && (basinMask[y*W+x]>.1 || crest(x,y)<18))continue;
      const south=climateY(y)>485+noise(x/41,y/51)*70,high=z>3490&&climateX(x)<467;
      const shelf=loess(climateX(x),climateY(y),z)>.28;
      const dry=climateX(x)<477&&climateY(y)<236&&(!wide||!high);
      const size=clamp(.22+rise/1390+z/5800);
      if(plateauWeight(x,y)>.25){
        if(spacing===28&&rise<520)continue;
        const kind=z>=3460?0:z>2600?(rise>980?3:2):
          y<109&&x>648&&steppe[y*W+x]<.25?7:2;
        const width=(spacing===28?.72:1)*(17+clamp((rise-210)/1290)*42);
        const height=width*(.21+.22*clamp((z-1450)/1950));
        const lean=ridgeTilt(x,y);
        sites.push({kind,x,y,width,height,lean,flip:t>.5});
        northernPeaks.push([x,y,z,rise,kind,Math.round(lean*100)]);
        counts[kind]++;
        const r=Math.ceil(width*.57);
        for(let j=Math.max(0,y-r);j<=y+r;j++)
          placed.fill(1,j*W+x-r,j*W+x+r+1);
        continue;
      }
      if(spacing===28&&(t>.21||high||shelf||dry))continue;
      if(dry&&(y<130+.13*x||t<.52))continue;
      if(shelf&&t<.45)continue;
      if(high&&u<.50)continue;
      if(z<400&&rise<320&&t>.23)continue;
      // Break up the skyline where dry bedrock gives way to grassland.
      const bare=steppe[y*W+x]>.46;
      if(bare&&rise<360&&t<.52)continue;
      const kind=high?0:bare?(u<.38?3:2):shelf?1:dry?2:
        south?(x<593&&y>635&&u>.59?8:rise>530?6:7):
        rise<350?7:u<.27&&z>1800?3:u<.59?4:5;
      const width=(bare?.61+.33*u:1)*(spacing===48?1:.53)*(39+size*78)*(grain(x+23,y)*.53+1);
      const height=width*(.33+grain(x,y+33)*.14)*(bare?.58+.39*t:kind===1?.83:1.13);
      // Keep flat neighbouring basins visible even on the steeper scarps.
      const extent=(dir)=>{
        for(let i=6;i<width/2;i+=4){
          const a=elevation(x+dir*i,y),b=elevation(x+dir*i,y+4);
          if(Math.max(a,b)<Math.min(350,z*.51))return i;
        }
        return width*.5;
      };
      const a=extent(-1),b=extent(1),span=Math.max(15,a+b);
      const ht=Math.min(height,span*.55);
      sites.push({x:x+(b-a)/2,y,width:span,height:ht,kind,flip:t>.6});
      counts[kind]++;
      const rx=Math.round(span*.65),ry=Math.round(ht*.83);
      for(let j=Math.max(0,y-ry);j<=Math.min(y+ry,H-1);j++){
        const half=Math.round(rx*Math.sqrt(1-((j-y)/ry)**2));
        placed.fill(1,j*W+Math.max(0,x-half),j*W+Math.min(W,x+half+1));
      }
    }
  }
  // Island spines are narrow in this projection. Leave an open strip
  // between the Cordillera and the Sierra Madre for the Cagayan Valley.
  if(!wide)for(const [x,y,width,height,lean] of [[993,857,16,22,-.12],[988,875,18,25,-.12],
       [982,893,19,21,-.24],[1024,857,11,20,-.06],[1022,879,10,18,-.35],
       [1013,905,13,25,-.39],[978,935,11,18,.22],[638,837,25,16,-.31]]){
    sites.push({kind:6,x,y,width,height,lean,flip:false});counts[6]++;
  }
  if(!wide)for(const [x,y] of [[403,892],[425,898],[447,902],[465,907]]){
    sites.push({kind:7,x,y,width:22,height:10,lean:.2,flip:grain(x,y)>0});counts[7]++;
  }
  // Orient the ridge silhouettes by the line of each range. A shear
  // keeps vertical cliffs upright in the oblique view.
  for(const [name,[,pts]] of ranges){
    for(let i=1;i<pts.length;i++){
      const [a,b]=pts[i-1],[c,d]=pts[i],t=grain(a,b);
      const steep=name==='helan',width=steep?21+t*5:Math.abs(c-a)*1.62;
      const height=steep?25:width*(.38+.09*t);
      const kind=steep?2:name==='qilian'&&i%2===0?3:0;
      sites.push({kind,x:(a+c)/2,y:(b+d)/2,width,height,flip:t>0,
        lean:steep?-.48:(d-b)/(c-a)});
      counts[kind]++;
    }
  }
  ctx.scale(scale,scale);ctx.imageSmoothingQuality='high';
  for(const {x,y,width,height,kind,flip,lean} of sites.sort((a,b)=>a.y-b.y)){
    ctx.save();
    ctx.translate(x,y);
    ctx.transform(1,lean??grain(x*2,y)*.23,0,1,0,0);
    if(flip)ctx.scale(-1,1);
    // Let the vegetation and stone share the same level of detail as the
    // surrounding canopy. Keep the dry and alpine paintings above tree line.
    if(kind>=4){
      const low=kind===7||kind===4;
      const top=low?580:0,h=low?400:495;
      // Broad crests sit behind the painted foreground. Let patches of
      // the denser valley forest break through between outcrops.
      const rise=Math.min(height*(low?.69:.85),width*.34);
      {
        if(!low&&rise>13){
          // A distant, broken ridge behind the main crest. Only use
          // existing mountain sites, never cover open plains with peaks.
          ctx.globalAlpha=.41;
          ctx.drawImage(wooded,0,top,1536,h,-width*.32,-rise*.97,width*.75,rise*.71);
        }
        ctx.globalAlpha=low?.74:.96;
        if(lean!==undefined)ctx.transform(1,-lean*.55,0,1,0,0);
      }
      ctx.drawImage(wooded,0,top,1536,h,-width/2,-rise*.64,width,rise);
      ctx.restore();
      continue;
    }
    ctx.globalAlpha=.95+grain(x,y)*.10;
    const sx=[0,593,1184][kind%3],sy=[44,326,622][Math.floor(kind/3)];
    // Large alpine and loess ranges otherwise stretch the old painting
    // over twice its native size. Layer smaller spurs around the crest.
    const span=Math.max(width/68,height/27);
    if(span>1){
      const k=1/span;
      for(const side of [-1,1]){
        ctx.save();
        ctx.scale(side,1);
        ctx.drawImage(mountains,sx,sy,590,224,width*(.5-k),-height*.53*k,width*k,height*k);
        ctx.restore();
      }
      ctx.drawImage(mountains,sx,sy,590,224,-width*k/2,-height*.64*k,width*k,height*k);
    }else ctx.drawImage(mountains,sx,sy,590,224,-width/2,-height*.64,width,height);
    ctx.restore();
  }
  // Inside the campaign, evaluate the original signed fields directly at
  // each output pixel. Re-quantising to a second two-unit grid would shift
  // narrow channels by an entire cell relative to bridges and wharves.
  function surveyFields({land,projection}){
    const sea=new Uint8Array(676*512),beds=new Uint8Array(sea.length);
    let p=0;
    for(const ch of atob(land)){
      const code=ch.charCodeAt(0),end=p+(code&63)+1;
      if(code<64)sea.fill(1,p,end);
      if(code>=192)beds.fill(1,p,end);
      p=end;
    }
    // Carve the early Bohai shoreline on the native signed field. Both
    // views and all canal windows inherit the ordinary shelf and foam.
    for(const cell of geography.riverArt?.tidal||[])sea[cell]=1;
    for(const cell of globalThis.GameMapExtent.isthmus)sea[cell]=0;
    const coast=field(sea,676,true),rivers=field(beds,676,false);
    const rad=Math.PI/180,s=Math.sin(projection.lat*rad),c=Math.cos(projection.lat*rad);
    const radius=projection.units*projection.radius;
    const angles=(n,first,increment)=>Array.from({length:n},(_,i)=>{
      const a=(first+(i+.5)*increment/scale)*rad;
      return {sin:Math.sin(a),cos:Math.cos(a)};
    });
    return {coast,rivers,s,c,radius,cols:angles(canvas.width,72-projection.lon,1/26),
      rows:angles(canvas.height,50,-1/30)};
  }
  const survey=wide?surveyFields(geography.campaign):null;
  // Work only inside the selected watersheds. Distances are measured at
  // master resolution, before cutting tiles or projecting to the campaign.
  function variableBeds({lines,keep}) {
    const fixed=new Uint8Array(676*512);
    for(const p of keep)fixed[p]=1;
    let west=W,east=0,north=H,south=0;
    for(const {points} of lines)for(const [x,y] of points){
      west=Math.min(west,x);east=Math.max(east,x);
      north=Math.min(north,y);south=Math.max(south,y);
    }
    const left=(Math.floor(west)-14)*scale,top=(Math.floor(north)-14)*scale;
    const stride=(Math.ceil(east)+14)*scale-left,rows=(Math.ceil(south)+14)*scale-top;
    const bed=new Float32Array(rows*stride).fill(-16);
    const core=new Float32Array(bed.length).fill(-16);
    for(const {key,points} of lines){
      const canal=['hangou','baigou','quanzhou','pinglu'].includes(key);
      const knots=points.map(([x,y,width])=>{
        const relief=rolling(Math.round(x),Math.round(y));
        const radius=width*.5*(canal?1:1-.145*clamp((relief-180)/710));
        return [x*scale-left,y*scale-top,radius];
      });
      for(let n=1;n<knots.length;n++){
        const [ax,ay,a]=knots[n-1],[bx,by,b]=knots[n];
        const dx=bx-ax,dy=by-ay,len2=dx*dx+dy*dy;
        if(!len2)continue;
        // Navigation traces can overlap the survey. Only pin their wet
        // centre so the route never contributes a second full-width bed.
        const pad=(Math.max(a,b)+7)*scale;
        const x0=Math.floor(Math.min(ax,bx)-pad),x1=Math.ceil(Math.max(ax,bx)+pad);
        const y0=Math.floor(Math.min(ay,by)-pad),y1=Math.ceil(Math.max(ay,by)+pad);
        for(let j=y0;j<=y1;j++)for(let i=x0;i<=x1;i++){
          const u=i+.5-ax,v=j+.5-ay,t=clamp((u*dx+v*dy)/len2);
          const dist=Math.sqrt((u-dx*t)**2+(v-dy*t)**2)/scale;
          const p=j*stride+i;
          let wet=.40;
          if(a>0){
            const taper=n===1&&a<.68&&!canal ? .18*clamp(1-t*Math.sqrt(len2)/(scale*3)) : 0;
            const radius=mix(a,b,t)-taper;
            bed[p]=Math.max(bed[p],radius-dist);
            // Leave room for a broken outer rim, but protect the interior
            // from bank noise when the regional overview is downsampled.
            wet=Math.max(.32,.92*radius);
          }
          core[p]=Math.max(core[p],wet-dist);
        }
      }
    }
    // Soften only the signed distance near the bank. Confluences are
    // combined before smoothing and every registered vertex stays fixed.
    const work=bed.slice();
    for(const [input,output,step] of [[bed,work,1],[work,bed,stride]]){
      for(let p=10*stride;p<bed.length-10*stride;p++){
        if(input[p]<-4)continue;
        let sum=0;
        for(let i=-9;i<=9;i++)sum+=input[p+step*i]*(10-Math.abs(i));
        output[p]=Math.max(output[p]-.135,mix(output[p],sum/100,.82));
      }
    }
    // Pin secondary port traces after smoothing. A narrow strip of land
    // between the navigation line and the survey must not be averaged away.
    for(let p=0;p<bed.length;p++)bed[p]=Math.max(bed[p],core[p]);
    return {left,top,stride,rows,bed,core,protectedWater:field(fixed,676,false)};
  }
  const art=geography.riverArt?variableBeds(geography.riverArt):null;
  const proof=geography.riverProof&&art?new Uint8Array(art.bed.length):null;
  if(proof)globalThis.riverProof={left:art.left,top:art.top,stride:art.stride,scale,proof};
  // Store short-range displacements on the one-unit master grid. Bends
  // taper to zero at crossings. Sample towards the seat to push the visible
  // channel away from its walls, without erasing the channel underneath.
  const banks=new Float32Array(W*H*2);
  const quays=new Float32Array(W*H);
  {
    const fixed=new Float32Array(W*H);
    function influence(points,out,rx,ry,offset){
      for(const [cx,cy] of points){
        for(let j=Math.max(0,Math.ceil(cy+offset-ry));j<=Math.min(H-1,cy+offset+ry);j++)
          for(let i=Math.max(0,Math.ceil(cx-rx));i<=Math.min(W-1,cx+rx);i++){
            const v=clamp(1-((i-cx)/rx)**2-((j-cy-offset)/ry)**2);
            if(v>out[j*W+i])out[j*W+i]=v;
          }
      }
    }
    influence(towns,quays,21,14,2);
    influence(crossings,fixed,7,7,0);
    for(let j=1;j<H-1;j++)for(let i=1;i<W-1;i++){
      const p=j*W+i,f=clamp(1-1.25*fixed[p]);
      const bend=(a,b)=>1.95*noise(a/11,b/13)+.84*noise(a/5,b/4);
      banks[p*2]=f*(bend(i,j)*(1-quays[p])+9*(quays[p+1]-quays[p-1]));
      banks[p*2+1]=f*(bend(j+76,i)*(1-quays[p])+6*(quays[p+W]-quays[p-W]));
    }
  }
  // Cubic B-spline reconstruction softens square elbows without the sharp
  // knees of bilinear interpolation. Blend the fine survey back into thin
  // streams so changing bank direction cannot pinch off a tributary.
  function bendField(data,u,v,w,h,original){
    const x=u/2-.5,y=v/2-.5,a=Math.floor(x),b=Math.floor(y);
    if(a<1||b<1||a+2>=w||b+2>=h)return original;
    function cubic(p,q,r,s,t){
      return (p+4*q+r+t*(3*(r-p)+t*(3*(p-2*q+r)+t*(s-p+3*(q-r)))))/6;
    }
    const row=i=>cubic(data[i-1],data[i],data[i+1],data[i+2],x-a);
    const idx=b*w+a;
    const value=cubic(row(idx-w),row(idx),row(idx+w),row(idx+w+w),y-b);
    // A single-cell headwater has no deep samples on either side.
    // Preserve its wet core even between two opposite banks.
    return Math.max(mix(original,value,.87)+.23,Math.min(.48,original+.18));
  }
  // Prepare each small brush once. Composite from back to front without
  // allocating another map-sized surface or laying stones in the stream.
  const brush=await texture(riparian);
  const stamps=[[16,72,730,360],[784,148,736,283],[16,608,732,322],[784,644,736,266]].map(
    ([sx,sy,sw,sh])=>[21,29,37,47].map(width=>{
      const pad=document.createElement('canvas');
      pad.width=width;pad.height=Math.round(width*sh/sw);
      const ink=pad.getContext('2d');
      ink.imageSmoothingQuality='high';
      ink.drawImage(brush,sx,sy,sw,sh,0,0,width,pad.height);
      return ink.getImageData(0,0,width,pad.height);
    }));

  // A commissioned canal uses a small window of the very same master.
  // World indices drive noise, shade and bank placement. Only the output
  // buffer and the stencil are local to the window.
  function finish(x0,y0,width,height,cut,wet){
    // Draw water last. The bank is continuous over every brush and river mouth.
    const final=ctx.getImageData(x0,y0,width,height),rgb=final.data;
    // Store a temporary dry-land mask in the alpha channel. It clips the
    // foot of each rocky outcrop before either projection is sampled.
    const fringe=[];
    for(let j=y0,k=0;j<y0+height;j++) {
      const y=(j+.5)/scale;
      for(let i=x0;i<x0+width;i++,k+=4) {
        rgb[k+3]=255;
        const x=(i+.5)/scale;
        let d=sample(coast,x,y),r=sample(channels,x,y);
        let bedIndex=-1;
        if(art&&i>=art.left&&i<art.left+art.stride&&j>=art.top&&j<art.top+art.rows)
          bedIndex=(j-art.top)*art.stride+i-art.left;
        let dx=0,dy=0,seat=0,surveyed=r;
        {
          const a=Math.min(W-2,Math.floor(x)),b=Math.min(H-2,Math.floor(y));
          const point=k=>mix(mix(banks[k],banks[k+2],x-a),mix(banks[k+2*W],banks[k+2*W+2],x-a),y-b);
          const index=2*(a+b*W);
          dx=point(index);dy=point(index+1);
          const p=a+b*W;
          seat=mix(mix(quays[p],quays[p+1],x-a),mix(quays[p+W],quays[p+W+1],x-a),y-b);
          if(Math.abs(r)<7)r=bendField(channels,x+dx,y+dy,w,h,sample(channels,x+dx,y+dy));
        }
        if(survey){
          const {cols,rows,c,s,radius}=survey,a=cols[i],b=rows[j];
          const k=radius*Math.sqrt(2/(1+s*b.sin+c*b.cos*a.cos));
          const u=676+k*b.cos*a.sin,v=512-k*(c*b.sin-s*b.cos*a.cos);
          const blend=clamp(Math.min(u,v,1352-u,1024-v)/12);
          if(blend){
            d=mix(d,sample(survey.coast,u,v,676,512),blend);
            let river=sample(survey.rivers,u,v,676,512);
            surveyed=mix(surveyed,river,blend);
            if(Math.abs(river)<7){
              const east=u+dx,north=v+dy;
              river=bendField(survey.rivers,east,north,676,512,sample(survey.rivers,east,north,676,512));
            }
            r=mix(r,river,blend);
            if(bedIndex>=0&&(art.bed[bedIndex]>-6||surveyed>-4)){
              const base=art.bed[bedIndex],anchor=art.core[bedIndex];
              const fixed=sample(art.protectedWater,u,v,676,512);
              // Replace abandoned curves, including the strips between the
              // three old Hai tributaries. Keep lakes and other basins intact.
              const reach=Math.max(clamp((base+6)/2.4),clamp((surveyed+4)/2));
              const weight=blend*reach*clamp(-fixed*.72);
              const ripple=.43*noise(x/5,y/4)+.23*noise(x*.52,y*.66)
                +.14*noise(x*.84,y*.93)+.16*clamp(r-base)-.08;
              const line=Math.max(base+ripple,anchor);
              r=mix(r,line,weight);
              surveyed=Math.max(anchor-.1,mix(surveyed,Math.max(line-.17,base-.21),weight));
              if(proof&&fixed>=0)proof[bedIndex]=4;
            }
          }
        }
        // A new cutting only adds water. Use the original shore, brush and
        // lighting pass at both banks, leaving existing deeper water intact.
        if(cut && cut[k>>2]>-5){
          const depth=cut[k>>2];
          const ripple=.28*noise(x/5,y/4)+.16*noise(x*.52,y*.66)+.09*noise(x*.84,y*.93);
          const edge=Math.max(depth-.10,depth+ripple);
          r=Math.max(r,edge);
          surveyed=Math.max(surveyed,depth-.12,edge-.18);
        }
        const speckle=grain(i,j);
        const fine=noise(x/3,y/2);
        const shore=d+.32*fine+.12*speckle;
        if(proof&&bedIndex>=0&&(shore>0||d>0))proof[bedIndex]|=2;
        if(shore>0) {
          rgb[k+3]=0;
          const brush=noise(x/18,y/9), swell=noise(x/74,y/56);
          const depth=Math.max(0,shore*(1+.21*brush+.35*swell));
          const shelf=Math.exp(-depth/26), shallows=Math.exp(-depth/5.4);
          const streak=noise(x/6,y*1.4+3*brush);
          const wave=clamp((streak-.28)*7)*clamp(.36+swell+brush);
          const wash=4*speckle+6*fine+12*brush+15*swell+7*streak+wave*21+current(i,j)*.65;
          const foam=clamp(1.2-shore)*54+clamp(1-Math.abs(depth-3.6))*23;
          rgb[k]=5+11*shelf+48*shallows+wash*.72+foam*.85;
          rgb[k+1]=63+39*shelf+42*shallows+wash+foam*.98;
          rgb[k+2]=73+35*shelf+27*shallows+wash+foam*.94;
        } else {
          // Raise chroma in midtones while protecting pale snow and dark
          // crevices. Ochre highlights and green canopies retain separate hues.
          const ink=.30*rgb[k]+.59*rgb[k+1]+.11*rgb[k+2];
          const tone=clamp((230-ink)/55)*clamp(ink/64);
          const sun=tone*(-8+.13*(ink-112));
          for(let c=0;c<3;c++)rgb[k+c]+=sun-tone*(rgb[k+c]-ink)*.08;
          // Retain the painted surface up to the bank.
          const edge=clamp((shore+2.2)/1.76);
          const shadow=clamp(1-Math.abs(shore+.52)*2);
          const value=4*speckle-shadow*60;
          rgb[k]=mix(rgb[k],207,edge)+value;
          rgb[k+1]=mix(rgb[k+1],187,edge)+value;
          rgb[k+2]=mix(rgb[k+2],148,edge)+value;
          // Slate shadows stay distinct from the deep blue of narrow streams.
          rgb[k]=Math.max(rgb[k],rgb[k+2]-21);
        }
        const cell=Math.floor(y)*W+Math.floor(x);
        const crop=grainBelt[cell];
        const dryGround=steppe[cell];
        if(shore<=0){
          // Break up the foot of each long ridge with the smaller, craggy
          // forest brush. Sample continuously in world space, never per tile.
          const band=terrain[3].density[cell];
          if(band>.12||seat>0){
            // Use the wrapped, upright paintings for both dry layers. A
            // reflected texture here would invert villages and duplicate peaks.
            const u=i+187+Math.round(32*noise(x/19,y/31));
            const v=j+79+Math.round(17*noise(y/12,x/27));
            const forest=terrain[3],floor=terrain[4];
            const grove=4*((v%forest.th)*forest.tw+u%forest.tw);
            const field=4*((v%floor.th)*floor.tw+u%floor.tw);
            const cliff=clamp((rgb[k]-rgb[k+1]+2)/27)*clamp((rgb[k]-90)/70);
            const patch=noise(x/15,y/9)+.45*noise(x/5,y/4)+.12*fine;
            const trees=clamp((band-.12)*1.7)*clamp(.43+patch*3.4)*(1-.92*cliff);
            // A low terrace above the water line around fortified sites.
            const meadow=clamp((seat-.13)*1.95+patch*.91)*clamp(seat*6);
            for(let c=0;c<3;c++){
              const canopy=mix(rgb[k+c],forest.px[grove+c],trees);
              rgb[k+c]=mix(canopy,floor.px[field+c],meadow*(.92-.73*crop));
            }
          }
          // Blue-green shadow, yellow-green canopy and sunlit ochre fields.
          const lum=rgb[k]*.3+rgb[k+1]*.59+rgb[k+2]*.11;
          const wood=clamp((rgb[k+1]-rgb[k+2])/35)*clamp((215-lum)/60);
          const dark=clamp((122-lum)/95),gold=clamp((lum-93)/70);
          rgb[k]+=wood*(14*gold-12*dark);
          rgb[k+1]+=wood*(6+7*gold-3*dark);
          rgb[k+2]+=wood*(7+12*dark-14*gold);
        }
        if(wide&&shore<=0){
          const l=.3*rgb[k]+.59*rgb[k+1]+.11*rgb[k+2];
          const warm=clamp((l-60)/94),sun=clamp((220-l)/60);
          if(crop>0){
            // Keep tree shadows dark and the hedges green between fields.
            const ears=crop*warm*sun*clamp((rgb[k]-rgb[k+1]+21)/36);
            rgb[k]+=ears*29;rgb[k+1]+=ears*8;rgb[k+2]-=ears*13;
          }
          if(dryGround>0){
            const grass=noise(x/24,y/14)+.48*noise(x/11,y/7);
            const dry=dryGround*clamp(.71+fine*.28+grass*.72)*clamp(.28-r*.22)*sun;
            const grit=noise(x/8,y/5)*14+speckle*6;
            rgb[k]=mix(rgb[k],l+14+warm*17+grit,dry);
            rgb[k+1]=mix(rgb[k+1],l+2+warm*6+grit,dry);
            rgb[k+2]=mix(rgb[k+2],l+4-warm*51+grit,dry);
          }
          if(valley[cell]>0){
            // Thin, discontinuous layers of air behind sunlit slopes.
            const air=valley[cell]*clamp(.6+noise(x/15,y/3)+fine*.27)*.4*(1-seat);
            rgb[k]=mix(rgb[k],151,air);rgb[k+1]=mix(rgb[k+1],183,air);rgb[k+2]=mix(rgb[k+2],202,air);
          }
        }
        if(r>-4.4&&d<=0){
          // Broken tree line above a recessed bank, sun-facing rock ledges,
          // wet gravel and shallows, on both sides of every channel.
          const stone=noise(x*1.57,y*2.1),tuft=noise(x*.73,y*1.08);
          const ledge=noise(x*.32,y*.47),reed=noise(x*2.7,y*1.8);
          const chip=noise(x*3.6+fine,y*3.2+tuft);
          const bend=r+clamp(1-r*1.8)*(.47*tuft+.23*stone+.085*speckle+.39*ledge+.16*chip);
          // Anchor the wet core and the dry divide before downsampling.
          // Let the bank meander freely in the strip between the two.
          const inner=Math.min(.49,surveyed+.21-1.35*clamp(-surveyed*2));
          const outer=Math.max(-.84,surveyed*1.5+.8);
          const lip=Math.min(outer,Math.max(inner,bend));
          if(proof&&bedIndex>=0&&lip>=0)proof[bedIndex]|=1;
          // Scatter in world space along the actual cut bank, including the
          // campaign survey. The delta uses reeds, gorges get exposed rock.
          if(!(i%4)&&!(j%4)&&lip<-.46&&lip>-1.62&&grain(i+37,j)<-.451){
            const crag=rolling(Math.floor(x),Math.floor(y))>325;
            const kind=grain(i,j+5)+.5;
            const rocky=crag||dryGround>.46;
            fringe.push([i,j,kind<(rocky?.64:.2)?2:kind<.74?3:kind<.87?0:1]);
          }
          const side=noise(x/10,y/8);
          const bluff=clamp(.51+side+ledge*.52);
          const grove=4*(reflect(2*j)*608+reflect(2*i+Math.round(6*fine)));
          const leaf=thicket[grove+1];
          const shelf=.13+1.13*bluff+.78*tuft+.39*reed+seat*(.38+.37*stone);
          const slope=clamp((lip+shelf)*6.1)*clamp(.85+ledge+.92*stone+.51*tuft+chip*.4);
          const shadow=clamp(1-Math.abs(lip+shelf+.14)*2.4);
          const shrub=clamp(1-Math.abs(lip+shelf+.96)*.49)*clamp(.64+tuft+reed+leaf/310);
          const sun=clamp(.46+stone*1.32+tuft+ledge*.7);
          // Use the painted outcrops for facets above the waterline.
          // The darkest side of each ledge is just below its lit rim.
          const rock=4*(reflect(j+Math.round(3*tuft))*608+reflect(i+Math.round(4*fine)));
          const facets=thicket[rock]*.37+thicket[rock+1]*.41-74;
          const clay=19*tuft+16*ledge+stone*42+34*sun+18*speckle-42*shadow
            +seat*(11+31*reed+11*sun)+facets*.98+chip*38;
          // A broken ochre rim, dark wet stone below and a fine bright
          // thread of foam. The edge stays within the surveyed channel.
          const water=clamp(.52+lip*7.5),deep=clamp(lip*.49);
          const shoreLight=clamp(1-Math.abs(lip+.31+.09*reed)*6.8)*(17+43*sun);
          const surface=current(i,j)*.71+fine*14+noise(x/7,y/5)*18;
          const wave=noise(x*.59,y*3.6+fine+tuft*.38);
          const ripple=noise(x*1.09+stone*.32,y*6.3+tuft+ledge);
          const glint=clamp((ripple+.32*wave-.28)*9.3);
          const wetEdge=clamp(1-Math.abs(lip+.099)*8.4);
          const foam=clamp(1-Math.abs(lip-.24)*2.46)*clamp(.41+wave+stone+seat*.19);
          const reflected=clamp(1-lip*.85)*clamp(.45+tuft-side+wave);
          const wash=surface+wave*20+foam*83+glint*(24+31*sun)+ripple*12+speckle*6-reflected*38;
          const shallows=clamp(1-lip*.84)*(11+10*tuft);
          rgb[k+3]=255*(1-water);
          const bank=(base,green,rock)=>mix(mix(base,green,shrub)-shadow*11,rock+clay+shoreLight,slope)-28*wetEdge;
          rgb[k]=mix(bank(rgb[k],thicket[grove],109),43-23*deep+wash*.93+shallows,water);
          rgb[k+1]=mix(bank(rgb[k+1],leaf,87),120-36*deep+wash+shallows,water);
          rgb[k+2]=mix(bank(rgb[k+2],thicket[grove+2],57),140-39*deep+wash+shallows*.8,water);
        }
      }
    }
    for(const [i,j,kind] of fringe){
      const {data,width,height}=stamps[kind][Math.floor((grain(j,i)+.5)*4)];
      const flip=grain(i+4,j-3)<0;
      const left=i-x0-(width>>1),top=j-y0-Math.round(height*.84);
      if(left<0||top<0||left+width>final.width||top+height>final.height)continue;
      for(let y=0;y<height;y++)for(let x=0;x<width;x++){
        const p=4*((top+y)*final.width+left+x),s=4*(y*width+(flip?width-1-x:x));
        const alpha=rgb[p+3]*data[s+3]*.92/65025;
        for(let c=0;c<3;c++)rgb[p+c]=mix(rgb[p+c],data[s+c],alpha);
      }
    }

    // Recover brush detail lost when several slopes overlap. Compare two
    // spatial scales in luminance only. Limit both overshoot and the gain
    // on already hard edges. Work in the master, never across a tile edge.
    const stride=final.width,L=new Uint8Array(stride*final.height);
    for(let i=0,k=0;i<L.length;i++,k+=4){
      L[i]=(77*rgb[k]+150*rgb[k+1]+29*rgb[k+2]+128)>>8;
      if(wet)wet[i]=255-rgb[k+3];
      rgb[k+3]=255;
    }
    for(let y=3;y<final.height-3;y++)for(let x=3;x<stride-3;x++){
      const p=y*stride+x,k=4*p,v=L[p];
      const fine=v-(L[p-1]+L[p+1]+L[p-stride]+L[p+stride])*.25;
      const broad=v-(L[p-3]+L[p+3]+L[p-3*stride]+L[p+3*stride])*.25;
      const correction=(fine*.42+broad*.27)/(1+Math.abs(fine)/32+Math.abs(broad)/65);
      const delta=Math.min(15,Math.max(-15,correction));
      for(let c=0;c<3;c++)rgb[k+c]+=delta;
    }
    return final;
  }
  if(geography.canalWindows){
    globalThis.paintCanalWindow=finish;
    return;
  }
  const final=finish(0,0,canvas.width,canvas.height);
  // The full-resolution painting remains available to both tile encoders.
  // Downsample the same pixels for the overview, including banks and quays.
  globalThis.detailMaster=final;
  ctx.putImageData(final,0,0);
  const overview=document.createElement('canvas');
  overview.width=W*3;overview.height=H*3;
  const far=overview.getContext('2d');
  far.imageSmoothingQuality='high';
  far.drawImage(canvas,0,0,overview.width,overview.height);
  canvas.width=canvas.height=1;
  const small=document.createElement('canvas');
  small.width=W;small.height=H;
  const thumb=small.getContext('2d');
  thumb.imageSmoothingQuality='high';
  thumb.drawImage(overview,0,0,W,H);
  return {ridges:counts,preview:small.toDataURL('image/webp',.86).split(',')[1],webp:overview.toDataURL('image/webp',.92).split(',')[1],
          masterPixels:[final.width,final.height],northernPeaks,pixels:[overview.width,overview.height],sea:ocean.reduce((a,b)=>a+b),water:river.reduce((a,b)=>a+b)};
}

// Keep the outpost on the original sheet. Export the three front-facing
// paintings independently so the browser can mipmap them at map scale.
const portraits=['towns/normal','towns/large','axis/giant'].map(key=>'art/map-400-forts/'+key+'.png');
async function towns({source,art}){
  const img=new Image();img.src=source;await img.decode();
  if(img.width!==1254||img.height!==1254)throw Error('Unexpected town sheet');
  const result={};
  for(const [city,url] of Object.entries({...art,outpost:null})){
    const paper=document.createElement('canvas'),ctx=paper.getContext('2d');
    if(url){
      const picture=new Image();picture.src=url;await picture.decode();
      paper.width={normal:512,large:640,giant:768}[city];
      paper.height=Math.round(paper.width*picture.height/picture.width);
      ctx.imageSmoothingQuality='high';
      ctx.drawImage(picture,0,0,paper.width,paper.height);
    }else{
      paper.width=504;paper.height=352;
      ctx.drawImage(img,688,765,504,352,0,0,504,352);
    }
    result['assets/map-fort-'+city+'.webp']=paper.toDataURL('image/webp',.94).split(',')[1];
  }
  return result;
}

async function main() {
  const browser=await chromium.launch({channel:'chromium'});
  try {
    const page=await browser.newPage();
    const data=name=>'data:image/png;base64,'+read(name).toString('base64');
    const layer=JSON.parse(read(extra));
    if(layer.sha256!==sha(read(atlas))||Object.entries(layer.inputs).some(([name,sum])=>sha(read(name))!==sum))throw Error('Rebuild atlas water');
    const {webp,preview,...stats}=await crop(page,background);
    const output=Buffer.from(webp,'base64');
    const fallback=Buffer.from(preview,'base64'),low='assets/map-geographic-preview.webp';
    if(process.argv.includes('--check')){
      if(!fallback.equals(read(low)))throw Error('Stale map preview');
    }else fs.writeFileSync(path.join(root,low),fallback);
    const art=Object.fromEntries(portraits.map(key=>[path.basename(key,'.png'),data('../'+key)]));
    const sprites=await page.evaluate(towns,{source:data(forts),art});
    const townsByName={};
    for(const [name,encoded] of Object.entries(sprites)){
      const bytes=Buffer.from(encoded,'base64');
      if(bytes.length>512*1024||bytes.toString('ascii',8,12)!=='WEBP')throw Error('Invalid town texture');
      townsByName[name]=sha(bytes);
      if(process.argv.includes('--check')){
        if(!bytes.equals(read(name)))throw Error('Outdated town texture '+name);
      }else fs.writeFileSync(path.join(root,name),bytes);
    }
    if(output.toString('ascii',8,12)!=='WEBP' || output.length>16*1024*1024) throw Error('Invalid map format or size');
    const campaign=JSON.parse(read('data/campaigns/200-01.json'));
    const positions=campaign.cities.map(c=>[c.id,c.position,campaign.city_coordinates[c.id].map(v=>Math.round(v*1e6))]);
    const anchors=sha(JSON.stringify(positions)+'\n');
    const record={schema:'regional-map-v2',chromium:browser.version(),...stats,anchors,preview:sha(fallback),forts:townsByName,
      portraits:Object.fromEntries(portraits.map(key=>[key,sha(read('../'+key))])),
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
module.exports={paint};
if(require.main===module)main().catch(error=>{console.error(error);process.exitCode=1;});
