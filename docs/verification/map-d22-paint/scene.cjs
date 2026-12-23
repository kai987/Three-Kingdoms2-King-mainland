// Positions in the 8x D2-2 survey. Rasterize the whole scene into a single image.
'use strict';
const fs=require('node:fs'),sharp=require('sharp'),assert=require('node:assert/strict');
sharp.cache(false);
const src='build/d22/',art='art/map-d22-paint/',out='build/d22-paint/';
fs.mkdirSync(out,{recursive:true});
const read=f=>JSON.parse(fs.readFileSync(src+f));
const plan=read('plan.json'),mask=fs.readFileSync(src+'banks.raw');
const W=1248,H=1200,S=4,w=W*S,h=H*S;
const wet=([x,y])=>x>=0&&x<W&&y>=0&&y<H&&mask[(y|0)*W+(x|0)];
const dist=([x,y],[a,b])=>Math.hypot(x-a,y-b);
const mix=([x,y],[a,b],t)=>[x+(a-x)*t,y+(b-y)*t];
const clamp=t=>Math.min(1,Math.max(t,0));
let seed=202608;
function rand(){seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed/4294967296}
const svg=s=>Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="'+w+'" height="'+h+'" viewBox="0 0 1248 1200">'+s+'</svg>');
const path=(d,stroke,width,opacity=1)=>'<path d="'+d+'" stroke="'+stroke+'" stroke-width="'+width+'" opacity="'+opacity+'" stroke-linecap="round" stroke-linejoin="round" fill="none"/>';
const poly=(ps,fill,alpha)=>'<polygon points="'+ps.join(' ')+'" fill="'+fill+'" opacity="'+alpha+'"/>';
const track=ps=>'M'+ps.join('L');
const poslog={towns:[],boats:[],ports:[],spans:[],roads:plan.lines.map(r=>r.i)};
const sizes={
 dai:[1,71],yan:[3,68],fanyang:[8,80],youbeiping:[3,78],liaoxi:[5,62],
 changshan:[6,81],zhongshan:[7,89],hejian:[0,82],anping:[5,64],julu:[3,76],
 bohai:[8,91],zhao:[0,77],wei:[4,133],qinghe:[7,89],pingyuan:[1,81],
 jinan:[2,94],lean:[0,80],qi:[6,86],beihai:[6,97],taishan:[3,83],
 dongjun:[1,71],jiyin:[0,73],shanyang:[6,87],dongping:[5,86],lu:[7,92],
 chengyang:[1,89],dongguan:[0,83],langya:[8,87]};
const towns=plan.towns.map(t=>{
 const [v,size]=sizes[t.id], [x,y]=t.p;
 const gate=[x+size*[-.155,-.20,-.215,-.184,-.145,-.18,-.19,-.20,-.226][v],y+size*[.281,.249,.292,.27,.285,.26,.27,.278,.294][v]];
 return {...t,v,size,gate};
});
// Walk out of the southern gates to a nearby dry stretch of the same street.
// When the only approach is behind the walls, the northern gate already covers it.
const approaches=[];
const pts=plan.lines.flatMap(r=>r.ps);
for(const {gate,p,size,id} of towns){
 if(id==='langya')continue; // Forecourt lies entirely in the adjacent sheet.
 const targets=pts.filter(q=>dist(q,gate)<size*.94&&dist(q,p)>size*.44&&q[1]>p[1]+size*.035);
 const score=q=>dist(q,gate)+Math.max(0,gate[1]-q[1])*.37;
 targets.sort((a,b)=>score(a)-score(b));
 for(const q of targets){
  const a=[gate[0]-size*.042,gate[1]+size*.113];
  const b=[q[0]+Math.sign(q[0]-p[0])*size*.052,Math.max(q[1]+.032*size,a[1])];
  const ps=Array.from({length:51},(_,i)=>{
   const t=i/50;
   return mix(mix(mix(gate,a,t),mix(a,b,t),t),mix(mix(a,b,t),mix(b,q,t),t),t);
  });
  if(ps.some(wet)||q[1]>=H||q[0]<0||ps.some(point=>point[1]<gate[1]&&Math.abs(point[0]-p[0])<size*.383))continue;
  approaches.push({id,ps});break;
 }
}
console.log("gate out of bounds or no dry path",towns.filter(t=>!approaches.some(a=>a.id===t.id)).map(t=>t.id));
function shadePier([x,y],dx,dy){
 return path('M'+x+' '+y+'l'+(dy*5)+' '+(-dx*4),'#573b2d',2.4)+
  path('M'+(x-2)+' '+(y+.2)+'q2 1 5 -.4','#f7f1cf',.54,.72);
}
function bridge({a,z,length:L,id}){
 const gang=!!id;
 if(!gang)poslog.spans.push({a,z});
 let [x,y]=a,[u,v]=z;
 if(x>u){[x,u]=[u,x];[y,v]=[v,y]}
 const dx=(u-x)/L,dy=(v-y)/L;
 const width=gang?3.1:L>25?6.5:4.7,arch=gang?0:Math.min(4.4,L*.149);
 const P=(t,side=0,depth=0)=>[x+(u-x)*t-dy*side,y+(v-y)*t+dx*side*.82-arch*.83*Math.sin(t*Math.PI)+depth];
 const edge=(side,depth=0)=>Array.from({length:21},(_,i)=>P(i/20,side,depth));
 const rail=width/2,stone=!gang&&L>13;
 let s=path(track([P(.1,.65,1.3),P(.9,.65,1.3)]),'#042428',width+.45,.47);
 // Flared packed-earth approaches and low abutments at both banks.
 if(!gang)for(const t of [0,1]){
  const side=t?1:-1;
  const stop=t+side*Math.min(2.15/L,.18);
  s+=poly([P(t,-rail),P(stop,-rail*.64),P(stop,rail*.64),P(t,rail)],'#c7a16b',.86);
  s+=path(track([P(t,-rail),P(t,rail)]),'#a17a52',.88);
  for(const v of [-rail,rail]){
   s+=path(track([P(t,v),P(stop,v*.8)]),'#6d4d31',.77,.8);
   s+=path(track([P(t,v,-.45),P(stop,v*.8,-.29)]),'#efca95',.36);
  }
 }
 if(stone){
  const count=L>36?3:L>25?2:1;
  for(let i=0;i<count;i++){
   const soffit=Array.from({length:17},(_,j)=>P((i+j/16)/count,rail,1.5+3.5*(1-Math.sin(Math.PI*j/16))));
   const top=Array.from({length:17},(_,j)=>P((i+j/16)/count,rail));
   const footing=P(i/count,rail,4);
   if(i>0)s+=shadePier(footing,dx,dy);
   s+=poly([...top,...soffit.reverse()],'#634734',1)+path(track(soffit),'#e4bd84',.54);
   s+=path(track([P(i/count,rail,4.7),P((i+.09)/count,rail,4.8)]),'#efdfae',.36,.75);
  }
 }
 s+=poly([...edge(-rail),...edge(rail).reverse()],'#69462c',1);
 const n=Math.ceil(L/(stone?1.13:.87));
 for(let i=0;i<n;i++){
  const t=i/n,end=(i+.93)/n;
  s+=poly([P(t,-rail),P(end,-rail),P(end,rail),P(t,rail)],stone?'#d9b785':'#deb073',.62+rand()*.34);
 }
 if(stone){
  s+=path(track(edge(0)),'#f2cf99',width*.6,.28);
  const tiers=Math.ceil(L*.82);
  for(let i=1;i<tiers;i++){
   const t=i/tiers;
   s+=path(track([P(t,rail,.36),P(t,rail,1.42)]),'#492f27',.21,.67);
  }
 }
 if(!gang)for(const side of [-rail,rail]){
  s+=path(track(edge(side)),'#5f3823',.94)+path(track(edge(side,-.63)),stone?'#ffe2ac':'#e9bc79',.67);
  for(let i=0;i<=Math.ceil(L/3.4);i++){
   const t=i/Math.ceil(L/3.4);
   s+=path(track([P(t,side),P(t,side,-1.3)]),'#855d40',.81)+path(track([P(t,side,-1.23),P(t,side,-1.46)]),'#ffdfa1',.74);
  }
 }
 return s;
}
async function landscape(){
 const ground=await sharp(src+'surface.png').resize(w,h).sharpen({sigma:1.5,m1:.34,m2:.94}).removeAlpha().raw().toBuffer();
 const strokes=plan.lines.concat(approaches).map(r=>path(track(r.ps),'white',r.id?3.8:r.port?2.45:3.22)).join('');
 const route=await sharp(svg(strokes)).extractChannel('alpha').raw().toBuffer();
 const blur=r=>sharp(route,{raw:{width:w,height:h,channels:1}}).blur(r).greyscale().raw().toBuffer();
 const shoulder=await blur(7.1),core=await blur(1.85);
 // Warm packed earth with fine wheel tracks, with grass breaking up the edges.
 for(let y=0;y<h;y++)for(let x=0;x<w;x++){
  const i=y*w+x,j=i*3;
  if(!shoulder[i]||mask[(y>>2)*W+(x>>2)])continue;
  const grain=rand()-.5,rough=Math.sin(x*.073+y*.026)+Math.sin(y*.045-x*.051);
  const shade=(ground[j+1]-114)*.29+rough*6+grain*15;
  const tire=core[i]>166&&core[i]<222?-11:0;
  const earth=clamp(core[i]/255+grain*.11)*.93;
  const bank=clamp(shoulder[i]/255*1.6)*.71;
  for(let k=0;k<3;k++){
   const old=ground[j+k],tint=[152,114,68][k]+shade;
   const c=(old+(tint-old)*bank)*(1-earth)+earth*([219,181,127][k]+shade+tire);
   ground[j+k]=Math.min(255,Math.max(0,c));
  }
 }
 return {ground,route};
}
// Cell windows in the two original transparent paintings, prior to trimming.
async function atlas(file,rows){
 const cells=[];
 for(const [top,bottom,...cuts] of rows)for(let i=1;i<cuts.length;i++){
  const left=cuts[i-1],width=cuts[i]-left;
  const cell=await sharp(art+file+'.png').extract({left,top,width,height:bottom-top}).png().toBuffer();
  const pic=await sharp(cell).trim({threshold:28}).png().toBuffer({resolveWithObject:true});
  cells.push(pic);
 }
 return cells;
}
async function scene(){
 const city=await atlas('cities',[[0,403,0,412,839,1254],[403,835,0,385,865,1254],[835,1254,0,417,834,1254]]);
 const detail=await atlas('harbours',[[0,389,0,387,765,1254],[389,777,0,348,748,1254],[777,1254,0,377,797,1254]]);
 const {ground,route}=await landscape();
 let shadow='',shimmer='',tracks='';
 const items=[];
 function put(pic,size,p,squash,depth,flip=false,list){
  const width=Math.round(size*S),height=Math.round(width*pic.info.height/pic.info.width*squash);
  const left=Math.round(p[0]*S-width/2),top=Math.round(p[1]*S-height/2);
  if(list)list.push([(left+width*.5)/S,(top+height*.5)/S]);
  items.push({pic,width,height,left,top,depth,flip});
 }
 const shade=(p,rx,ry,alpha,paint='#101f17')=>'<ellipse cx="'+p[0]+'" cy="'+p[1]+'" rx="'+rx+'" ry="'+ry+'" opacity="'+alpha+'" fill="'+paint+'"/>';
 function tree(x,y,size,v){
  if(x<1||x>1247||y<1||y>1199||wet([x,y])||route[Math.floor(y*S)*w+Math.floor(x*S)]>20)return;
  shadow+=shade([x+size*.1,y],size*.49,size*.137,.43);
  put(detail[v],size,[x,y-size*.33],.84,y,rand()>.6);
 }
 // Place small tree groups on dry shoulders, keeping roads and bridge mouths open.
 for(const r of plan.lines)for(let i=13;i<r.ps.length-13;i+=Math.floor(16+rand()*30)){
  const [x,y]=r.ps[i],s=rand()<.5?-1:1;
  if(towns.some(t=>dist([x,y],t.p)<t.size*.57)||plan.decks.some(d=>dist(d.a,[x,y])<9||dist(d.z,[x,y])<9))continue;
  const j=(Math.floor(y*S)*w+Math.floor(x*S))*3;
  if(!ground[j]||x<0||x>=W||y<0||y>=H)continue;
  for(let k=0;k<2;k++)tree(x+s*(5+rand()*5)+k*5,y+rand()*6,9+rand()*10,x<175?8:7);
 }
 for(const {p:[x,y],p,size,v,gate} of towns){
  shadow+=shade([x+.032*size,y+.16*size],size*.465,size*.185,.46);
  shadow+=shade([gate[0],gate[1]+1],size*.103,3.6,.79,'#cca167');
  // Follow the front wall with small wild shrubs, leaving the stair and gate open.
  const baseY=gate[1];
  const front=[x+.19*size,baseY+.017*size];
  const first=[x-.438*size,baseY-size*.134];
  const end=[x+.441*size,baseY-size*.2];
  shadow+=path(track([first,front,end]),'#372613',size*.073,.48);
  shadow+=shade([gate[0],gate[1]+2.7],size*.083,3.1,.81,'#ddaf78');
  for(let j=0;j<19;j++){
   const q=j<13?mix(first,front,j/12):mix(front,end,(j-12)/7);
   if(dist(q,gate)<size*.123||rand()<.22||wet(q))continue;
   const width=size*(.058+rand()*.067);
   put(detail[j%3===1?8:7],width,[q[0],q[1]-.12*width+rand()*2],.72,y+.35*size,rand()>.5);
  }
  put(city[v],size,p,.88,y+size*.223,false,poslog.towns);
  for(const side of [-1,1])for(let k=0;k<5;k++){
   const u=x+side*size*(.385+.124*rand()),v0=y+size*(.05+.238*rand());
   if(dist([u,v0],gate)>size*.18)tree(u,v0,size*(.096+.133*rand()),rand()<.65?7:8);
  }
 }
 for(const {id,kind,p:[x,y],p} of plan.ports){
  const sea=kind==='sea',v=sea?2:plan.ferries.some(q=>dist(p,q)<.1)?0:1;
  const size=sea?41:v===0?26:22;
  const {a}=plan.gangways.find(d=>d.id===id);
  shadow+=shade([x+1,y+size*.15],size*.53,size*.17,.6);
  put(detail[v],size,p,.88,y+size*.32,a[0]>x,poslog.ports);
  tree(a[0]+5,a[1],13,6);
  tree(a[0]-7,a[1]+4,10,7);
 }
 for(const {kind,p:[x,y],p,size:old} of plan.boats){
  const sea=kind==='sea',v=sea?(x<1000?5:4):old>18?4:3;
  let size=old*(sea?1.48:1.25);
  // Keep the hull and the bow wave in navigable water.
  while(size>10&&[-.46,0,.46].some(u=>[-.03,.17,.255].some(t=>!wet([x+size*u,y+t*size]))))size-=.5;
  const flip=x>1000||y>900,dir=flip?-1:1;
  put(detail[v],size,p,.82,y+size*.32,flip,poslog.boats);
  const hull=y+size*.237;
  shadow+=shade([x,hull],size*.48,.07*size,.67,'#00232a');
  for(let j=0;j<40;j++){
   const u=x+(rand()-.5)*size*.7,b=hull+rand()*size*.3;
   if(wet([u,b])&&wet([u+3,b]))shimmer+=path('M'+u+' '+b+'h'+(1+rand()*2),'#f6cf89',.49,.42*rand());
  }
  for(let side of [-1,1])for(let j=0;j<3;j++){
   let wake=[];
   for(let i=0;i<45;i++){
    const t=i/44,u=x+dir*(.47-1.45*t)*size,b=hull+side*(.012+.28*Math.sqrt(t))*size+Math.sin(i*.63)*.32+rand()*.4+j*.65;
    if(!wet([u,b]))break;
    wake.push([u,b]);
   }
   if(wake.length>1)shimmer+=path(track(wake),'#ceeddd',.46,.65-j*.18);
  }
 }
 tracks=plan.decks.concat(plan.gangways).map(bridge).join('');
 const shadows=await sharp(svg(shadow)).blur(5.4).png().toBuffer();
 const base=await sharp(ground,{raw:{width:w,height:h,channels:3}}).composite([{input:shadows},{input:svg(shimmer+tracks)}]).removeAlpha().raw().toBuffer();
 const layers=[];
 for(const {pic,width,height,left,top,flip} of items.sort((a,b)=>a.depth-b.depth)){
  const x=Math.max(0,left),y=Math.max(0,top);
  const widthIn=Math.min(w,left+width)-x,heightIn=Math.min(h,top+height)-y;
  if(widthIn<=0||heightIn<=0)continue;
  let f=sharp(pic.data).resize(width,height,{fit:'fill'});
  if(flip)f=f.flop();
  const input=await f.extract({left:x-left,top:y-top,width:widthIn,height:heightIn}).blur(width<120?.79:.59).png().toBuffer();
  layers.push({input,left:x,top:y});
 }
 const raw=await sharp(base,{raw:{width:w,height:h,channels:3}}).composite(layers).removeAlpha().raw().toBuffer({resolveWithObject:true});
 const rgb=raw.data,n=raw.info.channels;
 // Aerial perspective, pools of late afternoon sunlight and gentle coastal haze.
 for(let y=0;y<h;y++)for(let x=0;x<w;x++){
  const X=x/S,Y=y/S,i=(y*w+x)*n;
  const sea=mask[(y>>2)*W+(x>>2)]&&rgb[i+2]>rgb[i]+22;
  const wave=Math.sin(.014*X+.005*Y)+.58*Math.cos(.029*Y+.012*X)+.24*Math.sin(.05*X-.02*Y);
  const depth=clamp((275-Y+wave*38)/320);
  const mist=.116*depth*depth+.016*clamp(wave+.4);
  const grey=rgb[i]*.26+rgb[i+1]*.59+rgb[i+2]*.15;
  const sun=(1.015+.043*wave)*(1-.052*Math.hypot(X/624-1,Y/600-1));
  const grain=(rand()-.5)*8;
  for(let c=0;c<3;c++){
   let value=grey+(rgb[i+c]-grey)*(sea?.96:.965);
   value=value*sun+[2,3,6][c]+grain;
   if(sea)value=value*.91+[0,10,6][c];
   rgb[i+c]=Math.min(255,Math.max(0,Math.round(value*(1-mist)+[178,202,206][c]*mist)));
  }
 }
 const final=sharp(rgb,{raw:{width:w,height:h,channels:n}}).removeAlpha().blur(.49);
 await final.clone().webp({quality:96,effort:5,smartSubsample:true}).toFile(out+'D2-2.webp');
 await final.clone().resize(W).png().toFile(out+'study.png');
 fs.writeFileSync(out+'placed.json',JSON.stringify(poslog));
 console.log('painted',w,h,'approaches',approaches.length,'elements',items.length);
}
scene().catch(e=>{console.error(e);process.exitCode=1});
