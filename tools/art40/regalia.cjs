// Both loose strings and the plates were painted separately. Position in source
// pixels, before either WebP export. Rear clips follow the silhouette of the hair.
'use strict';
const sharp = require('sharp');
const path = require('node:path');
const assert = require('node:assert/strict');
const boards = {
  20:  [[1292,75,1347,59,91], [1419,133,1463,123,84,[134,137,140,145,150,155,162,172,181,201,217,220]]],
  154: [[969,125,1012,137,78], [855,166,900,178,73,[250,250,250,250,250,250,250,225,209,200,194,184]]],
  163: [[1072,103,1101,112,58], [953,133,982,141,55]],
  188: [[1233,182,1285,163,104], [1376,208,1416,197,88,[222,230,235,240,245,251,258,266,277,296,300,300]]]
};
async function assemble(dir,n) {
  const scale = 4;
  const [front,rear] = boards[n];
  const left = Math.min(front[0],rear[0])-4, top = Math.min(front[1],front[3],rear[1],rear[3])-2;
  const width = Math.max(front[2],rear[2])-left+5;
  const height = Math.max(...[front,rear].map(r=>Math.max(r[1],r[3])+r[4]))-top+2;
  const strip = await sharp(path.join(dir,'ornament.png'))
    .extract({left:n===188?735:224,top:0,width:66,height:1517}).png().toBuffer();
  const silk = await sharp(strip).extract({left:31,top:0,width:4,height:70}).png().toBuffer();
  const layers = [];
  for (const row of [rear,front]) {
    const [x0,y0,x1,y1,length,clip] = row;
    const gap = (x1-x0)/11;
    const w = Math.round(scale*Math.min(length*.0435,gap*.85));
    const string = sharp(strip).resize(w,length*scale,{fit:'fill'});
    if(row===rear)string.linear([.81,.81,.81,1],[0,0,0,0]);
    const input = await string.png().toBuffer();
    for(let i=0;i<12;i++){
      const x = Math.round((x0-left+gap*i)*scale-w/2);
      const y = Math.round((y0-top+(y1-y0)*i/11)*scale);
      const h = clip ? Math.min(length*scale,(clip[i]-top)*scale-y) : length*scale;
      assert(h>0 && w<gap*scale);
      // Preserve the painted thread when it would be smaller than one sample.
      const cord = await sharp(silk).resize(3,h,{fit:'fill'}).png().toBuffer();
      layers.push({left:x+Math.round((w-3)/2),top:y,input:cord});
      layers.push({left:x,top:y,input:h===length*scale?input:
        await sharp(input).extract({left:0,top:0,width:w,height:h}).png().toBuffer()});
    }
  }
  assert.equal(layers.length,48);
  const group = await sharp({create:{width:width*scale,height:height*scale,channels:4,background:'#00000000'}})
    .composite(layers).png().toBuffer();
  const input = await sharp(group).resize(width,height).png().toBuffer();
  return sharp(path.join(dir,'base-'+n+'.png')).composite([{left,top,input}]).removeAlpha().png().toBuffer();
}
module.exports = {boards,assemble};
