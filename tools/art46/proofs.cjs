// Printed proofs are reduced inspection copies. They are never loaded by the game.
'use strict';
const sharp=require('sharp'),fs=require('fs');
const {base,scope,root,original}=require('./scope.cjs');
const refs=require('./references.cjs');
const docs='docs/verification/art46/';
async function sheet(file,data,n,w,h=w){
 const parts=[];
 for(const [index,entry] of data.entries()){
  const i=entry.id;
  const image=i?sharp('game/'+base[i].path).flop(base[i].mirror):sharp(entry.ref);
  const label=entry.label||i+'';
  const padded=await image.resize(w,h,{fit:'contain',background:'#201d18'}).png().toBuffer();
  const caption=Buffer.from('<svg width="'+w+'" height="23"><text x="6" y="16" font-size="14" fill="#f0ddba">'+label+'</text></svg>');
  const left=index%n*(w+3),top=Math.floor(index/n)*(h+26);
  parts.push({input:padded,left,top},{input:caption,left,top:top+h});
 }
 const b=await sharp({create:{width:(w+3)*n-3,height:(h+26)*Math.ceil(data.length/n)-3,channels:3,background:'#201d18'}}).composite(parts).jpeg({quality:92,chromaSubsampling:'4:4:4'}).toBuffer();
 fs.writeFileSync(docs+file+'.jpg',b);
}
async function proof(){
 const official=scope.filter(i=>/royal/i.test(base[i].group));
 await sheet('crowns',official.map(id=>({id})),5,244);
 const cards=[];
 for(const k of Object.keys(refs)){
  cards.push({ref:root+'ref/c'+k+'.png',label:refs[k].map(x=>x[0]).join(' / ')},{id:Number(k)});
 }
 await sheet('covers',cards,4,248);
 const pano=original('game/assets/loading/history/record-183.webp');
 const crop=await sharp(pano).extract({left:745,top:80,width:488,height:488}).png().toBuffer();
 await sheet('light',[{ref:crop,label:'183 / Xincheng'},...[1169,1172,1175,1184,1238,1265,1286,1070,1091,1283,1302].map(id=>({id}))],4,302);
 const {review}=require('../../docs/verification/art46/audit.json');
 await sheet('pairs',review.flatMap(([a,b])=>[{id:a},{id:b}]),12,117);
 const rows=scope.map(id=>({id}));
 for(let i=0;i<rows.length;i+=65)await sheet('roster-'+(i/65+1),rows.slice(i,i+65),10,149);
}
proof().catch(e=>{console.error(e);process.exitCode=1});
