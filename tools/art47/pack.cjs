'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const sharp=require('sharp');
const {assemble}=require('../art40/regalia.cjs');
const {rim,project}=require('./board.cjs');
const shaodi=require('../art40/shaodi.cjs'),ganlu=require('../art40/ganlu.cjs');
const {boards,strings,oilPanel,finishGanlu,ganluSweeps}=require('./strings.cjs');
const {createHash}=require('node:crypto');
const sha=b=>createHash('sha256').update(b).digest('hex');
const read=fs.readFileSync;
const dir=process.env.ART40_INPUT||'build/art40/input';
const input=process.env.ART47_INPUT||'build/art47/input';
const proof='docs/verification/art47/';
const prior=new Map(read('docs/verification/art40/files.tsv','utf8').trim().split('\n').slice(1)
 .map(row=>[row.split('\t')[0],row.split('\t').slice(4,6)]));
const baseline=new Map(read('docs/verification/art31/before.csv','utf8').trim().split('\n').slice(1)
 .map(row=>[path.basename(row.split(',')[0],'.webp'),row.split(',').slice(-2)]));
const ids=['191-10','record-179','record-155',...Object.keys(boards),'record-007','ganlu'];
const rows=ids.map(id=>require('../art40/scope.json').find(r=>r.id===id));
const log=['id,end,index,x0,y0,x1,y1,length,angle,light'];
const sweeps=ganluSweeps();
const install=process.argv.includes('--install');
const work='build/art47/work/';
// Keep the new painted eye and cap at the delivery resolution. Reducing the
// entire painting to 1672 before making the large copy loses the catchlight.
async function insert({art,base,side,left,top,path:shape,feather,allowed,range,name}){
  const matte=Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="'+side+'" height="'+side+'"><path fill="white" fill-rule="evenodd" d="'+shape+'"/></svg>');
  async function apply(width,height){
    const scale=width/1672,pixels=Math.round(side*scale);
    const mask=await sharp(matte,{density:72*3}).resize(pixels).blur(feather*scale).png().toBuffer();
    const detail=typeof art==='function'?await art(pixels):art;
    const patch=await sharp(detail).resize(pixels).composite([{input:mask,blend:'dest-in'}]).png().toBuffer();
    return sharp(base).resize(width,height,{fit:'cover',position:'centre'})
      .composite([{input:patch,left:Math.round(left*scale),top:Math.round(top*scale)}]).removeAlpha().png().toBuffer();
  }
  const scene=await apply(1672,941);
  const raw=f=>sharp(f).removeAlpha().raw().toBuffer();
  const [a,b]=await Promise.all([raw(base),raw(scene)]);
  let count=0;
  for(let i=0;i<a.length;i+=3){
    if(a[i]===b[i]&&a[i+1]===b[i+1]&&a[i+2]===b[i+2])continue;
    const x=i/3%1672-left,y=Math.floor(i/3/1672)-top;
    assert(allowed(x,y),'outside '+name+' '+[x,y]);
    count++;
  }
  assert(count>range[0]&&count<range[1],name);
  console.log(name,'source pixels changed:',count);
  return {scene,largeScene:await apply(3840,2160)};
}
// The close study occupies (375,158) through (1015,798) on the 1254px
// costume. Fit it at each target resolution, above the eyebrows and ear.
async function fittedCrown(pixels){
  const scale=pixels/1254;
  const width=Math.round(640*scale);
  const shape='M104 377 L131 257 Q174 47 383 76 Q539 93 543 246 L517 317 L455 337 '+
    'L447 444 L391 463 L346 467 L300 441 Q268 400 161 384 L104 384Z';
  const matte=Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="640" height="640"><path fill="white" d="'+shape+'"/></svg>');
  const mask=await sharp(matte,{density:144}).resize(width).blur(5*scale).png().toBuffer();
  const patch=await sharp(input+'/fitted.png').resize(width).composite([{input:mask,blend:'dest-in'}]).png().toBuffer();
  return sharp(input+'/court.png').resize(pixels)
    .composite([{input:patch,left:Math.round(375*scale),top:Math.round(158*scale)}]).png().toBuffer();
}
function regent(fitted=true){
  // Avoid the scrolls and the chancellor's sleeve. The inner contour protects
  // Liu Shan's original eyes, nose and mouth, short of the new silk chin tie.
  const robe='M269 332 L287 198 L332 117 L488 120 L536 199 L517 274 L471 283 L465 359 '+
    'L594 410 L690 491 L726 549 V650 L446 650 L442 693 L198 694 L192 586 L160 561 '+
    'L206 489 L204 476 L162 455 L207 395 L263 383Z';
  const face='M297 307 Q337 306 378 333 L384 384 L348 416 L300 414 L287 395 L283 347Z';
  return insert({name:'Liu Shan court costume',art:fitted?fittedCrown:input+'/court.png',base:dir+'/base-155.png',
    side:715,left:957,top:0,feather:2.6,range:[150000,260000],path:robe+face,
    allowed:(x,y)=>x>145&&y>105&&y<705&&!(x>=295&&x<=370&&y>=340&&y<=370)});
}
async function gaze(){
  // First fit the enlarged brow study inside the head detail, then mask
  // out everything below the bridge of the nose, including the upper lip.
  const close=await sharp(input+'/profile.png').resize(362).png().toBuffer();
  const mask=await sharp(Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="362" height="362"><path fill="white" d="M98 187 L187 100 L282 113 L306 199 L194 230 L117 221Z"/></svg>')).blur(8).png().toBuffer();
  const patch=await sharp(close).composite([{input:mask,blend:'dest-in'}]).png().toBuffer();
  const art=await sharp(input+'/yuan-gaze.png').composite([{input:patch,left:350,top:441}]).png().toBuffer();
  return insert({name:'Yuan Shu gaze',art,base:input+'/191-10.png',
    side:400,left:1272,top:95,feather:2.3,range:[1000,5000],
    path:'M137 205 L175 163 L213 177 L220 211 L176 222 L154 212Z',
    allowed:(x,y)=>x>127&&x<229&&y>154&&y<228});
}
async function render(id){
  if(id==='record-007')return shaodi.render(dir+'/record-007.png',baseline.get(id),
    (_,key)=>strings(id,null,key==='rear'?-1:1,log));
  if(id==='ganlu')return ganlu.render(dir+'/ganlu.png',baseline.get(id),finishGanlu,sweeps);
  if(boards[id])return assemble(dir,id,(_,b,side)=>strings(id,b,side,log),boards[id],oilPanel);
  if(id==='record-155')return regent();
  if(id==='191-10')return gaze();
  if(id==='record-179')return read(input+'/didao.png');
  throw new Error('Missing painting for '+id);
}
async function pack(){
  sharp.cache(false);
  const result={};
  fs.mkdirSync(work,{recursive:true});
  const installed=fs.existsSync(proof+'files.json')?JSON.parse(read(proof+'files.json')):{};
  const art=['191-10','record-179','cap','strand','yuan-gaze','tongtian','profile','model','court','fitted','didao'].map(name=>{
    const meta=JSON.parse(read(input+'/'+name+'.json'));
    assert.equal(meta.sha256,sha(read(input+'/'+name+'.png')));
    assert.deepEqual(meta.inputs,meta.refs.map(f=>sha(read(path.join(input,'..',path.basename(path.dirname(f)),path.basename(f))))));
    return meta;
  });
  for(const {id,target,large,fallback} of rows){
    const rendered=await render(id);
    const scene=rendered.scene||rendered;
    const pair=!!scene.overlay;
    if(!pair){
      const {width,height}=await sharp(scene).metadata();
      assert.deepEqual([width,height],[id==='record-188'?1671:1672,941],id);
    }
    const previous=prior.get(id),files=[];
    for(const [i,dest] of [target,large].entries()){
      const w=i?3840:1672,h=i?2160:941;
      const bytes=pair?(i?scene.uhd:scene.standard):
        await sharp(i&&rendered.largeScene?rendered.largeScene:scene).resize(w,h,{fit:'cover',position:'centre'}).webp({quality:94,effort:3,smartSubsample:true}).toBuffer();
      const {width,height}=await sharp(bytes).metadata();
      assert.deepEqual([width,height],[w,h]);
      files.push(sha(bytes));
      assert.notEqual(previous[i],files[i]);
      for(const f of !i&&fallback?[target,fallback]:[dest]){
        if(install){
          const known=[previous[i],files[i],installed[id]?.files[i]];
          assert(known.includes(sha(read(f))),'unexpected local edit '+f);
        }else assert.equal(sha(read(f)),files[i],f);
      }
      if(install)fs.writeFileSync(work+id+'.'+w,bytes);
    }
    result[id]={previous,files,source:sha(scene.overlay||scene)};
    if(rendered.largeScene)result[id].largeSource=sha(rendered.largeScene);
    console.log(id,files.map(h=>h.slice(0,9)).join(' '));
  }
  const evidence={'files.json':JSON.stringify(result,null,2),'threads.csv':log.join('\n'),'prompts.json':JSON.stringify(art,null,2)};
  const edges=['id,cx,cy,front_x0,front_y0,front_x1,front_y1,rear_x0,rear_y0,rear_x1,rear_y1,front_mid_x,front_mid_y,head_width'];
  for(const [id,b] of Object.entries(boards)){
    const points=[b.c,...rim(b,1),...rim(b,-1),project(b,1,0)];
    edges.push([id,...points.flat().map(v=>+(2*v).toFixed(5)),2*b.head].join(','));
  }
  evidence['rims.csv']=edges.join('\n');
  const curves=['end,number,x0,y0,x1,y1,x2,y2,x3,y3'];
  for(const [end,paths] of Object.entries(sweeps))paths.forEach((path,i)=>{
    curves.push([end,i+1,...path.flat().map(n=>n.toFixed(5))].join(','));
  });
  evidence['ganlu.csv']=curves.join('\n');
  assert.equal(log.length,265);
  if(install){
    for(const {id,target,large,fallback} of rows){
      fs.copyFileSync(work+id+'.1672',target);
      fs.copyFileSync(work+id+'.3840',large);
      if(fallback)fs.copyFileSync(target,fallback);
    }
  }
  for(const [file,data] of Object.entries(evidence)){
    if(install)fs.writeFileSync(proof+file,data+'\n');
    else assert.equal(read(proof+file,'utf8'),data+'\n');
  }
}
if(require.main===module)pack().catch(e=>{console.error(e);process.exitCode=1});
module.exports={rows,regent,gaze};
