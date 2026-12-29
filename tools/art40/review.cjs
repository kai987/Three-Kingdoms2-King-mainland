'use strict';
// Review exports only. Read the exact deployed WebPs, including fallback names.
const sharp=require('sharp');
const rows=require('./scope.json');
const ganlu=require('./ganlu.cjs');
const {boards,rim}=require('./regalia.cjs');
const fs=require('node:fs');
const {execFileSync}=require('node:child_process');
const assert=require('node:assert/strict');
const proof='docs/verification/art40/';
async function sheet(name,tiles,w,h,columns,quality=92){
  await sharp({create:{width:w*columns,height:h*Math.ceil(tiles.length/columns),channels:3,background:'#101917'}})
    .composite(tiles.map((input,i)=>({input,left:i%columns*w,top:Math.floor(i/columns)*h})))
    .jpeg({quality}).toFile(proof+name+'.jpg');
}
async function run(){
  const metadata=['id,centre_x,centre_y,front_x,front_y,rear_x,rear_y,material,front_strings,rear_strings'];
  const crowns=[];
  for(const [id,b] of Object.entries(boards)){
    const [left,top,w]=b.crop;
    const point=([x,y])=>[left+x*w/512,top+y*w/512];
    const centres=[1,-1].map(side=>{
      const [p,q]=rim(b,side);
      return point(p.map((v,k)=>(v+q[k])/2));
    });
    metadata.push([id,...point(b.c),...centres.flat(),b.coral?'coral':'jade',12,12].join(','));
    crowns.push(await sharp(rows.find(r=>r.id===id).target)
      .extract({left,top,width:w,height:w}).resize(424).png().toBuffer());
  }
  const moving=rows.find(r=>r.movingRegalia);
  const centres=Object.values(ganlu.motion).map(({rim:[p,q]})=>
    p.map((v,k)=>Math.round([1237,22][k]+(v+q[k])/2*[435/1000,366/840][k])));
  const centre=centres[0].map((v,k)=>(v+centres[1][k])/2);
  metadata.push(['ganlu',...centre,...centres.flat(),'coral',12,12].join(','));
  const curves=['end,number,x0,y0,x1,y1,x2,y2,x3,y3'];
  for(const [side,arc] of Object.entries(ganlu.motion)){
    ganlu.paths(arc).forEach((curve,i)=>curves.push([side,i+1,...curve.flat().map(v=>v.toFixed(3))].join(',')));
  }
  fs.writeFileSync(proof+'ganlu.csv',curves.join('\n')+'\n');
  const detail=await Promise.all([ganlu.original(true),moving.large].map(image=>
    sharp(image).extract({left:2940,top:210,width:800,height:552}).png().toBuffer()));
  await sheet('ganlu-detail',detail,800,556,1,98);
  crowns.push(await sharp(moving.large).extract({left:2940,top:90,width:800,height:800}).resize(424).png().toBuffer());
  const young=require('./shaodi.cjs');
  const mid=side=>young.centre(side).map((v,k)=>(k?148:674)+v*(k?231/530:248/570));
  const f=mid('front'),r=mid('rear');
  metadata.push(['record-007',...f.map((v,k)=>(v+r[k])/2),...f,...r,'jade',12,12].join(','));
  crowns.push(await sharp(rows.find(row=>row.bowedRegalia).large)
    .extract({left:1674,top:352,width:386,height:386}).resize(424).png().toBuffer());
  fs.writeFileSync(proof+'crowns.csv',metadata.join('\n')+'\n');
  await sheet('crowns',crowns,426,426,4,97);
  const weapons=[];
  for(const [id,left,top] of [['changban',1222,0],['record-134',1222,124]]){
    const file=rows.find(r=>r.id===id).target;
    const last=execFileSync('git',['show','e7edbcbd575963f892439928db1039410f2ed74b:'+file]);
    for(const f of [last,file])weapons.push(await sharp(f).extract({left,top,width:450,height:410})
      .resize(720).png().toBuffer());
  }
  await sheet('weapons',weapons,724,660,2,97);
  const input=process.env.ART40_INPUT || 'build/art40/input';
  const heroes=rows.filter(row=>row.hero).flatMap(({id,target})=>[
    execFileSync('git',['show','b0fb8a1ee17540b07b8ee4eb98a9aea8e7c6cb81:'+target],{maxBuffer:8<<20}),
    input+'/'+id+'.png',target
  ]);
  await sheet('heroes',await Promise.all(heroes.map(file=>sharp(file).resize(800,450).png().toBuffer())),806,456,3,96);
  for(const [name,ids] of Object.entries({
    halberds:['record-012','198-03'],
    gestures:['249-01','red-fleet','234-02'],
    lances:['211-07-tongguan','record-169']
  })){
    const pairs=ids.flatMap(id=>[input+'/'+id+'.png',rows.find(r=>r.id===id).target]);
    const tiles=await Promise.all(pairs.map(file=>sharp(file).resize(894,503).png().toBuffer()));
    await sheet(name,tiles,900,509,2,95);
  }
  const listing=[];
  for(let i=0;i<rows.length;i+=16){
    const group=rows.slice(i,i+16),name='covers-'+(1+i/16);
    const tiles=await Promise.all(group.map(({target})=>sharp(target).resize(478,269).png().toBuffer()));
    await sheet(name,tiles,480,271,4);
    listing.push('## [第 '+(1+i/16)+' 組]('+name+'.jpg)','', '!['+group[0].title+' 等 '+group.length+' 幅]('+name+'.jpg)','',
      '| 順序 | 封面 | 編號 |','|---:|---|---|',...group.map((r,j)=>
        '| '+(i+j+1)+' | ['+r.title+'](../../../'+r.target+')'+(r.special?' ★':'')+(r.movingRegalia?'（舊構圖修訂十二旒）':'')+' | ['+r.id+'](../../../'+r.large+') |'), '');
  }
  fs.writeFileSync(proof+'index.md',['# 寫實歷史油畫校閱','',
    '每排由左至右，依次向下。點標題看遊戲標準版，點編號看放大輸出。★ 為本次指定的十五幅。','',...listing].join('\n'));
  const read=name=>new Map(fs.readFileSync('docs/verification/'+name+'.csv','utf8').trim().split(/\r?\n/).slice(1)
    .map(line=>line.split(',')).map(([file,...values])=>[file,values]));
  const before=read('art31/before'),after=read('art40/after');
  const keys=rows.map(r=>(r.fallback||r.target).slice('game/assets/loading/'.length));
  const revised=new Set(keys);
  assert.equal(after.size,before.size);
  for(const [key,values] of before){
    assert(after.has(key),key);
    if(!revised.has(key))assert.deepEqual(after.get(key).slice(-2),values.slice(-2),key);
  }
  for(const table of [before,after]){
    const mean=i=>keys.reduce((sum,key)=>sum+Number(table.get(key)[i]),0)/keys.length;
    console.log('mean edge',mean(2).toFixed(2),'chroma',mean(3).toFixed(2),'max MAE',Math.max(...keys.map(k=>+table.get(k)[7])));
  }
  console.log('reference edge and chroma',before.get('history/record-183.webp').slice(2,4));
}
run().catch(error=>{console.error(error);process.exitCode=1});
