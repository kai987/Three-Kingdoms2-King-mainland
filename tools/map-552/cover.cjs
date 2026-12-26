'use strict';
// Package the approved local redraw into both existing cover editions, from
// the same unmodified source on each run. No cumulative WebP recompression.
const fs = require('node:fs');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const sharp = require('sharp');
sharp.concurrency(1);
const original = '927001501e7076d165a7520baa4e341199af9829';
const base = 'game/assets/loading/history/';
const dir = 'build/m552/';
const name = 'record-106.webp';
const redraw = 'docs/verification/map-552/crown.png';
const clip = n => Math.max(0, Math.min(1, n));
async function pack(folder, width, height) {
  const raw = {width, height, channels: 3};
  const file = folder + name;
  const source = execFileSync('git', ['show', original + ':' + base + file], {maxBuffer: 8 << 20});
  const image = sharp(source);
  const meta = await image.metadata();
  assert.deepEqual([meta.width, meta.height, meta.channels], [width, height, 3]);
  const pixels = await image.raw().toBuffer();
  const sx = width / 3840, sy = height / 2160;
  const left = Math.round(2310 * sx), top = Math.round(390 * sy);
  const w = Math.round(512 * sx), h = Math.round(512 * sy);
  const patch = await sharp(redraw).removeAlpha().resize(w, h, {fit:'fill'}).raw().toBuffer();
  // Feather inside the original crop. Leave the adjoining staff, incense
  // burner, lower robe and steps in their original positions.
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const u = x / sx, v = y / sy;
      const edge = clip(Math.min(u - 83, 423 - u, v - 59, 406 - v) / 41);
      const a = edge * edge * (3 - 2 * edge);
      const i = ((top + y) * width + left + x) * 3, j = (y * w + x) * 3;
      for (let k = 0; k < 3; k++) pixels[i+k] = Math.round(pixels[i+k] * (1 - a) + patch[j+k] * a);
    }
  }
  fs.mkdirSync(dir + folder, {recursive:true});
  if (folder) await sharp(source).extract({left, top, width:w, height:h}).png().toFile(dir+'crown-reference.png');
  await sharp(pixels, {raw}).webp({quality:95, effort:5, smartSubsample:true}).toFile(dir + file);
  const result = sharp(dir + file);
  const decoded = await result.raw().toBuffer();
  let diff = 0;
  for (let i = 0; i < decoded.length; i++) diff += Math.abs(decoded[i] - pixels[i]);
  // Outside the crop, pixels still contains the original. Summing the full
  // frame's error strictly bounds the average outside it.
  const bound = diff / ((width * height - w * h) * 3);
  assert.ok(bound <= 3);
  console.log(file, width, height, 'outside MAE <=', bound.toFixed(4));
  await sharp(dir + file).extract({left,top,width:w,height:h}).png().toFile(dir + folder + 'detail.png');
}
(async()=>{
  await pack('4k/', 3840, 2160);
  await pack('', 1672, 941);
})().catch(e=>{console.error(e);process.exitCode=1});
