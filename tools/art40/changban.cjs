'use strict';
const sharp = require('sharp');
const path = require('node:path');
const {execFileSync} = require('node:child_process');

// Restore the actual dragon, blade and engraved silver shaft from the old cover.
// The shaft below the fist uses a second unobstructed length of the same pole.
async function silver() {
  const old=execFileSync('git',['show','b0fb8a1ee17540b07b8ee4eb98a9aea8e7c6cb81:game/assets/loading/history/changban.webp']);
  const metal=await sharp(old).extract({left:1390,top:0,width:100,height:370}).png().toBuffer();
  const shape=`M71.5 19 Q54 53 49 112 Q57 120 54 136 L51 144 Q40 151 48 162
    L40 171 L36 180 L43 188 L53 183 L50 193 Q22 205 42 222 L39 235
    L41 251 L33.7 358 Q45 364 56.5 355 L64 251 L67 226 L72 220 L69 208
    L76 186 L81 177 L75 165 L73 156 L69 146 L66 137 Q66 116 75 113
    Q81 68 71.5 19 Z`;
  const layer=Buffer.from(`<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="860" height="900" viewBox="1240 0 430 450">
    <defs>
      <image id="metal" width="100" height="370" xlink:href="data:image/png;base64,${metal.toString('base64')}"/>
      <clipPath id="point"><path d="${shape}"/></clipPath>
      <clipPath id="pole"><path d="M42 252 L65 252 L57 360 L32 360Z"/></clipPath>
      <clipPath id="hand"><path d="M1245 386 L1342 295 L1349 314 L1357 323 L1273 408 L1260 402Z"/></clipPath>
    </defs>
    <g transform="translate(1367 283) rotate(37.4) scale(1 .947) translate(-45 -363)">
      <use xlink:href="#metal" clip-path="url(#point)"/>
    </g>
    <defs><linearGradient id="fall" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="white" stop-opacity=".4"/><stop offset=".3" stop-color="white"/><stop offset=".58" stop-color="white"/><stop offset=".89" stop-color="white" stop-opacity="0"/></linearGradient><mask id="tail"><rect x="1240" y="300" width="140" height="111" fill="url(#fall)"/></mask></defs>
    <g clip-path="url(#hand)" mask="url(#tail)">
      <use transform="translate(1346 309) rotate(37.6) scale(1 1.18) translate(-54 -252)" xlink:href="#metal" clip-path="url(#pole)"/>
    </g>
  </svg>`);
  return sharp(layer).resize(430,450).png().toBuffer();
}

// Register the repainted point to the original shaft as one rigid piece.
// Keep the fist and everything below it on the original layer.
async function assembleSpear(dir) {
  const base = path.join(dir, 'hero-changban.png');
  const {data, info} = await sharp(path.join(dir, 'point-changban.png'))
    .extract({left:1152, top:0, width:450, height:260})
    .rotate(-2.25, {background:'#00000000'}).png().toBuffer({resolveWithObject:true});
  const left = 1432 - Math.round(info.width/2), top = 137 - Math.round(info.height/2);
  const mask = Buffer.from(`<svg width="${info.width}" height="${info.height}" viewBox="${left} ${top} ${info.width} ${info.height}">
    <path fill="white" d="M1230 110 L1400 87 L1490 17 L1649 10 L1649 95 L1510 192 L1426 246 L1386 224 L1400 217 L1342 226 L1230 213 Z"/>
  </svg>`);
  const edge = await sharp(mask).blur(4).png().toBuffer();
  const input = await sharp(data).composite([{input:edge,blend:'dest-in'}]).png().toBuffer();
  return sharp(base).composite([{input,left,top},{input:await silver(),left:1240,top:0}]).removeAlpha().png().toBuffer();
}
module.exports = {assembleSpear};

// Zhang Fei: a rigid pole through both hands, with a deliberately serpentine
// steel blade. Keep the people, horse, bridge and pursuing riders untouched.
async function assembleSnake(dir){
  const {data,info}=await sharp(path.join(dir,'snake-134.png'))
    .resize(520).rotate(-4.3,{background:'#00000000'}).png().toBuffer({resolveWithObject:true});
  const left=1126,top=119;
  const mask=Buffer.from(`<svg width="${info.width}" height="${info.height}" viewBox="${left} ${top} ${info.width} ${info.height}">
   <path fill="white" d="M1160 319 L1330 277 L1460 213 L1648 193 L1649 294 L1577 306 L1450 348 L1400 364 L1316 429 L1210 455 L1160 445Z"/>
  </svg>`);
  const edge=await sharp(mask).blur(7).png().toBuffer();
  const input=await sharp(data).composite([{input:edge,blend:'dest-in'}]).png().toBuffer();
  return sharp(path.join(dir,'record-134.png')).composite([{input,left,top}]).removeAlpha().png().toBuffer();
}
module.exports.assembleSnake=assembleSnake;
