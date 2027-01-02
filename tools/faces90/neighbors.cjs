// Group potentially similar faces by the changed portrait for visual review.
'use strict';
const fs=require('node:fs'), {chromium}=require('../browser-tests/node_modules/playwright');
const data=require('../../docs/verification/faces90/angles.json');
const subjects=require("../../docs/verification/faces90/subjects.json");
const {pathToFileURL}=require('node:url');
async function review(){
 const b=await chromium.launch();
 try{
  for(const [size,min] of [[110,.85],[54,.80]]){
   const p=await b.newPage();
   const html=[];
   for(const [key,{review}] of Object.entries(data)){
    const rows=review.filter(([similarity])=>similarity>=min);
    if(!rows.length)continue;
    const add=(file,caption)=>'<figure><img width="'+size+'" height="'+size+'" src="'+pathToFileURL(file).href+'"><figcaption>'+caption+'</figcaption></figure>';
    for(let i=0;i<rows.length;i+=9){
     html.push('<section>'+add(subjects.find(t=>t.key===key).file,key)+
      rows.slice(i,i+9).map(([score,file])=>add(file,score.toFixed(3))).join('')+'</section>');
    }
   }
   const tmp='build/faces90/neighbors'+Math.round(min*100);
   fs.writeFileSync(tmp+'.html','<style>body{margin:0;background:#13201e;color:#fff;font:10px/13px system-ui;text-align:center}section{display:flex}img{display:block}figure{margin:0}figure:first-child{background:#923e23}</style>'+html.join(''));
   await p.setViewportSize({width:size*10,height:(size+13)*html.length});
   await p.goto(pathToFileURL(tmp+'.html').href);
   await p.evaluate(()=>Promise.all([...document.images].map(i=>i.decode())));
   await p.screenshot({path:tmp+'.png',fullPage:true});
   await p.close();
  }
 }finally{await b.close()}
}
review().catch(e=>{console.error(e);process.exitCode=1});
