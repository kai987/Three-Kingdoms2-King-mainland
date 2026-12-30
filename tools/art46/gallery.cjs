// The same bytes as the installed files, with air-light and brushwork references.
'use strict';
const fs=require('fs'),paths=require('node:path');
const styleRefs=process.env.ART46_INPUT?paths.resolve(process.env.ART46_INPUT,'../../art45/ref'):'build/art45/ref';
const {root,scope,base,original}=require('./scope.cjs');
const refs=require('./references.cjs');
const covers=require('../art40/scope.json');
const approved=require('../../docs/verification/art45/installed.json');
const parents={4:3,5:3,7:6,8:6,11:9,12:10,13:9,14:10,599:600,1200:1199,1201:1199,1243:1244,1247:1248,1250:1251,1264:1265};
const dir='build/art31/local/covers40/oil46/';
const first={1169:'cao',1172:'liu',1175:'sun'};
const order=[3,6,9,10,600,1182,1184,1187,1198,1199,1217,1218,1225,1231,1232,1238,1244,1248,1249,1251,1265,1275,1286];
async function run(){
 fs.mkdirSync(dir,{recursive:true});
 const list=[];
 const used=new Set(['record-183']);
 const rows=scope.slice().sort((a,b)=>(order.includes(a)?-100+a/1e5:a)-(order.includes(b)?-100+b/1e5:b));
 for(const i of rows){
  const r=base[i],path='game/'+r.path,was=approved['/'+r.path];
  const file=fs.readFileSync(path);
  const old=was?require('../art45/assemble.cjs').original(path):original(path);
  for(const [suffix,data] of [['',file],['-old',old]])fs.writeFileSync(dir+i+suffix+'.webp',data);
  const ref=parents[i]||i;
  let coversFor=refs[ref]?.map(v=>v[0])||[];
  if(was){
   const p=i<=1171?1169:i<=1174?1172:1175;
   coversFor=[['river-dusk','record-030','record-143'],['212-12','record-148','record-154'],['215-08','record-163']][(p-1169)/3];
   fs.copyFileSync(paths.join(styleRefs,first[p]+'.png'),dir+i+'-cover.png');
  }else if(refs[ref])fs.copyFileSync(root+'ref/c'+ref+'.png',dir+i+'-cover.png');
  for(const id of coversFor)used.add(id);
  list.push({i,name:r.name,look:r.look,flip:r.mirror,kind:was?'定稿':r.group.toLowerCase().includes('royal')?'冕服':i>=1269||i>1000&&i<1169?'域外':'其他',covers:coversFor});
 }
 const titles={};
 for(const id of used){
  const r=id==='record-183'?{cn:'诸葛恪围新城',target:'game/assets/loading/history/record-183.webp'}:covers.find(x=>x.id===id);
  fs.writeFileSync(dir+id+'.webp',original(r.target));
  titles[id]=r.cn||r.title;
 }
 const html=fs.readFileSync('tools/art46/gallery.html','utf8').replace('/*DATA*/',JSON.stringify({list,titles}));
 fs.writeFileSync(dir+'index.html',html);
 console.log(dir,list.length,used.size);
}
run().catch(e=>{console.error(e);process.exitCode=1});
