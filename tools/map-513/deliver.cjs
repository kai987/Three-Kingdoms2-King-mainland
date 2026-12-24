'use strict';
const fs=require('node:fs'),sharp=require('sharp'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const z='build/m513/',d='docs/verification/map-513/',out=z+'out/';
const rows=JSON.parse(fs.readFileSync(d+'baseline.json'));
const groups=JSON.parse(fs.readFileSync(d+'slots.json'));
const gallery='build/m503/public/map513/';
const digest=b=>crypto.createHash('sha256').update(b).digest('hex');
const hash=f=>digest(fs.readFileSync(f));
const check=process.argv.includes('--check'),preview=process.argv.includes('--preview');
sharp.concurrency(2);sharp.cache(false);
const publish=(from,to)=>{
 if(!check)fs.copyFileSync(from,to);
 assert.equal(hash(from),hash(to),to);
};
function galleryFiles(data){
 for(const dir of ['old','new','royal','royal/thumb','regular'])fs.mkdirSync(gallery+dir,{recursive:true});
 for(const {id} of data){
  fs.copyFileSync(z+'old/'+id+'.webp',gallery+'old/'+id+'.webp');
  fs.copyFileSync(out+'4k/'+id+'.webp',gallery+'new/'+id+'.webp');
 }
 for(const key of ['0521','0952','0553','0032']){
  const path='game/assets/court/rulers/',file='san14-candidate-'+key+'.webp';
  for(const tier of ['','thumb/'])fs.copyFileSync(path+'imperial/'+tier+file,gallery+'royal/'+tier+file);
  fs.copyFileSync(path+file,gallery+'regular/'+file);
 }
 fs.copyFileSync('tools/map-513/index.html',gallery+'index.html');
 fs.writeFileSync(gallery+'frames.json',JSON.stringify(data));
}
async function scan(path,box){
 const im=sharp(path);
 const {width,height,format}=await im.metadata();
 assert.deepEqual([width,height,format],[3840,2160,'webp'],path);
 return im.extract(box).greyscale().raw().toBuffer();
}
function compare(a,b,w,h){
 let ea=0,eb=0,change=0;
 for(let y=Math.floor(h*.21);y<h*.79;y++)for(let x=Math.floor(w*.21);x<w*.79;x++){
  const i=w*y+x;
  ea+=Math.abs(4*a[i]-a[i-1]-a[i+1]-a[i-w]-a[i+w]);
  eb+=Math.abs(4*b[i]-b[i-1]-b[i+1]-b[i-w]-b[i+w]);
  change+=Math.abs(a[i]-b[i]);
 }
 assert(change>0&&ea>0);
 return {detailRatio:+(eb/ea).toFixed(3),meanChange:+(change/(w*h*.58**2)).toFixed(2)};
}
async function main(){
 const seen=new Set(),list=[],extra=[];
 for(const row of rows){
  const {n,id,before,src,small,title,size}=row;
  if(preview&&!fs.existsSync(out+'data/'+n+'.json'))continue;
  const report=JSON.parse(fs.readFileSync(out+'data/'+n+'.json'));
  assert.equal(report.id,id);assert.equal(report.n,n);
  const {left,top,width,height,source,cell}=report;
  const zone={left,top,width,height};
  assert(left>=0&&top>=0&&width+left<=3840&&height+top<=2160);
  if(cell!==undefined){
   assert.deepEqual(groups.find(r=>r.id===source).slots[cell],{n,id,left,top,size:width});
  }else assert([26,52,89,127].includes(n));
  const old=z+'old/'+id+'.webp',big=out+'4k/'+id+'.webp',low=out+'small/'+id+'.webp';
  assert.equal(hash(old),before);assert.notEqual(hash(big),before);
  if(!preview){
   const {width:w,height:h}=await sharp(low).metadata();
   assert.deepEqual([w,h],size);
   await sharp(low).resize(40).raw().toBuffer();
   for(const path of [big,low]){
    const sha=hash(path);
    assert(!seen.has(sha),path);
    seen.add(sha);
   }
   Object.assign(report,compare(await scan(old,zone),await scan(big,zone),width,height));
   if(!src.includes('/history/')){
    // Chapter-list images and bandwidth fallback, independent of the refined tier.
    const variants=[['game/assets/loading/'+id+'.webp',82]];
    if(id==='red-fleet')variants.push(['game/assets/court/red-cliffs.webp',91]);
    for(const [to,quality] of variants){
     const from=z+'v'+quality+'-'+id+'.webp';
     await sharp(big).resize(1672,941,{fit:'fill'}).webp({quality,smartSubsample:true}).toFile(from);
     extra.push({from,to,sha256:hash(from)});
    }
   }
  }
  list.push({title,...report,uhd:hash(big),standard:hash(low)});
 }
 if(!preview){
  assert.equal(list.length,208);assert.equal(seen.size,416);
  assert.equal(extra.length,5);
  const result=JSON.stringify({frames:list,variants:extra.map(({to,sha256})=>({path:to,sha256}))},null,1)+'\n';
  if(check)assert.equal(fs.readFileSync(d+'result.json','utf8'),result);
  else fs.writeFileSync(d+'result.json',result);
  for(const {src,small,id} of rows){
   publish(out+'4k/'+id+'.webp',src);publish(out+'small/'+id+'.webp',small);
  }
  for(const {from,to} of extra)publish(from,to);
  const order=list.map(r=>r.detailRatio).sort((a,b)=>a-b);
  console.log('unique outputs',seen.size,'variants',extra.length,'detail min/median/max',order[0],order[104],order[207]);
  console.log('inspect',list.filter(r=>r.detailRatio<=1||r.error>14).map(r=>[r.n,r.error,r.detailRatio]));
 }
 galleryFiles(list);
 console.log('gallery',list.length,'unmatched',208-list.length);
}
main().catch(e=>{console.error(e);process.exitCode=1});
