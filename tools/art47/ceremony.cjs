'use strict';
const sharp=require('sharp'),assert=require('node:assert/strict');
const {mask,renderHeight}=require('../art44/portraits.cjs');
const {drop,project,layout}=require('./board.cjs');
const {panel,curtain}=require('./finish.cjs');
// Width of the hair at the temples in each uncropped 1024 study, exposure
// and horizontal key light. Paired ages share a fitting when the pose matches.
const studies={
  4:[316,.97,1],7:[330,.94,1],11:[306,1,1],12:[302,.98,1],
  599:[344,.96,-1],645:[334,.88,-1],1170:[330,.93,-1],1173:[317,.96,1],
  1177:[310,.94,1],1178:[310,.94,1],1200:[308,.86,1],1243:[346,.96,-1],
  1247:[350,.94,-1],1250:[336,.94,-1],1254:[338,1,1],1258:[325,.89,-1],
  1261:[320,.98,1],1264:[342,.94,-1],1266:[320,.92,1]
};
function fit(b,row){
 const [head,light,key]=studies[row.id];
 const turn=b.a[0];
 // The far short rim projects to 93% of the near one. Increase the
 // projected span gradually as the long axis is revealed by a turn.
 const span=head*(1.55+Math.abs(turn)*.0019);
 const ax=Math.round(turn*1.12);
 const ux=Math.round(Math.min(span/2,(span-2*Math.abs(ax))/1.93));
 const u=[ux,Math.round(b.u[1]*1.16)];
 const a=[ax,b.a[1]-5];
 return {...b,a,u,head,light,flip:key<0,seed:row.id,farScale:.93};
}
async function silk(b,side,log){
 const rear=side<0,lines=[];
 for(let i=0;i<12;i++){
   const t=(i+.5)/6-1,pt=project(b,side,t);
   const [x,y]=pt.map(Math.round);
   const phase=b.seed*.29+i*.72+side;
   const angle=1.27*Math.sin(phase)+.51*Math.sin(phase*2.17);
   const diameter=(rear?9.8:12.6)*(1+.049*Math.sin(phase*3.41));
   const light=b.light*(rear?.83:1)*(1+(b.flip?1:-1)*.1*t+.055*Math.cos(phase));
   const length=drop(b.drop,rear);
   lines.push([x,y,length,angle,diameter,light]);
   log.push([x,y,length,angle]);
 }
 const layer=await curtain(1024,renderHeight,lines,{...b,rear});
 if(!rear)return layer;
 const [y,x1,x2]=b.pin;
 return sharp(layer).composite([
   {input:await mask(b.hair,1.5),blend:'dest-out'},
   {input:await mask('M'+x1+' '+(y-6)+'H'+x2+'v12H'+x1+'Z',1.4),blend:'dest-out'}
 ]).png().toBuffer();
}
async function regalia(bytes,study,row){
 const b=fit(study,row),front=[],rear=[];
 const shape=layout(b);
 const plate=await sharp(await panel(1024,renderHeight,shape.corners,{...b,frontMid:shape.frontMid}))
   .composite([{input:await mask(b.seat,1.35),blend:'dest-out'}]).png().toBuffer();
 const far=await silk(b,-1,rear),near=await silk(b,1,front);
 // Only paint the soft shadow where a pearl passes over lacquer, the
 // decorated support or the hair. The sky never receives a cast shadow.
 const shadow=await sharp(near).linear([0,0,0,.48],[23,10,5,0]).blur(2.2)
   .composite([{input:await mask(b.hair+' '+b.seat,2),blend:'dest-in'}]).png().toBuffer();
 const overlay=await sharp(far).composite([{input:plate},{input:shadow,left:b.flip?-3:3,top:4},{input:near}]).png().toBuffer();
 const scaled=await sharp(overlay).resize(row.native).png().toBuffer();
 const top=Math.min(...Array.from({length:101},(_,i)=>project(b,1,i/50-1)[1]));
 Object.assign(row,{front,rear,center:b.c,...shape,headWidth:b.head,
   topOfHat:Math.round((top-8)*row.native/1024)});
 for(const [x,y,h] of [...front,...rear])assert(x>0&&x<1024&&y>0&&y+h<=renderHeight);
 return sharp(await sharp(bytes).composite([{input:scaled,top:0,left:0}]).png().toBuffer());
}
module.exports={regalia};
