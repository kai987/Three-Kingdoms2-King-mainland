// Run from repository root after sourcing tools/map-502/env.sh.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const sharp = require('sharp');
const rows = require('./scope.json');
const {assemble,boards,verifySheets} = require('./regalia.cjs');
const {assembleSpear,assembleSnake} = require('./changban.cjs');
const shaodi = require('./shaodi.cjs');
const ganlu = require('./ganlu.cjs');
const digest = bytes => createHash('sha256').update(bytes).digest('hex');
const root = 'game/assets/loading/';
const proof = 'docs/verification/art40/';
// Later paintings supersede individual outputs. Check the archived encodes
// against their original digests, and the game against the latest digests.
const revisions = require('../../docs/verification/art47/files.json');
const source = process.env.ART40_INPUT || 'build/art40/input';
const installing = process.argv.includes('--install');
const sourceCheck = installing || process.argv.includes('--source');
const fileHash = file => digest(fs.readFileSync(file));
const baseline = new Map(fs.readFileSync('docs/verification/art31/before.csv', 'utf8')
  .trim().split(/\r?\n/).slice(1).map(line => {
    const fields = line.split(',');
    return [fields[0], fields.slice(-2)];
  }));

function variants(row) {
  const images = [[row.target,1672,941], [row.large,3840,2160]];
  if (row.fallback) images.push([row.fallback,1672,941]);
  if(row.id==='red-fleet')images.push(['game/assets/court/red-cliffs.webp',1672,941]);
  return images;
}

function verifyScope() {
  assert.equal(baseline.size,209);
  const batch = fs.readFileSync('docs/verification/map-544/art.tsv','utf8').trim().split(/\r?\n/).slice(2).map(s=>s.split('\t')[0]);
  assert.equal(batch.length,54);
  const extra = ['184-02','196-06','225-07'];
  const additional = ["188-06","190-01","191-10","198-03","200-01","202-06","208-10","211-07-tongguan","217-07","219-07","221-07","227-02","234-02","238-01","249-01","263-05","279-11","197-07","201-05","209-06","210-11","212-06","235-01","red-fleet","wooden-ox","eight-formations","record-012","record-201","changban"];
  const requested = ['215-08','record-124','record-159','record-162','guangzong','river-dusk','changshe',
    'record-154','record-163','194-06','record-020','record-030','207-09','record-134','212-12'];
  const attire = ["longzhong","record-038","record-064","record-197","record-067","record-074"];
  assert.deepEqual(new Set(rows.filter(r=>r.attireOnly).map(r=>r.id)),new Set(attire));
  assert.equal(rows.filter(r=>r.revision).length,25);
  assert.deepEqual(rows.filter(r=>r.hero).map(r=>r.id),['baima','changban']);
  const moving=rows.filter(r=>r.movingRegalia).map(r=>r.id);
  assert.deepEqual(moving,['ganlu']);
  const bowed=rows.filter(r=>r.bowedRegalia).map(r=>r.id);
  assert.deepEqual(bowed,['record-007']);
  const keys = new Set(rows.map(r=>r.id));
  assert.equal(rows.length,keys.size);
  assert.deepEqual(keys,new Set([...batch,...extra,...additional,...requested,...attire,...Object.keys(boards),...bowed,...moving]));
  assert.deepEqual(new Set(rows.filter(r=>r.special).map(r=>r.id)),new Set(requested));
  for(const r of rows) {
    const file = (['red-fleet','river-dusk','spring-town'].includes(r.id)?'':'history/')+r.id+'.webp';
    assert(baseline.has(file),file);
    assert.equal(r.target,root+(['red-fleet','river-dusk','spring-town'].includes(r.id)?'refined/':'')+file);
    assert.equal(r.large,root+file.replace(r.id+'.webp','4k/'+r.id+'.webp'));
    assert.equal(r.fallback,['red-fleet','river-dusk','spring-town'].includes(r.id)?root+file:undefined);
  }
  for(const [file,hashes] of baseline) {
    const key = path.basename(file,'.webp');
    if(keys.has(key))continue;
    assert.deepEqual([fileHash(root+file),fileHash(path.join(root,path.dirname(file),'4k',path.basename(file)))],hashes,file);
  }
}

async function pack() {
  sharp.cache(false);
  sharp.concurrency(2);
  verifyScope();
  const stamps = ['id\twidth\theight\tinput\tstandard\tuhd\tfallback'];
  const seen = new Set();
  const prompts = [];
  function load(key) {
    const png = path.join(source,key+'.png');
    const {name,paths,prompt} = JSON.parse(fs.readFileSync(path.join(source,key+'.json'),'utf8'));
    assert.equal(name,key);
    assert(prompt && (key==='ornament' || key==='mounts' || key==='record-007' || key==='ganlu' || paths[0]===root+'history/record-183.webp'),key);
    prompts.push({key,inputs:paths,sha256:fileHash(png),prompt});
    return png;
  }
  if(sourceCheck){
    load('ornament');
    load('mounts');
    for(const key of ['support-0','support-1','support-emperor'])load(key);
    await verifySheets(source);
  }
  const old = fs.existsSync(proof+'files.tsv') ? fs.readFileSync(proof+'files.tsv','utf8').trimEnd().split('\n') : [];
  const previous = new Map(old.slice(1).map(s=>[s.split('\t')[0],s.split('\t')]));
  for(const [i,r] of rows.entries()) {
    const images=variants(r);
    const before=baseline.get((r.fallback||r.target).slice(root.length));
    let info,input,pair;
    if(sourceCheck && (r.movingRegalia || r.bowedRegalia)){
      const plate=load(r.id);
      pair=await (r.bowedRegalia?shaodi:ganlu).render(plate,before);
      info=[r.id,1672,941,digest(pair.overlay)];
    } else if (sourceCheck) {
      if(!r.attireOnly && !r.regaliaOnly)input=load(r.id);
      if(r.revision)input=load('fix-'+r.id);
      if(r.hero)input=load('hero-'+r.id);
      // Retain the earlier drafts and the local repair in the provenance.
      if(r.revisionKey)input=load(r.revisionKey);
      if(r.id==='changban')input=await assembleSpear(source);
      if(r.id==='record-134')input=await assembleSnake(source);
      const n=Number(r.id.slice('record-'.length));
      if (n===155 || (boards[r.id] && !r.regaliaOnly)) input=load('base-'+n);
      if (boards[r.id]) input=await assemble(source,r.id);
      const inputHash=Buffer.isBuffer(input)?digest(input):fileHash(input);
      const {width,height,format}=await sharp(input).metadata();
      assert(format==='png' && width>=1671 && width<=1673 && height===941,r.id+' '+width+'x'+height);
      info=[r.id,width,height,inputHash];
    } else {
      info=old[i+1].split('\t').slice(0,4);
      assert.equal(info[0],r.id);
    }
    assert(!seen.has(info[3]),r.id);
    seen.add(info[3]);
    // Unchanged releases can be reused on incremental installs only. --source
    // independently re-encodes every selected raw and checks all output bytes.
    const prior = previous.get(r.id);
    const revision = revisions[r.id];
    if(revision)assert.deepEqual(prior.slice(4,6),revision.previous,r.id);
    const reuse = installing && prior?.[3]===info[3] &&
      images.every(([file],index)=>fs.existsSync(file) && fileHash(file)===prior[index===1?5:4]);
    for (const [file,w,h] of images) {
      const slot=w===3840?1:0;
      if (sourceCheck && (pair || !reuse)) {
        const temp=file+'.art40';
        const encoded=pair ? (w===3840 ? pair.uhd : pair.standard) : await sharp(input).resize(w,h,{fit:'cover',position:'centre'})
          .webp({quality:94,effort:3,smartSubsample:true}).toBuffer();
        if(revision){
          assert.equal(digest(encoded),revision.previous[slot],file);
        }else if(installing){
          fs.writeFileSync(temp,encoded);
          fs.renameSync(temp,file);
        }else assert.equal(digest(encoded),fileHash(file),file);

      }
      const decoded=await sharp(file).removeAlpha().raw().toBuffer({resolveWithObject:true});
      assert.deepEqual([decoded.info.width,decoded.info.height],[w,h],file);
      const live=fileHash(file);
      if(revision)assert.equal(live,revision.files[slot],file);
      const hash=revision?revision.previous[slot]:live;
      if(info.length<7) info.push(hash);
      else assert.equal(info[4],hash,file);
    }
    assert(info[4]!==before[0] && info[5]!==before[1],r.id);
    if(r.fallback)assert.equal(info[4],info[6]);else info.push('-');
    stamps.push(info.join('\t'));
  }
  if(installing) {
    fs.writeFileSync(proof+'files.tsv',stamps.join('\n')+'\n');
    fs.writeFileSync(proof+'prompts.json',JSON.stringify(prompts,null,2)+'\n');
  } else {
    assert.deepEqual(stamps,old);
    if(prompts.length) assert.deepEqual(prompts,JSON.parse(fs.readFileSync(proof+'prompts.json','utf8')));
  }
  console.log('Covers checked:',rows.length,'variants:',rows.flatMap(variants).length,'unchanged pairs:',baseline.size-rows.length);
}
pack().catch(err=>{console.error(err);process.exitCode=1});
