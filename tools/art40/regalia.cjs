// Geometry is specified on the 512px painted head studies. Each short rim is
// the same distance from the centre of the supporting cap. The rear curtain
// passes behind the hair. Only the final composite is reduced to scene scale.
'use strict';
const sharp = require('sharp');
const path = require('node:path');
const {mount} = require('./mounts.cjs');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const revision = 'e7edbcbd575963f892439928db1039410f2ed74b';
const studies = {
  // source crop, tile, contact, half length toward forehead, half width, drop, hair occlusion
  'record-004': {crop:[1193,103,256],tile:0,c:[263,162],a:[-152,24],u:[44,-20],drop:165,hair:'M286 230 Q360 252 366 390 L268 390Z'},
  'record-062': {crop:[760,113,240],tile:1,c:[228,159],a:[149,45],u:[43,-10],drop:160},
  'record-068': {crop:[1008,0,416],tile:2,c:[228,116],a:[147,-38],u:[46,16],drop:168,coral:true},
  'record-106': {crop:[1035,177,184],tile:3,c:[210,200],a:[102,-22],u:[54,14],drop:133,hair:'M227 248 Q171 259 161 327 L159 420 L245 444Z'},
  'spring-town': {crop:[1312,68,248],tile:4,c:[335,139],a:[-119,-29],u:[47,-17],drop:153},
  'record-143': {crop:[1262,0,218],tile:5,c:[239,175],a:[-133,66],u:[38,6],drop:149,hair:'M302 222 Q402 269 426 360 L280 320Z'},
  ganlu: {crop:[1288,37,328],tile:6,c:[276,207],a:[-94,-79],u:[45,6],drop:132,coral:true},
  'record-020': {crop:[1244,13,264],tile:7,c:[295,126],a:[-113,-55],u:[51,-16],drop:167,
    hair:'M308 202 Q384 226 401 288 Q420 339 381 426 L260 426Z'},
  'record-154': {crop:[816,72,246],tile:8,c:[226,137],a:[121,-44],u:[46,15],drop:148,
    hair:'M202 219 Q126 249 137 349 L167 412 L290 402Z'},
  'record-163': {crop:[912,6,234],tile:9,c:[225,218],a:[134,-46],u:[39,13],drop:141},
  'record-188': {crop:[1194,80,286],tile:10,c:[261,170],a:[-131,-39],u:[47,-16],drop:166,coral:true,
    hair:'M283 233 Q364 247 366 321 L351 430 L252 452Z'}
};
// Tile 6 is required to reproduce the archived references, but the game
// uses the moving strands in ganlu.cjs instead of this static study.
const boards = Object.fromEntries(Object.entries(studies).filter(([id])=>id!=='ganlu'));
const prior = id=>execFileSync('git',['show',revision+':game/assets/loading/'+
  (id==='spring-town'?'refined/':'history/')+id+'.webp'],{maxBuffer:8<<20});
function background(dir,id){
  const {tile}=studies[id];
  if(tile===0)return path.join(dir,'support-emperor.png');
  if(tile<7)return prior(id);
  return path.join(dir,'base-'+Number(id.slice(-3))+'.png');
}
// Reconstruct the two reference sheets supplied to the image editor.
async function sheet(dir,index) {
  const layers=[];
  for(const [id,{tile,crop}] of Object.entries(studies)){
    if(Math.floor(tile/6)!==index)continue;
    const [left,top,w]=tile?crop:[1352,0,320];
    const input=await sharp(tile?background(dir,id):prior(id))
      .extract({left,top,width:w,height:w}).resize(512).png().toBuffer();
    layers.push({input,left:tile%3*512,top:Math.floor(tile%6/3)*512});
  }
  return sharp({create:{width:1536,height:1024,channels:3,background:'#dfd7c2'}})
    .composite(layers).png().toBuffer();
}
async function verifySheets(dir){
  for(let i=0;i<2;i++){
    const meta=require(path.resolve(dir,'support-'+i+'.json'));
    assert.equal(createHash('sha256').update(await sheet(dir,i)).digest('hex'),meta.sheetSha256);
  }
}
function rim({c,a,u},side){
  return [-1,1].map(t=>c.map((v,k)=>v+side*a[k]+t*u[k]));
}
const svg=(body,size=512)=>Buffer.from(`<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 512 512">${body}</svg>`);
const scale=2, size=scale*512;
async function panel(dir,b) {
  const [p,q]=rim(b,1),[r,s]=rim(b,-1);
  const points=[p,q,s,r].join(' ');
  const wood=await sharp(path.join(dir,'support-1.png')).extract({left:1025,top:530,width:509,height:490})
    .resize(size,size,{fit:'fill'}).png().toBuffer();
  const edge=[p,q,s,r].map((pt,i,all)=>{
    const next=all[(i+1)%4];
    const shade=pt[1]+next[1]>2*b.c[1];
    return `<path d="M${pt} L${next}" stroke="${shade?'#4e3322':'#97693b'}" stroke-width="7"/>
      <path d="M${pt} L${next}" transform="translate(0,-2)" stroke="${shade?'#9c7748':'#ebc679'}" stroke-width="2"/>`;
  }).join('');
  return sharp(wood).composite([
    {input:svg(`<polygon points="${points}" fill="white"/>`,size),blend:'dest-in'},
    {input:svg(`<g stroke-linecap="round">${edge}</g>`,size)}
  ]).png().toBuffer();
}
// Archived art40 comparison only. Current covers supply art47/strings.cjs.
async function curtain(dir,b,side) {
  const [[x0,y0],[x1,y1]]=rim(b,side);
  const gap=(x1-x0)/11;
  const w=Math.round(scale*Math.min(b.drop*.046,gap*.82));
  const h=Math.round(b.drop*scale*(side < 0 ? .75 : 1));
  const strip=await sharp(path.join(dir,'ornament.png'))
    .extract({left:b.coral?735:224,top:0,width:66,height:1517}).png().toBuffer();
  const silk=await sharp(strip).extract({left:31,top:0,width:4,height:70}).resize(2,h,{fit:'fill'}).png().toBuffer();
  const string=sharp(strip).resize(w,h,{fit:'fill'});
  if(side<0)string.linear([.82,.82,.82,1],[0,0,0,0]);
  const input=await string.png().toBuffer(), layers=[];
  for(let i=0;i<12;i++){
    const x=Math.round((x0+gap*i)*scale),top=Math.round((y0+(y1-y0)*i/11)*scale);
    assert(x>=w/2 && x+w/2<size && top>=0 && top+h<size);
    layers.push({left:x-1,top,input:silk},{left:x-Math.round(w/2),top,input});
  }
  assert.equal(layers.length,24);
  if(side<0 && b.hair)layers.push({input:svg(`<path d="${b.hair}" fill="white"/>`,size),blend:'dest-out'});
  return sharp({create:{width:size,height:size,channels:4,background:'#00000000'}})
    .composite(layers).png().toBuffer();
}
async function assemble(dir,id,strings=curtain,b=boards[id],paint=panel){
  const {tile,crop:[left,top,w]}=b, base=background(dir,id);
  const layers=[];
  if(tile){
    const x=tile%3*512, y=Math.floor(tile%6/3)*512;
    const art=await sharp(path.join(dir,'support-'+Math.floor(tile/6)+'.png'))
      .extract({left:x,top:y,width:512,height:512}).resize(w).png().toBuffer();
    const bottom=[0,444,409,424,443,510,421,247,251,324,288][tile];
    const mask=await sharp(svg(`<rect x="13" y="22" width="487" height="${bottom-22}" fill="white"/>`))
      .blur(8).resize(w).png().toBuffer();
    layers.push({input:await sharp(art).composite([{input:mask,blend:'dest-in'}]).png().toBuffer()});
  }
  const seat=await mount(dir,b,size);
  const regalia=await sharp(await strings(dir,b,-1))
    .composite([{input:await paint(dir,b)},{input:seat},{input:await strings(dir,b,1)}]).png().toBuffer();
  layers.push({input:await sharp(regalia).resize(w).png().toBuffer()});
  return sharp(base).composite(layers.map(l=>({...l,left,top}))).removeAlpha().png().toBuffer();
}
module.exports={boards,rim,assemble,verifySheets,sheet};
