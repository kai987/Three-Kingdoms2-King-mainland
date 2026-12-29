// Restore formal regalia with the same source-pixel geometric model as 5.64.
// Front edge, rear edge, visible rear silhouette, front drop. Rear is 3/4 length.
const sharp=require('sharp'),fs=require('node:fs'),assert=require('node:assert/strict');
const {ornaments}=require('../map-564/art.cjs');
const b='build/turn25/';
const rows={
 t01:['jade',[265,139,491,122],[743,164,963,143],'M742 160L744 268Q790 288 818 410H980V128Z',269],
 t02:['coral',[774,184,1007,196],[263,219,483,242],'M235 200H483V305Q398 345 388 491H235Z',274],
 t03:['jade',[357,121,957,123],[275,143,792,151],'M248 129H435V271Q403 290 397 360H248Z',184],
 t04:['jade',[412,155,842,155],[442,338,811,338],'M405 323H507V345Q417 381 406 531H405Z M750 330H868V531H845Q836 393 750 345Z',322],
 t05:['jade',[328,121,870,121],[381,239,811,239],'M336 229H486V289Q390 323 375 477H336Z M717 228H859V477H832Q810 330 719 290Z',288],
 t06:['jade',[339,107,913,107],[370,192,882,192],'M332 182H489V227Q410 258 394 374H332Z M762 185H916V383H860Q850 265 762 225Z',211],
};
(async()=>{
 fs.mkdirSync(b+'ceremony',{recursive:true});
 const chips=[];
 for(const [key,spec] of Object.entries(rows).sort()){
  const path=b+'raw/'+key+'.png',dest=b+'ceremony/'+key+'.png';
  const meta=await sharp(path).metadata();
  assert.equal(meta.width,1254);assert.equal(meta.height,1254);
  const svg=ornaments(1254,...spec);
  assert.equal(svg.toString().match(/fill="url\(#bead\)"/g).length,288);
  await sharp(path).composite([{input:svg}]).png().toFile(dest);
  const i=chips.length;
  chips.push({input:await sharp(dest).resize(380).png().toBuffer(),left:i%3*380,top:Math.floor(i/3)*380});
 }
 await sharp({create:{width:1140,height:760,channels:3,background:'#102522'}}).composite(chips).jpeg({quality:95}).toFile('docs/verification/turn25/ceremony.jpg');
})().catch(e=>{console.error(e);process.exitCode=1;});
