// Contact sheets for visual inspection. No game files are written.
const fs=require('fs'),sharp=require('sharp');
const b='build/m523/',d='docs/verification/map-523/';
const rows=fs.readFileSync(d+'people.jsonl','utf8').trim().split('\n').map(JSON.parse);
const focus=rows.slice(0,1220).filter(r=>r.focus).sort((a,b)=>b.age-a.age||b.changed-a.changed||(b.maximum||0)-(a.maximum||0));
const crowns=rows.filter(r=>r.n>=1220||['曹丕','曹叡','曹睿','曹芳','曹髦','曹奂','刘禅','刘协','刘辩','刘宏','孙亮','孙休','孙皓','司马炎','袁术','曹操','刘备','孙权','王莽'].includes(r.name));
const files={};
async function sheet(key,ids,vs,side,cols){
 const label=42,w=side*vs.length+label+4, h=side+3, layers=[];
 for(const [j,r] of ids.entries()){
  const x=j%cols*w,y=Math.floor(j/cols)*h;
  layers.push({input:Buffer.from('<svg width="42" height="50"><text x="0" y="22" font-size="16" fill="#fff" font-family="Arial">'+r.n+'</text><text x="0" y="41" font-size="14" fill="#f9c">'+(r.maximum??'-')+'</text></svg>'),left:x,top:y});
  for(const [idx,v] of vs.entries()){
   const path=(v===522?'game':v===520?'build/m522/old/game':'build/m'+(v+1)+'/old/game')+r.path;
   const input=await sharp(path).resize(side,side).flop(r.flips[[516,517,518,519,520,522].indexOf(v)]).png().toBuffer();
   layers.push({input,left:x+label+idx*side,top:y});
  }
 }
 await sharp({create:{width:w*cols,height:h*Math.ceil(ids.length/cols),channels:3,background:'#182929'}}).composite(layers).jpeg({quality:92}).toFile(b+key+'.jpg');
 files[key]=ids.map(r=>r.n+' '+r.name);
}
(async()=>{
 await sheet('wang',[rows[681]],[516,519,520,522],274,1);
 await sheet('crowns',crowns,[522],188,5);
 const sets=[[813,1040,698,1057,1090,713,767,875,489,455,804,1087],[995,864,874,1109,621,1093,1023,911,1089,653,1085,1081]];
 for(const [j,group] of sets.entries())await sheet('extra'+j,group.map(i=>rows[i]),[520,522],152,3);
 await sheet('imperial',[1220,1221,1222,1223,1173,1164,1162,1172,1159].map(i=>rows[i]),[522],285,3);

 for(let j=0;j<focus.length;j+=44)await sheet('age'+j/44,focus.slice(j,j+44),[516,520,522],77,4);
 fs.writeFileSync(b+'ids.json',JSON.stringify(files));
})().catch(e=>{console.error(e);process.exitCode=1});
