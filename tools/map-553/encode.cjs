'use strict';
// One season at a time. Share the 5.48 tile geometry and encoding settings.
const fs = require('node:fs');
const assert = require('node:assert/strict');
const sharp = require('sharp');
const {createHash} = require('node:crypto');
sharp.concurrency(1);
sharp.cache(false);

const W = 2496, H = 2400, stride = (W+2)*3;
const raw = {width:W+2, height:H+2, channels:3};
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const materials = ['spring','summer','winter'];
const manifest = ['season\tpanel\traw_sha256\twebp_sha256\tbytes'];
const seams = ['season\tleft_or_top\tright_or_bottom\tmean_RGB_step'];
const priorFiles = new Map();
if (process.argv.includes('--reuse')) {
  for(const line of fs.readFileSync('build/m553/assets.tsv','utf8').trim().split('\n').slice(1)){
    const [season,key,rawHash,encodedHash]=line.split('\t');
    priorFiles.set(season+'/'+key,{rawHash,encodedHash});
  }
}

function edge(data, column, n) {
  if (!column) return Buffer.from(data.subarray(n*stride+3, (n+1)*stride-3));
  const out = Buffer.alloc(H*3);
  for (let j=0, i=stride+n*3; j<out.length; j+=3, i+=stride) {
    out[j]=data[i]; out[j+1]=data[i+1]; out[j+2]=data[i+2];
  }
  return out;
}
function compare(season, previous, key, input, output, vertical) {
  assert(previous.a.equals(edge(input,vertical,0)),key);
  assert(previous.b.equals(edge(input,vertical,1)),key);
  const first = edge(output,vertical,1);
  let total = 0;
  for(let i=0;i<first.length;i++) total+=Math.abs(first[i]-previous.edge[i]);
  seams.push([season,previous.key,key,(total/first.length).toFixed(4)].join('\t'));
}
async function edition(season) {
  const dir = 'build/m553/'+season+'/', dest = dir+'tiles/';
  fs.mkdirSync(dest,{recursive:true});
  const above = [], chips = [];
  let prior;
  function log(key,input) {
    const encoded = fs.readFileSync(dest+key+'.webp');
    manifest.push([season,key,input?sha(input):'-',sha(encoded),encoded.length].join('\t'));
  }
  for(let j=0;j<14;j++){
    for(let i=0;i<14;i++){
      const key = 'eqc-'+(i-2)+'-'+(j-2);
      const input = fs.readFileSync(dir+key+'.rgb');
      assert.equal(input.length,stride*(H+2));
      const file = dest+key+'.webp';
      const cached=priorFiles.get(season+'/'+key);
      if(!cached || cached.rawHash!==sha(input) || !fs.existsSync(file) || cached.encodedHash!==sha(fs.readFileSync(file))){
        const info = await sharp(input,{raw}).webp({quality:86,effort:3,smartSubsample:true}).toFile(file);
        assert.equal(info.width, W+2);
        assert.equal(info.height, H+2);
      }
      const output = await sharp(file).raw().toBuffer();
      assert.equal(output.length,input.length);
      if(i) compare(season,prior,key,input,output,true);
      if(j) compare(season,above[i],key,input,output,false);
      prior = {key,a:edge(input,true,W), b:edge(input,true,W+1), edge:edge(output,true,W)};
      above[i] = {key,a:edge(input,false,H), b:edge(input,false,H+1), edge:edge(output,false,H)};
      const tile = await sharp(output,{raw}).extract({left:1,top:1,width:W,height:H}).resize(468,450).raw().toBuffer();
      chips.push({input:tile,raw:{width:468,height:450,channels:3},left:468*i,top:450*j});
      log(key,input);
    }
    console.log(season,(j+1)*14);
  }
  for(const offset of [0,2]){
    const key=offset?'world':'expanded';
    const panels=chips.filter(p=>p.left>=468*offset&&p.top>=450*offset)
      .map(p=>({...p,left:p.left-468*offset,top:p.top-450*offset}));
    const create={width:468*(14-offset),height:450*(14-offset),channels:3,background:'#173837'};
    await sharp({create}).composite(panels).webp({quality:89,effort:4}).toFile(dest+key+'.webp');
    log(key);
  }
}
(async()=>{
  for(const season of materials)await edition(season);
  assert.equal(seams.length,3*364+1);
  assert.equal(manifest.length,3*198+1);
  for(const [file,rows] of [['seams',seams],['assets',manifest]])
    fs.writeFileSync('build/m553/'+file+'.tsv',rows.join('\n')+'\n');
})().catch(error=>{console.error(error);process.exitCode=1});
