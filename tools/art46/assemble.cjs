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
function headdress(i,params){
 // Coordinates of the hand-painted supporting cap at 1024px working width.
 // Merely fitting the board to the bun would conceal the gold relief.
 const [x,y,w,pin,turn,drop]=params;
 const left=x-w,right=x+w;
 const a=[turn,turn? -57:-55],u=[Math.round(182-.36*Math.abs(turn)),Math.round(turn*.13)];
 const seat='M'+left+' '+(y+20)+' Q'+(x-w*.92)+' '+(y-6)+' '+x+' '+y+' Q'+(right-6)+' '+(y-6)+' '+right+' '+(y+20)+' V'+(pin+15)+' H'+left+'Z';
 const hair='M'+left+' '+(y+14)+'V'+pin+' Q'+(left-74)+' '+(pin+38)+' '+(left-87)+' 454H'+(right+87)+' Q'+(right+75)+' '+(pin+38)+' '+right+' '+pin+'V'+(y+14)+'Z';
 return {c:[x,y-5],a,u,seat,hair,pin:[pin,x-w-112,x+w+112],drop,coral:coral.has(i)};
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
 fs.mkdirSync(out,{recursive:true});
 const save=(file,data,before)=>{
  if(preview)return;
  const now=fs.readFileSync(file);
  if(install&&hash(now)===before)fs.writeFileSync(file,data);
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
  save(file,data,row.old);
  if(!/^assets\/court\/rulers\/(imperial\/)?[^/]+\.webp$/.test(b.path))continue;
  const thumb=path.join(path.dirname(file),'thumb',path.basename(file));
  const small=await sharp(data).resize(176).webp({quality:93,effort:5,smartSubsample:true}).toBuffer();
  thumbs[thumb]={id:i,old:hash(original(thumb)),sha:hash(small)};
  save(thumb,small,thumbs[thumb].old);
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
