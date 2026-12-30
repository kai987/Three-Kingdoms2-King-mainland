'use strict';
const sharp=require('sharp'),covers=require('../art40/scope.json');
const {root,original}=require('./scope.cjs');
// [cover, center X, center Y, width] on the 280px wide inspection prints.
const faces={
 3:[['record-004',218,58,48]],6:[['record-007',149,60,40]],
 9:[['record-106',189,57,29],['spring-town',248,35,44],['196-06',111,58,42]],
 10:[['record-143',232,27,36]],600:[['ganlu',232,42,51]],
 1182:[['record-101',227,78,67]],1184:[['record-007',215,33,56],['record-012',259,54,48],['record-105',169,49,48]],
 1187:[['record-004',120,73,55]],1198:[['191-10',128,50,70],['190-01',192,51,50]],
 1199:[['record-020',230,33,50]],1217:[['record-012',136,53,55],['198-03',145,52,51],['197-07',197,40,52]],
 1218:[['record-111',132,50,50]],1225:[['record-123',214,36,64]],1231:[['202-06',221,40,51]],1232:[['202-06',117,57,51]],
 1238:[['211-07-tongguan',103,58,59],['212-06',166,49,56]],1244:[['record-062',145,46,59]],
 1248:[['record-155',216,58,53],['227-02',117,37,46]],1249:[['record-067',192,55,60],['record-197',157,65,62]],
 1251:[['record-068',205,43,58]],1265:[['record-188',223,48,64]],1275:[['record-201',123,60,66]],1286:[['record-168',110,50,56]]
};
async function prepare(){
 for(const [i,refs] of Object.entries(faces)){
  const parts=[];
  for(const [id,x,y,w] of refs){
   const pic=sharp(original(covers.find(r=>r.id===id).large)),m=await pic.metadata();
   const k=m.width/280,width=Math.round(w*k),height=Math.round(w*1.12*k);
   const left=Math.min(m.width-width,Math.max(0,Math.round(x*k-width/2)));
   const top=Math.min(m.height-height,Math.max(0,Math.round(y*k-height/2)));
   parts.push({input:await pic.extract({left,top,width,height}).resize(250,280).png().toBuffer(),left:250*parts.length,top:0});
  }
  await sharp({create:{width:250*parts.length,height:280,channels:3,background:'#000'}}).composite(parts).png().toFile(root+'ref/c'+i+'.png');
 }
}
if(require.main===module)prepare().catch(e=>{console.error(e);process.exitCode=1});
module.exports=faces;
