// Mobile close-ups, generated outside the game. Full views always open the
// exact shipping originals. Only the detail crops mirror the in-game poses.
'use strict';
const sharp=require('sharp');
const fs=require('node:fs');
const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const {original,base,chosen}=require('./reference.cjs');
const {boards}=require('../art40/regalia.cjs');
const rows=require('../art40/scope.json');
const names=['汉灵帝 · 卷叶金饰','曹丕 · 回纹竖饰','曹叡 · 龙纹金片','汉献帝 · 花形圆饰','汉献帝 · 花叶纹','汉献帝 · 宽底花边','曹髦 · 保留动态垂旒','袁术 · 金饰竖带','刘备 · 双回纹','孙权 · 双栏花纹','司马炎 · 盘龙纹'];
const data=process.env.ART44_INPUT||'build/art44/input';
const dir='build/art31/local/covers40/joins/',proof='docs/verification/art44/';
const sha=b=>createHash('sha256').update(b).digest('hex');
const list=['type,id,name,changed,previous,current'];
const layout={covers:[],portraits:[],others:[]};
async function item(group,key,title,note,file,crop,mirror,reference,full){
 const changed=group!=='others';
 const old=original(file),now=fs.readFileSync(file);
 assert.equal(!old.equals(now),changed,file);
 list.push([group,key,title,Number(changed),sha(old),sha(now)].join(','));
 const parts=[];
 for(const [i,img] of (changed?[old,now]:[now]).entries()){
   let picture=sharp(img).extract(crop);
   if(mirror)picture=picture.flop();
   const src=key+'-'+i+'.jpg';
   await picture.jpeg({quality:98,chromaSubsampling:'4:4:4'}).toFile(dir+src);
   parts.push(src);
 }
 if(!full){
  full=key+'.webp';
  fs.writeFileSync(dir+full,now);
 }
 if(reference){
  const {sheet,left,top,width,height}=reference;
  await sharp(data+'/'+sheet+'.jpg').extract({left,top,width,height}).flop(!!mirror)
    .jpeg({quality:98}).toFile(dir+key+'-ref.jpg');
 }
 layout[group].push({key,title,note,parts,full,ref:reference?key+'-ref.jpg':null});
}
async function contact(group,name,w,h,cols){
 const views=layout[group].flatMap(row=>row.parts);
 const imgs=[];
 for(const [i,file] of views.entries()){
  const input=await sharp(dir+file).resize(w,h,{fit:'contain',background:'#101918'}).png().toBuffer();
  imgs.push({input,left:i%cols*(w+4),top:Math.floor(i/cols)*(h+6)});
 }
 await sharp({create:{width:cols*(w+4),height:Math.ceil(views.length/cols)*(h+6),channels:3,background:'#101918'}})
    .composite(imgs).jpeg({quality:96}).toFile(proof+name+'.jpg');
}
async function build(){
 fs.mkdirSync(dir,{recursive:true});
 for(const tile of [7,8,9,10,0,1,2,3,4,5,11,6]){
  const row=rows.find(r=>tile===6?r.movingRegalia:tile===11?r.bowedRegalia:boards[r.id]?.tile===tile);
  const k=tile>6?tile-1:tile;
  const ref=tile===6||tile===11?null:{sheet:'oc',left:k%4*352,top:Math.floor(k/4)*352,width:352,height:352};
  const [left,top,width]=tile===6?[2940,90,800]:tile===11?[1674,352,386]:boards[row.id].crop.map(x=>Math.round(x*3840/1672));
  await item(tile===6?'others':'covers',row.id,row.cn,names[tile]||'刘辩 · 保留朱色冕板，补齐前后十二旒',row.large,
   {left,top,width,height:Math.round(width*.81)},false,ref,'../4k/'+row.id+'.webp');
 }
 const keep=Object.keys(base).map(Number).filter(id=>base[id].look.includes('冕服')&&!chosen.includes(id));
 assert.equal(keep.length,14);
 for(const id of [...chosen,...keep]){
  const b=base[id],i=chosen.indexOf(id),file='game/'+b.path,w=(await sharp(file).metadata()).width;
  const ref=i<0?null:{sheet:'originalportraits',left:i%3*380,top:Math.floor(i/3)*193,width:374,height:187};
  const title=b.name+' · '+b.look;
  const detail=['方折回纹与横簪','双回纹与金边','卷云纹与金簪','与壮年共用纹样','龙纹金片与红宝石'][i]||'保留原有冠座';
  await item(i<0?'others':'portraits','p'+id,title,detail,file,
    {left:Math.round(w*.09),top:0,width:Math.round(w*.82),height:Math.round(w*.43)},b.mirror,ref);
 }
 await contact('covers','covers',338,274,4);
 await contact('portraits','portraits',612,321,2);
 await contact('others','retained',382,202,3);
 fs.writeFileSync(proof+'comparison.csv',list.join('\n')+'\n');
 const template=fs.readFileSync('tools/art44/gallery.html','utf8');
 fs.writeFileSync(dir+'index.html',template.replace('@DATA@',JSON.stringify(layout)));
 console.log('Crown details',Object.values(layout).map(a=>a.length));
}
build().catch(e=>{console.error(e);process.exitCode=1});
