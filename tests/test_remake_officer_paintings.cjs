'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const game=path.resolve(__dirname,'../game');
const {updated}=require('../tools/faces87/proof.cjs');
const officers=require('../tools/art39/proof.cjs');
require('../game/court-rulers.js');
require('../game/officer-paintings.js');
require('../game/regional-art.js');
const {create}=require('../game/portraits.js');
const index=require('../game/assets/portraits/index.json');
// Verify legacy framing separately from test_remake_court_dress.cjs.
const faces=create({courtDress:false,fetch:async()=>({ok:true,json:async()=>index})});
const roster=Object.keys(OfficerPaintings),rulers=Object.keys(CourtRulers);
const ids=new Set([...roster,...rulers]);
const ladies=require('../docs/verification/han-autonomy/art.json');
const poses=require('../docs/verification/han-autonomy/angles.json');
assert.equal(ladies.length,24);
const additions=require('../docs/verification/art84/angles.json');
const addedIds=['cai','donggui','liu','qiu','yuan','zhou'].map(k=>'historical-lady-'+k);
assert.deepEqual(Object.keys(additions).sort(),addedIds);
const women=ladies.map(r=>r.id).concat(addedIds);
assert.deepEqual(roster.filter(k=>k.startsWith('historical-lady-')).sort(),women.sort());
assert.deepEqual([roster.length-women.length,rulers.length,ids.size-women.length],[1121,122,1243]);
for(const name of ['ling','shao','xian']){
 const id='historical-han-'+name;
 assert.equal(OfficerPaintings[id],officers.installed['/assets/officers/'+id+'.webp']?.side??622);
 assert.equal(faces.asset(id).path,'/assets/officers/'+id+'.webp');
}
const css=fs.readFileSync(path.join(game,'portraits.css'),'utf8');
const crops=new Map([...css.matchAll(/img\[data-face-crop="([^"]+)"\]\{transform:scale\(([\d.]+)\) translate\(([-\d.]+)%,([-\d.]+)%\)\}/g)]
 .map(([,key,scale,x,y])=>[key,[-x/100,-y/100,1/scale]]));
function checkCrop(markup,asset){
 assert.doesNotMatch(markup,/\sstyle=/,'The local game disallows inline styles');
 const preset=markup.match(/data-face-crop="([^"]+)"/)?.[1];
 if(asset.center){
  const [x,y,s]=asset.center;
  assert.equal(preset,'s'+s);
  assert(markup.includes('data-face-x="'+x+'" data-face-y="'+y+'"'));
  assert.equal(markup.includes('data-face-mirror'),asset.mirror);
  for(const [axis,v] of [['x',x],['y',y]]){
   assert(css.includes('img[data-face-'+axis+'="'+v+'"]{--face-'+axis+':'+v/10+'%}'));
  }
  const rule=css.split('img[data-face-crop="s'+s+'"]{')[1]?.split('}')[0];
  assert(rule&&rule.startsWith('--face-half:'+s/20+'%;--face-zoom:'));
  const zoom=Number(rule.split(':').at(-1));
  const cssCrop=[x/1000-.5/zoom,y/1000-.5/zoom,1/zoom];
  asset.crop.forEach((value,i)=>assert(Math.abs(value-cssCrop[i])<1e-8));
  return;
 }
 assert(crops.has(preset),preset+' has no stylesheet crop');
 asset.crop.forEach((value,i)=>assert(Math.abs(value-crops.get(preset)[i])<1e-8,preset+' crop differs from battle'));
}
// Tie the offline two-axis audit to the exact bytes shipped, including old save keys.
const original=require('../docs/verification/turn25/before.json');
const measured=require('../docs/verification/turn25/after.json');
const accepted=(yaw,pitch)=>Number.isFinite(yaw)&&Number.isFinite(pitch)&&Math.abs(yaw)<=25&&pitch>-10&&pitch<=16;
// The 274 px family library supersedes only the mixed-origin turn25 entries.
// Chain each replacement to the archived bytes and the selected atlas cell.
const selection=require('../docs/verification/art36/selected.json');
const [fields,...trials]=fs.readFileSync(path.join(__dirname,'../docs/verification/art36/trials.csv'),'utf8')
 .trimEnd().split(/\r?\n/).map(line=>line.split(','));
const family=new Map();
for(const columns of trials){
 assert.equal(columns.length,fields.length);
 const row=Object.fromEntries(fields.map((key,i)=>[key,columns[i]]));
 if(row.result!=='use')continue;
 const n=Number(row.portrait.slice(4)),file='game/assets/frontier/'+row.portrait+'.webp';
 assert(Number.isInteger(n)&&n>=33&&n<=360&&!family.has(file),file);
 assert.equal(row.cell,selection[n]);
 assert.equal(row.old_sha256,measured[file][3]);
 assert.notEqual(row.sha256,row.old_sha256);
 assert.equal(row.side,'274');
 assert(row.yaw&&row.pitch&&accepted(+row.yaw,+row.pitch),file);
 assert(Math.abs(+row.yaw)>=10||+row.pitch<=0,file);
 assert(+row.headroom>=14&&+row.headroom<=27,file);
 family.set(file,row.sha256);
}
assert.equal(family.size,328);
// Verify the oil repaint against its exact predecessor before using the new digest.
const oils=require('../tools/art56/proof.cjs').proof();
assert.equal(oils.size,family.size);
for(const [file,t] of oils){
 assert.equal(family.get(file),t.old,file);
 family.set(file,t.sha);
}
const extra={};
for(const row of ladies){
 const {id,left,top,sheet,size,webp}=row, pose=poses[id];
 const source=fs.readFileSync(path.resolve(__dirname,'../docs/verification/han-autonomy/originals/'+sheet+'.png'));
 assert.equal(crypto.createHash('sha256').update(source).digest('hex'),row.original);
 assert.equal(size,274);
 assert(left>=0&&top>=0&&left+size<=source.readUInt32BE(16)&&top+size<=source.readUInt32BE(20));
 assert(accepted(pose.yaw,pose.pitch)&&(Math.abs(pose.yaw)>=10||pose.pitch<=0),id);
 assert.equal(pose.sha256,webp);
 const file='game/assets/officers/'+id+'.webp';
 assert.equal(crypto.createHash('sha256').update(fs.readFileSync(path.resolve(__dirname,'..',file))).digest('hex'),updated(file.slice(4),webp));
 extra[file]=true;
}
for(const [id,audit] of Object.entries(additions)){
 const key=id.slice('historical-lady-'.length);
 const source=fs.readFileSync(path.resolve(__dirname,'../docs/verification/art84/raw/'+key+'.png'));
 assert.equal(crypto.createHash('sha256').update(source).digest('hex'),audit.original);
 assert.deepEqual([source.readUInt32BE(16),source.readUInt32BE(20)],[1024,1536]);
 const file='game/assets/officers/'+id+'.webp';
 const raw=fs.readFileSync(path.resolve(__dirname,'..',file));
 assert.equal(crypto.createHash('sha256').update(raw).digest('hex'),updated(file.slice(4),audit.sha256));
 assert(accepted(audit.yaw,audit.pitch)&&(Math.abs(audit.yaw)>=10||audit.pitch<=0),id);
 assert.equal(OfficerPaintings[id],1024);
 assert.deepEqual(PortraitFraming[id],[500,500,1000,0]);
 extra[file]=true;
}
const offline=create();
assert(offline.failAsset('historical-lady-qiu','/assets/officers/historical-lady-qiu.webp'));
assert.match(offline.html('historical-lady-qiu','仇昭儀'),/portrait-monogram[^>]*>仇</);
assert.match(offline.html('historical-lady-cai','蔡氏'),/data-portrait-image/);
assert.equal(Object.keys(original).length,2609);
assert.deepEqual(Object.keys(measured).sort(),Object.keys(original).sort());
for(const folder of new Set(Object.keys(measured).map(file=>path.posix.dirname(file)))){
 for(const name of fs.readdirSync(path.resolve(__dirname,'..',folder))){
  if(name.endsWith('.webp'))assert(measured[folder+'/'+name]||extra[folder+'/'+name],name+' missing from portrait audit');
 }
}
for(const [file,[group,yaw,pitch,hash,side,flip]] of Object.entries(measured)){
 const [prior,oldYaw,oldPitch,prevHash,oldSide,oldFlip]=original[file];
 assert.deepEqual([group,side,flip],[prior,oldSide,oldFlip],file);
 assert(accepted(yaw,pitch),file);
 assert.equal(hash===prevHash,accepted(oldYaw,oldPitch),file);
 const expected=group==='kin'||group==='local'?updated(file.slice(4),family.get(file)??hash):officers.hash(file.slice(4),hash);
 if(expected===null){
  assert(file.startsWith('game/assets/frontier/local-'));
  assert(!fs.existsSync(path.resolve(__dirname,'..',file)));
  continue;
 }
 const bytes=fs.readFileSync(path.resolve(__dirname,'..',file));
 assert.equal(crypto.createHash('sha256').update(bytes).digest('hex'),expected,file);
}
const digests=new Set();
function verify(file,expected){
 const bytes=fs.readFileSync(game+file);
 assert.equal(bytes.toString('ascii',8,12),'WEBP');
 const hash=crypto.createHash('sha256').update(bytes).digest('hex');
 assert(!digests.has(hash),file);digests.add(hash);
 if(expected){
  const start=bytes.toString('ascii',12,16)==='VP8X'?24:26;
  const side=start===24?bytes.readUIntLE(24,3)+1:bytes.readUInt16LE(26);
  const height=start===24?bytes.readUIntLE(27,3)+1:bytes.readUInt16LE(28);
  assert(side>=160&&side===expected&&side===height,file+' '+side);
 }
}
(async()=>{
 let openings=0;
 for(const folder of ['campaigns','supplements'])for(const key of fs.readdirSync(game+'/data/'+folder).filter(file=>file.endsWith('.json')&&file!=='index.json')){
  const data=JSON.parse(fs.readFileSync(game+'/data/'+folder+'/'+key));openings++;
  for(const {person_id:id} of data.people)assert(ids.has(id),key+' '+id);
 }
 assert.equal(openings,30);
 for(const id of Object.keys(index.people))assert(ids.has(id),id);
 assert(ids.has('historical-cai-yang-runan'));
 assert.equal(roster.concat(rulers).filter(id=>id.startsWith('world-')).length,156);
 assert.equal(Object.keys(PortraitFraming).length,ids.size+4);
 for(const id of ids){
  const asset=faces.asset(id);
  verify(asset.path,asset.width);
  for(const size of ['roster','library','battle','duel','detail']){
   const markup=faces.html(id,id,{size});
   assert(asset.center);
   assert.equal(markup.includes('data-face-mirror'),asset.mirror);
   if(!['duel','detail'].includes(size))checkCrop(markup,faces.asset(id,size));
   assert(markup.includes('src="'+asset.path+'"'),id);
   assert.equal(markup.includes('data-face-crop'),!['duel','detail'].includes(size));
  }
  const [x,y,width]=faces.entry(id).painting.crop;
  assert(x>=0&&y>=0&&x+width<=1&&y+width<=1);
 }
 for(const key of ['0521','0952','0553','0032']){
  const id='san14-candidate-'+key,art=faces.entry(id).royal;
  verify(art.path,1080);
  assert.equal(art.width,1080);
  assert.deepEqual(art.crop,[0,0,1]);
  assert(art.center);
  checkCrop(faces.html(id,id,{size:'roster',enthroned:true}),art);
 }
 for(const url of (RegionalArt.townSymbols()+RegionalArt.portSymbols()).matchAll(/href="(\/assets\/regional\/[^"]+)"/g))verify(url[1]);
 assert.equal(digests.size,ids.size+4+27+6*7);
 for(const key of ['arsacid','sasan','kangju','sogd','dayuan','khwarazm']){
  const seat=['arsacid','sasan'].includes(key)?'merv':key;
  assert.equal(RegionalArt.town(seat,null,key),key);
  for(const type of ['river','sea'])assert.equal(RegionalArt.port(seat+'@1,2',type,null,key),key+'-'+type);
  for(const role of ['chief','guard'])assert(ids.has('world-'+key+'-'+role));
 }
 for(const site of ['xihe','shangjun']){
  assert.equal(RegionalArt.town(site),undefined);
  assert.equal(RegionalArt.town(site,site),'xiongnu');
  for(const tier of ['normal','large','giant','outpost']){
   const symbol='town-xiongnu-'+tier;
   assert.equal(RegionalArt.townSymbols().split('id="'+symbol+'"').length,2);
  }
  for(const mode of ['river','sea']){
   assert.equal(RegionalArt.port(site+'@1,2',mode,site),'xiongnu-'+mode);
   assert.equal(RegionalArt.port(site+'@1,2',mode),undefined);
  }
 }
 assert.equal(RegionalArt.town('luoyang'),undefined);
 assert.equal(RegionalArt.port('jiangxia@156,0'),undefined);
 assert.equal(RegionalArt.town('purusa'),'gandhara');
 assert.equal(RegionalArt.town('selenga'),'taiga');
 assert.equal(RegionalArt.port('matsura@12,99'),'yayoi');
 const id='historical-xue-yong',source=faces.asset(id).path;
 assert(await faces.load());
 assert(faces.failAsset(id,source));
 const backup=faces.html(id,'薛永');
 assert(backup.includes('portrait-placeholder')&&!backup.includes('<img')&&!/\/(thumb|white)\//.test(backup));
 assert(!faces.html('../bad','').includes('src='));
 console.log(openings+' campaigns, '+ids.size+' distinct officers, 5 views each, 4 enthroned variants, 69 localized icons. Shared URLs, bounds, file dimensions, hashes and fallback verified.');
})().catch(err=>{console.error(err);process.exitCode=1});
