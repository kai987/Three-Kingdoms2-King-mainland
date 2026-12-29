// Use native square extractions. Only the separate painted lacquer board and
// pearl samples use scale changes, following the accepted three-ruler set.
'use strict';
const fs=require('node:fs'),path=require('node:path'),sharp=require('sharp');
const assert=require('node:assert/strict');
const {root,ids,base,original,hash}=require('./scope.cjs');
const {regalia}=require('../art45/assemble.cjs');
const docs='docs/verification/art46/',out=root+'work/';
const src=process.env.ART46_INPUT||root+'input';
const side=1080;
const coral=new Set([599,1250,1254,1258,1264]);
// Trace the hair behind the pin down to the temples on the unmirrored
// 1024-wide studies. A single oval left beads on the hair in oblique views.
const hairlines={
  4:'M428 245 Q338 280 350 419 V496 H660 V245Z',
  7:'M453 264 Q343 300 351 440 V496 H681 V428 Q672 308 587 285 V264Z',
  11:'M436 240 Q351 280 362 410 V496 H666 V240Z',
  12:'M444 220 Q363 246 364 394 V496 H660 V220Z',
  599:'M430 228 H573 V251 C646 277 696 372 695 434 V496 H430Z',
  645:'M437 241 Q332 275 339 409 V496 H675 V427 Q669 306 565 261 V241Z',
  1200:'M432 258 Q349 316 359 416 V496 H663 V258Z',
  1243:'M444 236 H576 V258 C641 285 696 357 696 427 V496 H444Z',
  1247:'M449 249 Q331 302 334 444 V496 H691 V441 Q690 313 573 277 V249Z',
  1250:'M421 241 H571 V258 Q678 311 673 439 V496 H421Z',
  1254:'M411 270 C345 299 314 350 315 451 V496 H665 V270Z',
  1258:'M430 252 Q324 290 338 436 V496 H665 V431 Q660 301 580 274 V252Z',
  1261:'M433 262 Q349 313 347 431 V496 H664 V262Z',
  1264:'M429 238 H575 V263 Q687 316 687 427 V496 H429Z',
  1266:'M432 259 Q337 303 341 427 V496 H668 V259Z'
};
// Limit the pin occlusion to its actual painted ends in each study.
const pins={
  4:[352,633],7:[362,679],11:[373,646],12:[362,632],599:[354,653],
  645:[358,652],1200:[364,663],1243:[368,648],1247:[364,659],1250:[359,644],
  1254:[324,653],1258:[344,660],1261:[353,642],1264:[375,652],1266:[357,629]
};
function headdress(i,params){
 // Coordinates of the hand-painted supporting cap at 1024px working width.
 // Merely fitting the board to the bun would conceal the gold relief.
 const [x,y,w,pin,turn,drop]=params;
 const left=x-w,right=x+w;
 const a=[turn,turn? -57:-55],u=[Math.round(182-.36*Math.abs(turn)),Math.round(turn*.13)];
 const seat='M'+left+' '+(y+20)+' Q'+(x-w*.92)+' '+(y-6)+' '+x+' '+y+' Q'+(right-6)+' '+(y-6)+' '+right+' '+(y+20)+' V'+(pin+15)+' H'+left+'Z';
 assert(hairlines[i],'missing rear silhouette '+i);
 const hair=hairlines[i]+' M'+left+' '+(y+14)+'V'+pin+'H'+right+'V'+(y+14)+'Z';
 return {c:[x,y-5],a,u,seat,hair,pin:[pin,...pins[i]],drop,coral:coral.has(i)};
}
// Keep original brushwork outside the two narrow strips repainted by the artist.
async function yuanPin(bytes,row){
 const name='yuan-side-repair';
 const donor=fs.readFileSync(path.join(src,name+'.png'));
 const record=JSON.parse(fs.readFileSync(path.join(src,name+'.json')));
 assert.equal(record.sha256,hash(donor));
 assert.deepEqual(record.inputs,[row.input]);
 row.repair=record.sha256;
 const stencil=Buffer.from('<svg width="1254" height="1254"><path fill="white" d="M376 247H460L463 351L468 539L472 648H397L389 480Z M790 269H865L861 611H797L787 482L792 350Z"/></svg>');
 const alpha=await sharp(stencil).blur(4).png().toBuffer();
 const piece=await sharp(donor).composite([{input:alpha,blend:'dest-in'}]).png().toBuffer();
 return sharp(await sharp(bytes).composite([{input:piece}]).png().toBuffer());
}
async function assemble(mode,subset){
 const preview=mode==='--preview',install=mode==='--install';
 assert(preview||install||mode==='--check');
 const plan=JSON.parse(fs.readFileSync(docs+'plan.json'));
 const manifest={},thumbs={};
 const installed=require('../../docs/verification/art46/installed.json');
 const legacy=require('../../docs/verification/art46/thumbs.json');
 fs.mkdirSync(out,{recursive:true});
 const save=(file,data,before,previous)=>{
  if(preview)return;
  const now=fs.readFileSync(file);
  if(install&&!now.equals(data)&&[before,previous].includes(hash(now)))fs.writeFileSync(file,data);
  else assert(now.equals(data),file);
 };
 for(const i of ids){
  if(preview&&(!plan[i]||subset.length&&!subset.includes(String(i))))continue;
  const {source,left,top,contour,cap}=plan[i],b=base[i],file='game/'+b.path;
  const bytes=fs.readFileSync(path.join(src,source+'.png'));
  const {width:native,height}=await sharp(bytes).metadata();
  assert(native===height&&native>=side,i+' non-native');
  const record=JSON.parse(fs.readFileSync(path.join(src,source+'.json')));
  assert.equal(hash(bytes),record.sha256);
  assert.equal(record.name,String(source));
  assert(record.refs.includes('build/art46/ref/'+i+'.png'));
  for(const [j,f] of record.refs.entries()){
   assert(f.startsWith(root));
   assert.equal(hash(fs.readFileSync(path.join(src,'..',f.slice(root.length)))),record.inputs[j],f);
  }
  const row=manifest['/'+b.path]={id:i,key:b.key,group:b.group,source,input:record.sha256,old:hash(original(file)),native,left,top,side,mirror:b.mirror,topOfHat:contour};
  assert.equal(!!cap,b.group.toLowerCase().includes('royal'),i+' crown');
  const art=i===1199?await yuanPin(bytes,row):cap?await regalia(bytes,headdress(i,cap),row):sharp(bytes);
  if(cap)row.material=coral.has(i)?'coral':'jade';
  row.topOfHat-=top;
  const data=await art.extract({left,top,width:side,height:side}).removeAlpha().webp({quality:96,effort:5,smartSubsample:true}).toBuffer();
  row.sha=hash(data);
  fs.writeFileSync(out+i+'.webp',data);
  if(!preview)assert(row.topOfHat>=54&&row.topOfHat<=108,i+' headroom '+row.topOfHat);
  save(file,data,row.old,cap&&installed['/'+b.path]?.sha);
  if(!/^assets\/court\/rulers\/(imperial\/)?[^/]+\.webp$/.test(b.path))continue;
  const thumb=path.join(path.dirname(file),'thumb',path.basename(file));
  const small=await sharp(data).resize(176).webp({quality:93,effort:5,smartSubsample:true}).toBuffer();
  thumbs[thumb]={id:i,old:hash(original(thumb)),sha:hash(small)};
  save(thumb,small,thumbs[thumb].old,cap&&legacy[thumb]?.sha);
 }
 if(!preview){
  assert.equal(Object.keys(thumbs).length,120);
  assert.equal(Object.keys(manifest).length,183);
  for(const [name,data] of Object.entries({installed:manifest,thumbs})){
   const f=docs+name+'.json';
   if(install)fs.writeFileSync(f,JSON.stringify(data,null,2)+'\n');
   else assert.deepEqual(data,JSON.parse(fs.readFileSync(f)));
  }
 }else fs.writeFileSync(root+'preview.json',JSON.stringify(manifest,null,2)+'\n');
 console.log(mode,Object.keys(manifest).length,'portraits,',Object.keys(thumbs).length,'legacy thumbnails');
}
if(require.main===module)assemble(process.argv[2],process.argv.slice(3)).catch(e=>{console.error(e);process.exitCode=1});
module.exports={headdress};
