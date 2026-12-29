'use strict';
// Build a separate edition for reviewing entire paintings. Never render a board,
// thread, shadow or bead over a generated face. The PNG is the only art input.
const fs = require('node:fs'), path = require('node:path'), assert = require('node:assert/strict');
const crypto = require('node:crypto'), sharp = require('sharp');
const base = require('../../docs/verification/art37/base.json');
const installed = {...require('../../docs/verification/art45/installed.json'),
                   ...require('../../docs/verification/art46/installed.json')};
const poses = {...require('../../docs/verification/art45/audit.json').portraits,
               ...require('../../docs/verification/art46/audit.json').portraits};
const thumbs = {...require('../../docs/verification/art45/thumbs.json'),
                ...require('../../docs/verification/art46/thumbs.json')};
const style = 'game/assets/loading/history/record-183.webp';
const prev = '000c1ad285cafcbcc3a1f463e4de874e31abe2ae';
const covers = require('../art40/scope.json');
const focus = require('./focus.json');
const ids = [7,1170,11,645,1247,1258,1200,1173,1177,1178,4,12,1243,599,1250,1254,1261,1264,1266];
const ceremonies = ["record-020","record-154","record-062","record-163","record-143","record-004","record-007","record-106","spring-town","record-068","record-188","ganlu"];
const docs = 'docs/verification/art52/';
const out = path.join(process.env.ART52_OUT || 'build/art31/local/covers40/oil52','/');
const input = path.join(process.env.ART52_INPUT || 'build/art52/input','/');
const hash = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const read = f => fs.readFileSync(f);
const settings = {quality:96,effort:5,smartSubsample:true};
const assets = {}, items = [];
function write(f,data) {
  fs.mkdirSync(path.dirname(out+f),{recursive:true});
  fs.writeFileSync(out+f,data);
}
function variant(target,f,data) {
  assert(!assets[target] && target.startsWith('game/assets/'));
  assets[target]={file:f,base:hash(read(target)),sha:hash(data)};
  write(f,data);
}
function source(id,target) {
  // Follow every revision of the subject back to its original game image.
  // Secondary references may show other rulers, e.g. to demonstrate a pose.
  const seen = new Set();
  let file = input+(focus[id]?.source || id), selected;
  while(!seen.has(file)){
    seen.add(file);
    const info=JSON.parse(read(file+'.json')), bytes=read(file+'.png');
    assert.equal(info.id,id);
    assert.equal(info.sha,hash(bytes));
    if(!selected)selected={info,bytes};
    const [first,second]=info.refs;
    assert.equal(second.path,style);
    for(const ref of info.refs) {
      const f=ref.path.replace(/^art52\/input\//,input);
      assert.equal(hash(read(f)),ref.sha);
    }
    if(first.path===target)return selected;
    assert(first.path.startsWith('art52/input/'+id) && first.path.endsWith('.png'));
    file=input+path.basename(first.path,'.png');
  }
  throw Error('Circular painting reference '+id);
}
async function portrait(i) {
  const b=base[i], target='game/'+b.path, id='royal-'+i;
  const src=source(id,target);
  const {info,bytes}=src, {width,height}=await sharp(bytes).metadata();
  assert(width===height && width>=1080 && width===info.width && height===info.height);
  const fit=focus[id], a=installed['/'+b.path];
  assert.equal(a.id,i);
  const [p,q]=a.corners, oldRatio=Math.abs(p[0]-q[0])/a.headWidth;
  const front=Math.abs(poses[i].yaw)<10;
  const left=Math.floor((width-1080)/2);
  const top=Math.max(0,fit.top-83);
  const headroom=fit.top-top;
  assert(headroom>=54 && headroom<=108 && top+1080<=height,id+' crown margin');
  const data=await sharp(bytes).extract({left,top,width:1080,height:1080}).removeAlpha().webp(settings).toBuffer();
  const f=id+'.webp';
  write('before/'+f,read(target));
  variant(target,'after/'+f,data);
  for(const [thumb,entry] of Object.entries(thumbs)) if(entry.id===i){
    const tiny=await sharp(data).resize(176).webp({...settings,quality:93}).toBuffer();
    variant(thumb,'thumb/'+f,tiny);
  }
  const item={id,title:b.name+' · '+b.look,mirror:b.mirror,width,height,left,top,headroom,
    source:info.sha,front,oldRatio:+oldRatio.toFixed(3),strands:fit.strands};
  assert(Number.isInteger(item.strands) && item.strands>0, id+' front strand count');
  if(front) {
    assert.equal(item.strands,12);
    // Compare the horizontal projection of the FRONT rim alone to the
    // temporal hair outline. Never include the side edge or the hairpin.
    const [l,r,L,R]=fit.rim;
    item.ratio=+((r-l)/(R-L)).toFixed(3);
    assert(l<r && L<R && l>left && r<left+1080);
    assert(item.ratio>=.87 && item.ratio<=1.18 && item.ratio<oldRatio,id+' front edge');
  }
  items.push(item);
}
async function cover(id) {
  const {target,large,fallback,cn}=covers.find(c=>c.id===id), src=source(id,target);
  const {info,bytes}=src, {width,height}=await sharp(bytes).metadata();
  assert(width===info.width && height===info.height && Math.abs(width/height-16/9)<.015);
  const f=id+'.webp';
  write('before/'+f,read(target));
  for(const [w,h,dest,k] of [[1672,941,target,'after'],[3840,2160,large,'large']]){
    const data=await sharp(bytes).resize(w,h,{fit:'cover'}).webp({...settings,quality:94,effort:3}).toBuffer();
    variant(dest,k+'/'+f,data);
    if(fallback && w===1672) variant(fallback,k+'/'+f,data);
  }
  const [left,top,size]=focus[id].region;
  for(const [k,file] of [['before',target],['after',out+'after/'+f]]){
    const data=await sharp(file).extract({left,top,width:size,height:size}).webp({lossless:true}).toBuffer();
    write(k+'-detail/'+f,data);
  }
  items.push({id,title:cn,width,height,source:info.sha,cover:true});
}
async function main(){
  for(const i of ids) await portrait(i);
  for(const id of ceremonies) await cover(id);
  assert.equal(items.length,31);
  assert.equal(items.filter(o=>o.front).length,6);
  assert.equal(new Set(items.map(o=>o.source)).size,31);
  assert.equal(Object.keys(assets).length,54);
  write('style.webp',read(style));
  write('index.html',read(__dirname+'/gallery.html').toString().replace('/*ITEMS*/',JSON.stringify(items)));
  const manifest=JSON.stringify({prev,items,assets},null,2)+'\n';
  write('edition.json',manifest);
  if(process.argv.includes('--record')) fs.writeFileSync(docs+'edition.json',manifest);
  else assert.equal(manifest,read(docs+'edition.json').toString());
  console.log(items.length,'paintings,',Object.keys(assets).length,'assets');
}
main().catch(e=>{console.error(e);process.exitCode=1});
