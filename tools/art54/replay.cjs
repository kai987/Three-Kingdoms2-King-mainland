// Re-extract both measured framings from the archive without any face models.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const sharp=require('sharp'),{base,dir,docs,sha}=require('./plan.cjs');
const {installed}=require('./proof.cjs');
const read=k=>JSON.parse(fs.readFileSync(docs+k+'.json'));
async function run(){
 const raw=process.argv[2]||dir+'raw',sheets=read('sheets'),first=read('first-framing');
 const used=new Set();
 let frames=0,early=0;
 for(const {key,sha:hash,metadata,refs} of read('inputs').inputs){
  const bytes=fs.readFileSync(path.join(raw,key+'.png'));
  const job=fs.readFileSync(path.join(raw,key+'.json'));
  assert.equal(sha(job),metadata,key);
  assert.deepEqual(JSON.parse(job).refs,refs.map(([file])=>file));
  const sheet=sheets[key];
  assert.equal(sha(bytes),hash,key);
  const {width,height}=await sharp(bytes).metadata();
  assert.deepEqual([width,height],[sheet.width,sheet.height]);
  const cols=sheet.x.length-1;
  if(first[key])assert.equal(hash,first[key].hash);
  for(const [source,t] of Object.entries(sheet.cells)){
   const n=Number(source.split('-')[1])-1,col=n%cols,row=Math.floor(n/cols);
   const previous=first[key]?.cells[source];
   for(const frame of [t,previous].filter(Boolean)){
    const {left,top,side,id}=frame;
    assert.equal(t.id,id);
    assert(side>=274&&left>=sheet.x[col]&&top>=sheet.y[row]&&left+side<=sheet.x[col+1]&&top+side<=sheet.y[row+1],source);
    const chip=await sharp(bytes).removeAlpha().extract({left,top,width:side,height:side}).webp({quality:96,smartSubsample:true}).toBuffer();
    assert.equal(sha(chip),frame.sha,source);
    if(frame===previous){early++;continue}
    frames++;
    const file='/'+base[id].path;
    if(installed[file].source===source){
     assert(!previous?.reason?.includes('angle'),source);
     assert(fs.readFileSync('game'+file).equals(chip),source);
     used.add(source);
    }
   }
  }
 }
 assert.equal(used.size,1121);
 console.log(Object.keys(sheets).length,'masters',frames,'cells',early,'earlier crops',used.size,'byte-identical assets');
}
run().catch(e=>{console.error(e);process.exitCode=1});
