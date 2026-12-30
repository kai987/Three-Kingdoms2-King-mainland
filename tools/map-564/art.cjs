// Register the painted board edges in source pixels. The rear curtain hangs
// behind the cap and hair. Only its visible portion survives the silhouette.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict'),sharp=require('sharp');
sharp.concurrency(1);sharp.cache(false);
const dir='docs/verification/map-564/',sha=b=>require('node:crypto').createHash('sha256').update(b).digest('hex');
// id, material, front edge, rear edge, visible rear profile, drop, crop, sheet cell.
const rows=[
 ['0526','jade',[279,143,506,98],[770,277,963,256],'M763 270Q851 368 826 500H1000V240Z',264,[465,380,540,0]],
 ['0945','jade',[281,147,492,106],[778,262,963,245],'M758 241Q840 327 850 475H1000V220Z',296,[465,450,580,0]],
 ['0501','coral',[289,151,509,103],[753,273,961,250],'M727 255Q828 330 834 490H1000V230Z',268,[470,420,560,0]],
 ['0345','coral',[131,108,265,74],[371,175,486,166],'M365 166Q426 200 420 302H510V152Z',144,[480,460,580,0],0],
 ['0529','coral',[433,79,503,100],[151,189,263,193],'M120 179H265Q206 211 207 315H120Z',148,[555,450,560,1],1],
 ['0530','coral',[137,94,244,72],[370,179,491,173],'M370 165Q429 198 422 330H510V165Z',164,[460,490,580,0],2],
 ['0578','jade',[137,94,237,73],[371,179,485,177],'M367 164Q431 204 421 333H515V164Z',164,[445,490,580,0],3],
 ['0554','jade',[588,62,917,95],[337,161,650,198],'M303 149H471V206Q407 232 396 368H303Z',220,[535,340,540,0]],
 ['0952@royal','jade',[562,69,956,101],[343,191,713,210],'M310 177H490V238Q422 281 425 392H310Z',207,[530,335,480,1]],
 ['0032@royal','jade',[370,115,940,99],[270,240,764,252],'M245 221H438L442 321Q423 345 425 425H245Z',181,[515,325,480,0]],
 ['0521@royal','jade',[505,73,1007,166],[268,181,766,233],'M230 160H494V221Q394 271 390 425H230Z',205,[545,350,480,1]],
 ['0553@royal','jade',[306,95,650,101],[209,189,533,192],'M174 180H334V199Q274 241 271 320H174Z',158,[510,355,480,0],4],
 ['0553@royal','jade',[306,95,650,101],[209,189,533,192],'M174 180H332V199Q272 243 265 320H174Z',158,[505,355,480,0],5]
];
function ornaments(side,material,front,rear,profile,drop){
 const palette=material==='coral'?['#ffedd2','#ff9a71','#dd5139','#8a2425','#ff8360']:
  ['#fffefa','#fff9e6','#dedac8','#958675','#f9dfac'];
 function gradient(id,p){
  return '<radialGradient id="'+id+'" cx=".34" cy=".28" r=".78">'+
   p.map((c,i)=>'<stop offset="'+[0,.24,.59,.91,1][i]+'" stop-color="'+c+'"/>').join('')+'</radialGradient>';
 }
 function curtain([x0,y0,x1,y1],back){
  const step=drop*(back ? .75 : 1)/12.5,r=Math.min(step*.36,(x1-x0)/29,side*.0063);
  let body='';
  for(let i=0;i<12;i++){
   const t=i/11,x=x0+(x1-x0)*t,y=y0+(y1-y0)*t-(back?0:Math.sin(t*Math.PI)*side*.002);
   body+='<g data-strand="'+i+'" transform="translate('+x+' '+y+')"><path d="M0 -1V'+12*step+'" stroke="#653c1b" stroke-width="'+r*.49+'"/><path d="M-.3 -1V'+12*step+'" stroke="#eaba65" stroke-width="'+r*.24+'"/>';
   for(let j=1;j<=12;j++){
    const u=step*j,k=r*(j===12?1.13:1);
    body+='<circle cy="'+(u-step*.5)+'" r="'+r*.33+'" fill="url(#gold)"/>'+
     '<circle cy="'+u+'" r="'+k+'" fill="url(#bead)" stroke="#562f1d" stroke-opacity=".53" stroke-width="'+r*.13+'"/>'+
     '<circle cx="'+(-k*.28)+'" cy="'+(u-k*.4)+'" r="'+k*.17+'" fill="#fffbe2" opacity=".92"/>';
   }
   body+='</g>';
  }
  return back?'<g clip-path="url(#visible)" opacity=".91">'+body+'</g>':body;
 }
 const svg='<svg xmlns="http://www.w3.org/2000/svg" width="'+side+'" height="'+side+'"><defs>'+
   gradient('bead',palette)+gradient('gold',['#ffedc2','#ffcd77','#c88b45','#713818','#ffd491'])+
   '<clipPath id="visible"><path d="'+profile+'"/></clipPath></defs>'+curtain(rear,true)+curtain(front,false)+'</svg>';
 assert.equal(svg.match(/data-strand/g).length,24);
 return Buffer.from(svg);
}
async function pack(){
 const data=[],chips=[];
 let court=fs.readFileSync('game/court-rulers.js','utf8'),officers=fs.readFileSync('game/officer-paintings.js','utf8');
 for(const [name,material,front,rear,mask,drop,frame,cell] of rows){
  const source=dir+(cell==null?name.slice(0,4):cell<4?'four':'sun')+'.png';
  const side=cell==null?1254:cell<4?627:887;
  const id='san14-candidate-'+name,person=id.split('@')[0],late=cell===5,royal=id.includes('@');
  const owner=court.includes('"'+person+'"');
  const path='/assets/'+(owner?'court/rulers/':'officers/')+(royal?'imperial/':'')+(late?'later/':'')+person+'.webp';
  const img=sharp(source),meta=await img.metadata();
  assert.equal(meta.width,side*(cell==null?1:2));
  if(cell!=null)img.extract({left:cell%2*side,top:cell<4?Math.floor(cell/2)*side:0,width:side,height:side});
  const bytes=await img.composite([{input:ornaments(side,material,front,rear,mask,drop)}]).webp({quality:95,smartSubsample:true}).toBuffer();
  fs.writeFileSync('game'+path,bytes);
  if(!royal){
   const pattern=new RegExp('("'+id+'": )\\d+');
   if(owner)court=court.replace(pattern,'$1'+side);
   else officers=officers.replace(pattern,'$1'+side);
  }
  const coords=late?[242,side,...frame]:frame;
  const matches=[...officers.matchAll(new RegExp('"'+id+'":\\[[^\\]]+\\]','g'))];
  assert(matches.length);
  officers=officers.replace(matches[late?1:0][0],'"'+id+'":'+JSON.stringify(coords));
  const n=data.length;
  for(const compact of [false,true]){
   const item=sharp(bytes),span=Math.round(side*frame[2]/1000);
   if(compact)item.extract({left:Math.round(side*frame[0]/1000-span/2),top:Math.round(side*frame[1]/1000-span/2),width:span,height:span});
   if(frame[3])item.flop();
   chips.push({input:await item.resize(compact?70:265).png().toBuffer(),left:n%4*270+(compact?190:0),top:Math.floor(n/4)*270+(compact?192:0)});
  }
  data.push({id,path,material,side,frame,sha:sha(bytes)});
 }
 fs.writeFileSync('game/court-rulers.js',court);
 fs.writeFileSync('game/officer-paintings.js',officers);
 fs.writeFileSync(dir+'portraits.json',JSON.stringify(data,null,1)+'\n');
 await sharp({create:{width:1080,height:1080,channels:3,background:'#102522'}}).composite(chips).jpeg({quality:92}).toFile(dir+'audit.jpg');
}
module.exports={ornaments};
if(require.main===module) pack().catch(e=>{console.error(e);process.exitCode=1});
