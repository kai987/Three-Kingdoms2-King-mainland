'use strict';
// One full-resolution PNG per scene. Never accept a contact sheet or rescale a crop.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {createHash}=require('node:crypto'),{execFileSync}=require('node:child_process');
const root=path.resolve(__dirname,'../..'),qa='docs/verification/event-oils',assets='game/assets/event-scenes';
const digest=bytes=>createHash('sha256').update(bytes).digest('hex');
const size=[2172,724],options=['-quiet','-q','94','-m','5','-sharp_yuv'];
function pngSize(buf){
 assert.equal(buf.subarray(0,16).toString('hex'),'89504e470d0a1a0a0000000d49484452');
 return [buf.readUInt32BE(16),buf.readUInt32BE(20)];
}
function webpSize(buf){
 assert.equal(buf.toString('ascii',0,4),'RIFF');
 assert.equal(buf.toString('ascii',8,16),'WEBPVP8 ');
 assert.equal(buf.readUInt32LE(4)+8,buf.length);
 return [buf.readUInt16LE(26)&16383,buf.readUInt16LE(28)&16383];
}
function encode(raw){
 const src=fs.readFileSync(raw);
 assert.deepEqual(pngSize(src),size,raw+' must be a native 3:1 painting');
 const encoded=execFileSync('cwebp',[...options,raw,'-o','-'],{maxBuffer:8*1024**2});
 assert.deepEqual(webpSize(encoded),size);
 return {bytes:encoded,source:digest(src)};
}
function run(mode,dir){
 process.chdir(root);
 const covers=require('../../docs/verification/event-oils/covers.json');
 const list=fs.readdirSync(assets).filter(name=>name.endsWith('.webp')).map(name=>name.slice(0,-5)).sort();
 const style='game/assets/loading/history/record-183.webp';
 const data={style,styleSHA256:digest(fs.readFileSync(style)),size,encoder:'cwebp 1.6.0',options,scenes:{}};
 assert(['--check','--replay','--write'].includes(mode));
 const write=mode==='--write',verify=mode!=='--check';
 const expected=write?null:JSON.parse(fs.readFileSync(qa+'/manifest.json'));
 const sources=new Set(),outputs=new Set(),pending=new Map();
 if(verify){
  assert.equal(execFileSync('cwebp',['-version'],{encoding:'utf8'}).split('\n')[0],'1.6.0');
  assert.deepEqual(fs.readdirSync(dir).filter(f=>f.endsWith('.png')).sort(),list.map(id=>id+'.png').sort());
 }
 for(const id of Object.keys(covers))assert(list.includes(id),id);
 for(const id of list){
  const file=assets+'/'+id+'.webp',raw=path.join(dir,id+'.png');
  const result=verify?encode(raw):null;
  if(write)pending.set(file,result.bytes);
  const webp=write?result.bytes:fs.readFileSync(file),source=result?.source??expected.scenes[id].source;
  assert.match(source,/^[a-f0-9]{64}$/);
  if(verify&&!write)assert.equal(digest(result.bytes),digest(webp),id+' does not reproduce');
  const entry={source,output:digest(webp)};
  assert.deepEqual(webpSize(webp),size,id);
  if(covers[id]){
   entry.cover=path.posix.join('game/assets/loading/history',covers[id]+'.webp');
   entry.coverSHA256=digest(fs.readFileSync(entry.cover));
  }
  assert(!sources.has(source)&&!outputs.has(entry.output),'duplicate '+id);
  sources.add(source);outputs.add(entry.output);
  data.scenes[id]=entry;
 }
 // Finish the entire source, reference and duplicate audit before touching production.
 if(write){
  for(const [file,bytes] of pending)fs.writeFileSync(file,bytes);
  fs.writeFileSync(qa+'/manifest.json',JSON.stringify(data,null,2)+'\n');
 }
 else assert.deepEqual(data,expected);
 console.log(mode,list.length,'distinct 2172x724 banners,',Object.keys(covers).length,'cover pairs');
}
if(require.main===module)run(process.argv[2]||'--check',process.argv[3]||'build/event-oils/raw');
module.exports={encode,pngSize,webpSize};
