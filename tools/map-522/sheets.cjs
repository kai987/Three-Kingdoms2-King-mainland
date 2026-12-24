// Build original portrait-atlas references from immutable git exports.
const fs=require("fs"),sharp=require("sharp"),assert=require("assert/strict"),crypto=require("crypto");
const d='docs/verification/map-522/',b='build/m522/';
const roster=JSON.parse(fs.readFileSync('docs/verification/map-521/review.json')).people;
const index=fs.readFileSync('docs/verification/map-521/index.jsonl','utf8').trim().split('\n').map(JSON.parse);
const sorted=roster.slice().sort((a,b)=>a.order-b.order);
const ids=kind=>sorted.filter(r=>r.action===kind).map(r=>r.n);
const redraw=ids('重绘'),touch=ids('精修'),other=ids('对照候选');
const plan={};
function add(key,n,list,version=520){
 assert.equal(list.length,n*n);
 const source=list.map(i=>typeof version==='function'?version(roster[i]):version);
 plan[key]={n,ids:list,source};
}
const earlier=r=>(r.stages.at(-1)||521)-1;
add('helm',2,redraw.slice(0,4),519);
add('bloom',3,redraw.slice(4,13),earlier);
add('silk',3,touch.slice(0,9));
add('brush',4,redraw.slice(13),earlier);
const men=touch.slice(9);
for(let i=0;i<4;i++)add('p'+i,4,men.slice(i*16,i*16+16));
add('p4',3,men.slice(64,73));
add('p5',3,men.slice(73,82));
add('kings',2,[...men.slice(82),34]);
assert.equal(new Set(Object.values(plan).flatMap(r=>r.ids)).size,123);
if(fs.existsSync(d+'extra.json'))Object.assign(plan,JSON.parse(fs.readFileSync(d+'extra.json')));
fs.writeFileSync(d+'sheets.json',JSON.stringify(plan,null,1)+'\n');
(async()=>{for(const [key,{n,ids,source}] of Object.entries(plan)){
 const file=b+'ref/'+key+'.jpg';
 if(fs.existsSync(file))continue;
 const size=n===4?245:n===3?296:n===1?619:360;
 const layers=await Promise.all(ids.map(async (i,k)=>{
  const v=source[k],r=index[i];
  if(typeof v==='string'){
   const file=b+'tiles/'+v+'-'+i+'.webp';
   const {tiles}=JSON.parse(fs.readFileSync(b+'meta/'+v+'.json'));
   assert(!r.locked&&crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex')===tiles.find(t=>t.num===i).hash);
   return {input:await sharp(file).resize(size,size).png().toBuffer(),left:k%n*size,top:Math.floor(k/n)*size};
  }
  const path=(v===520?b+'old/':'build/m'+(v+1)+'/old/')+'game'+r.path;
  assert(!r.locked&&crypto.createHash('sha256').update(fs.readFileSync(path)).digest('hex')===r.sha[v-516],path);
  return {input:await sharp(path).resize(size,size).png().toBuffer(),left:k%n*size,top:Math.floor(k/n)*size};
 }));
 await sharp({create:{width:n*size,height:n*size,channels:3,background:'#000'}}).composite(layers).jpeg({quality:96,chromaSubsampling:'4:4:4'}).toFile(file);
 console.log(key);
}})().catch(e=>{console.error(e);process.exitCode=1});
