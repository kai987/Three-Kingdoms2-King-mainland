// Export individual, unlabelled layers from the local UI 3.7 delivery.
const fs=require('node:fs'),path=require('node:path'),{pathToFileURL}=require('node:url');
const {execFileSync}=require('node:child_process');
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const root=path.resolve(process.argv[2]||'build/ui44/delivery');
const out=path.resolve(process.argv[3]||'build/restore37/export');
const art=path.join(root,'素材');
const {boards:[title],masters}=JSON.parse(fs.readFileSync(path.join(root,'图层数据.json')));
const banner=title.kids.find(k=>k.n==='題簽'),menu=title.kids.find(k=>k.n.startsWith('主選單'));
fs.mkdirSync(out,{recursive:true});
function layer(k){
 const [W,H]=k.size,[x,y,w,h]=k.crop||[0,0,W,H];
 const mask=k.outline?'path(evenodd,&quot;'+k.outline+'&quot;)':
   k.round?'polygon('+k.round.map(([a,b])=>a+'% '+b+'%').join(',')+')':'none';
 return `<div style="left:${k.x}px;top:${k.y}px;width:${k.w}px;height:${k.h}px;clip-path:${mask};opacity:${k.op??1}">
  <img src="${pathToFileURL(path.join(art,k.file))}" style="left:${-x*k.w/w}px;top:${-y*k.h/h}px;width:${W*k.w/w}px;height:${H*k.h/h}px"></div>`;
}
(async()=>{
 const b=await chromium.launch({channel:'chromium'});
 try{
  const p=await b.newPage({deviceScaleFactor:2});
  async function save(name,width,height,layers){
   const file=path.join(out,name);
   fs.writeFileSync(file+'.html','<!doctype html><style>body{margin:0}div,img{position:absolute;overflow:hidden}</style>'+layers.map(layer).join(''));
   await p.setViewportSize({width,height});
   await p.goto(pathToFileURL(file+'.html').href);
   await p.evaluate(()=>Promise.all([...document.images].map(img=>img.decode())));
   await p.screenshot({path:file+'.png',omitBackground:true});
   execFileSync('cwebp',['-quiet','-lossless',file+'.png','-o',file+'.webp']);
  }
  await save('title',498,163,banner.kids.slice(0,4).map(k=>({...k,x:k.x-5,y:k.y-5})));
  const flag=masters.main3.kids[1];
  await save('standard',flag.w,flag.h,[{...flag,x:0,y:0}]);
  await save('finial',382,16,masters.divider.kids);
  await save('emblems',330,54,menu.kids.filter(k=>k.kids).map((k,i)=>({...k.kids[0],x:66*i})));
  await save('gilt',141,154,masters.action3.kids.slice(0,2));
  const vector=file=>path.join(art,'04-vector',file+'.svg');
  fs.writeFileSync(path.join(out,"portrait-knot.svg"),fs.readFileSync(vector("portrait-knot"),"utf8").replace("<svg ","<svg viewBox=\"0 0 205 240\" preserveAspectRatio=\"none\" "));
  fs.writeFileSync(path.join(out,'main-selected.svg'),fs.readFileSync(vector('main-step'),'utf8')
    .replace('<svg ','<svg viewBox="0 0 402 72" preserveAspectRatio="none" '));
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
