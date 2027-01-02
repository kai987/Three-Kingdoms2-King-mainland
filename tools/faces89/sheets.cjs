// Browser contact sheets at the actual pose, sorted by shoulder space.
'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs');
const dir='build/faces89/';
fs.mkdirSync(dir,{recursive:true});
const rows=fs.readFileSync('docs/verification/faces89/survey.csv','utf8').trim().split('\n').slice(1).map(line=>line.split(','));
async function inspect(){
 const b=await chromium.launch();
 try{
  const group=process.argv.slice(2).map(Number);
  const indices=group.length?group:rows.map((_,i)=>i);
  const size=group.length?180:54,cols=group.length?5:24,batch=cols*(group.length?6:16);
  for(let j=Number(process.env.START||0);j<indices.length;j+=batch){
   const p=await b.newPage();
   const ids=indices.slice(j,j+batch);
   await p.setViewportSize({width:size*cols,height:(size+10)*Math.ceil(ids.length/cols)});
   const markup=ids.map(i=>{
    const file=rows[i][3];
    return '<article><img width="'+size+'" height="'+size+'" src="../../'+file+'">'+i+'</article>';
   }).join('');
   fs.writeFileSync(dir+'check.html','<style>body{margin:0;background:#13201e;color:#fff;display:grid;grid-template-columns:repeat('+cols+',1fr);font:9px/10px sans-serif;text-align:center}img{display:block}</style>'+markup);
   await p.goto(require('node:url').pathToFileURL(dir+'check.html').href);
   await p.evaluate(()=>Promise.all([...document.images].map(i=>i.decode())));
   await p.screenshot({path:dir+(group.length?'detail':'grid')+j+'.png'});
   await p.close();
  }
 }finally{await b.close()}
}
inspect().catch(e=>{console.error(e);process.exitCode=1});
