(function(root){
 'use strict';
 const L=root.GameBattleLand,C=root.GameBattleCompanies,E=root.GameBattleEncounter;
 const parts=[[15,8,515,509],[615,6,329,512],[1067,4,443,516],[12,611,553,358],[565,580,509,410],[1111,522,358,487]];
 // Matches siege.WALLS and battle_works.walls, including the two ladder lanes.
 const base=[[6,0],[11,0],[11,1],[6,2],[11,2],[6,3],[7,3],[8,3],[9,3],
             [11,3],[6,7],[7,7],[8,7],[9,7],[11,7],[6,8],[11,8],[11,9]];
 const gates=[1,4,5,6,9];
 function walls(w,flip){
  let cells=base;
  if(w&&!w.opened)cells=base.concat(gates.map(y=>[6,y]));
  if(w?.opened&&w.engine==='ladder')cells=base.filter(([x,y])=>x!==6||y!==3&&y!==7);
  return cells.map(([x,y])=>[flip?15-x:x,y]);
 }
 // Project the deck and rails on the same axes as the castle.
 function bridge(g,pos,y,random){
  const start=pos(4.37,y),end=pos(5.67,y);
  g.save();g.translate(...start);g.transform((end[0]-start[0])/33,1.625/33,-.216,1,0,0);
  g.fillStyle='#211d18ae';g.fillRect(1,-5,33,17);
  for(let i=0;i<15;i++){
   g.fillStyle=['#996036','#b68047','#be915c','#a67845'][Math.floor(random()*4)];
   g.fillRect(i*2.2,-7,2.08,14);
   g.fillStyle='#ffe6a378';g.fillRect(i*2.2,-7,.31,14);
   g.fillStyle='#3e210e72';g.fillRect(i*2.2+1.3,-6+random()*5,.2,5);
  }
  for(const v of [-6,7]){
   for(const x of [0,11,22,33]){
    C.line(g,[x,v],[x+3,v+1.6],'#38261374',1.6);
    C.line(g,[x,v],[x-1,v-4.5],'#4b2e19',1.9);
    C.line(g,[x-.8,v-4.2],[x-.8,v-5.3],'#ffdb91',1.4);
   }
   C.line(g,[-1,v-3.5],[32,v-3.5],'#4a301e',1.3);
   C.line(g,[-1,v-4],[32,v-4],'#e4ab6c',.42);
  }
  g.restore();
 }
 function gateStrike(g,works,flip,t){
  if(!works||works.opened||t<0||t>=1)return;
  const pos=x=>E.project(flip?15-x:x,5);
  const [x,y]=pos(6),[a,b]=pos(3.42),f=flip?-1:1;
  const p=Math.min(1,t/.62),u=a+(x-a)*p,v=b-15-4*p*(1-p)*34;
  if(works.engine==='stone'&&t<.62){
   L.shade(g,u,b,4,1.8,.54);
   g.fillStyle='#322b22';g.beginPath();g.arc(u,v,3.35,0,7);g.fill();
   g.fillStyle='#a79370';g.beginPath();g.arc(u-1,v-1,1.7,0,7);g.fill();
  }
  if(works.engine==='ram'&&t<.62){
   C.line(g,[x-f*(33-p*10),y-6],[x-f*(19-p*10),y-6],'#472b17',4.4);
   C.line(g,[x-f*(33-p*10),y-7],[x-f*(19-p*10),y-7],'#cca16b',1.1);
  }
  if(t>=.62){
   const h=(t-.62)/.38;
   for(const lane of works.engine==='ladder'?[3,7]:[5]){
    const [gx,gy]=E.project(flip?9:6,lane);
    E.dust(g,gx-f*5,gy-10,20,h,true);E.dust(g,gx-f*5,gy-5,25,h,false);
   }
  }
 }
 function paint(g,row,{mirrored,battle,leaders},art){
  const w=row.works,flip=!!mirrored,side=x=>flip?15-x:x;
  const pos=(x,y)=>E.project(side(x),y);
  g.drawImage(art.basin||art.valley,0,0,496,304);
  g.save();g.lineCap='butt';
  const route=(points,color,width)=>{
   g.beginPath();for(const p of points)g.lineTo(...p);
   g.strokeStyle=color;g.lineWidth=width;g.stroke();
  };
  const a=pos(5,-.6),b=pos(5,9.64);
  if(w?.moat){
   g.save();g.lineCap='round';
   for(const [c,h] of [['#5945298c',23],['#b8a979',20],['#7cb3a0',18],['#26818b',15],['#125e70',11]])route([a,b],c,h);
   const random=L.rng(688);
   for(let j=0;j<120;j++){
    const [x,y]=pos(4.8+random()*.39,random()*10-.5);
    C.line(g,[x,y],[x+random()*4,y-.52],'#9ad8ce92',.56);
   }
   for(let i=0;i<340;i++){
    const v=random()*10-.52,u=5+(random()>.5?1:-1)*(.33+random()*.18);
    const [x,y]=pos(u,v),s=.7+random()*2;
    g.fillStyle=['#3638159c','#887542ad','#7a8b32ab','#dfc28187','#f7de9e55'][i%5];
    g.beginPath();g.ellipse(x,y,s,s*.55,random(),0,7);g.fill();
   }
   g.restore();
   for(const y of gates)bridge(g,pos,y,random);
  }
  const edge=L.rng(912);
  for(const x of [6,11])for(let j=0;j<130;j++){
   const y=edge()*10-.5;
   if(x===6&&gates.includes(Math.round(y))||x===11&&y>3.4&&y<6.6)continue;
   const [u,v]=pos(x+(edge()-.5)*.89,y);
   const size=edge()*6+2;
   L.shade(g,u+1,v,size,2,.5);
   if(art.terrain&&j%3===0)L.stamp(g,art.terrain,L.props[2],u,v,size*1.8,size,edge()>.5);
  }
  const cells=walls(w,flip).sort((a,b)=>a[1]-b[1]);
  const exists=(x,y)=>cells.some(c=>c[0]===x&&c[1]===y);
  function block(x,y){
   const main=x===side(6),p=E.project(x,y),horizontal=!main&&x!==side(11);
   const neighbors=horizontal?[E.project(x-.53,y),E.project(x+.53,y)]:
     [E.project(x,y-(exists(x,y-1)?.55:.41)),E.project(x,y+(exists(x,y+1)?.55:.42))];
   const shifted=(dx,dy)=>neighbors.map(([u,v])=>[u+dx,v+dy]);
   route(shifted(5,6),'#30281655',21);
   route(shifted(4,4),'#30281674',17);
   for(let j=0;j<12;j++)route(shifted(0,3-j),j%3?'#786347':'#514435',15);
   route(shifted(0,-9),'#382c20',16);route(shifted(0,-9),'#c2a778',14);route(shifted(0,-9),'#93846a',9);
   const [sx,sy]=neighbors[0],dx=neighbors[1][0]-sx,dy=neighbors[1][1]-sy;
   g.save();g.translate(sx,sy-9);g.rotate(Math.atan2(dy,dx));
   const len=Math.hypot(dx,dy);
   for(let i=0;i<5;i++)for(let j=0;j<4;j++){
    g.fillStyle=['#fff1b42d','#382c2452','#34241c22','#ffdc9463'][(i*7+j*3+x+y)%4];
    g.fillRect(i*len/5,-4.4+j*2.2,len/5-.22,1.92);
   }
   for(const d of [-6,6]){
    g.fillStyle='#4f3b2b';g.fillRect(0,d-1,len,2.1);
    g.fillStyle='#dfba81';g.fillRect(0,d-1,len,1.2);
    for(let j=0;j<5;j++){
     g.fillStyle='#362a1c89';g.fillRect(j*len/5+1,d-.4,3.4,2.55);
     g.fillStyle='#d6b073';g.fillRect(j*len/5,d-1,3,1.65);
     g.fillStyle='#ffe0ac';g.fillRect(j*len/5,d-1,3,.54);
    }
   }
   g.restore();
   if(horizontal){
    const [u,v]=p;for(let n=-11;n<=11;n+=5)C.line(g,[u+n,v-2],[u+n,v-6],'#e0c08c',3.5);
   }else for(let n=-.4;n<.46;n+=.2){
    const [u,v]=E.project(x,y+n);
    C.line(g,[u+(flip?6:-6),v-9],[u+(flip?6:-6),v-13],'#ddbe83',3);
   }
  }
  for(const [x,y] of cells)block(x,y);
  // Vary the masonry along the two faces, without closing the open lanes.
  const rnd=L.rng(811);
  for(const [x,y] of cells){
   const horizontal=x!==side(6)&&x!==side(11);
   const [u,v]=E.project(x,y);
   g.save();g.translate(u,v);
   if(horizontal)g.rotate(.049);
   else {g.rotate(1.784);if(flip)g.scale(1,-1);}
   for(let j=0;j<4;j++)for(let i=-2;i<=1;i++){
    const a=i*5+j%2*1.8,b=horizontal?5+j*2.8:5+j*1.2;
    g.fillStyle=rnd()<.42?'#e8c48b42':'#382b2259';
    g.fillRect(a,b-7,4.6,horizontal?2.36:1.1);
   }
   g.restore();
  }
  for(const [x,y] of cells){
   const [u,v]=E.project(x,y),main=x===side(6);
   const tower=main&&[0,3,7].includes(y)||x===side(11)&&[3,7].includes(y);
   if(main&&y===5&&w&&!w.opened){
    L.shade(g,u+3,v+3,29,15,.62);
    L.stamp(g,art.works,parts[0],u,v+9,47,47,flip);
   }else if(tower){
    const size=27+(w?.grade||1)*1.4;
    L.shade(g,u+4,v+2,16,6,.65);
    L.stamp(g,art.works,parts[1],u,v+6,size*.73,size,flip);
   }
  }
  if(art.terrain){
   for(const y of [-.55,9.9]){
    const [x,v]=pos(5,y);
    L.stamp(g,art.terrain,L.props[1],x,v+12,41,23,flip);
   }
  }
  if(w?.fort){
   const [u,v]=pos(6,2);
   C.standard(g,u,v-10,23,C.faction(battle||{},w.fort),leaders?.[w.fort]||'守',1,flip);
  }
  if(w?.opened)for(const y of gates){
   route([pos(5.62,y),pos(6.47,y)],'#c19d62b8',11);
   for(let j=0;j<28;j++){
    const [u,v]=pos(6+rnd()-.5,y+(j%2?1:-1)*(.26+.13*rnd()));
    const size=1+rnd()*1.5;
    g.fillStyle='#513e2c';g.fillRect(u,v,size,size);
    g.fillStyle=j%3?'#c19a63':'#f1d1a5';g.fillRect(u-.4,v-.6,size,size*.64);
   }
  }
  if(w&&w.engine!=='parley'&&(!w.opened||w.engine==='ladder')){
   const k={ram:3,stone:4,ladder:5}[w.engine];
   for(const y of k===5?[3,7]:[5]){
    const [x,v]=pos(k===4?3.4:k===5?5.8:4.77,y);
    L.shade(g,x+6,v+3,24,7,.66);
    L.stamp(g,art.works,parts[k],x,v+6,k===5?16:38,k===5?25:28,flip);
   }
  }
  g.restore();
 }
 function create(redraw){
  let image,basin,terrain,pending,plate,key,builds=0;
  function ready(){
   if(!pending)pending=L.asset('works').then(a=>{image=a;if(a)redraw();});
   return image;
  }
  function castle(g,row,opts,art){
   if(basin===undefined){
    basin=null;
    L.load(['basin','terrain']).then(a=>{if(a){basin=a.basin;terrain=a.terrain;key=null;redraw();}});
   }
   const w=row.works,next=[opts.mirrored,w?.fort,w?.grade,w?.moat,w?.engine,w?.opened,opts.battle?.attacker,opts.battle?.defender,opts.leaders?.[w?.fort]].join('|');
   if(key!==next){
    const layer=L.sheet(496,304,root.innerWidth<600?2:3);
    paint(layer,row,opts,{...art,basin,terrain,works:image});plate=layer.canvas;key=next;builds++;
   }
   g.drawImage(plate,0,0,496,304);
  }
  function site(g,x,y,kind){
   if(!ready())return false;
   L.shade(g,x+1,y+5,10,4,.7);
   L.stamp(g,image,parts[kind?1:0],x,y+6,kind?10:16,15);
   if(kind){
    g.save();g.fillStyle='#102e29';g.fillRect(x-4,y-2,8,8);
    C.text(g,{hospital:'醫',armory:'武',market:'市'}[kind],x,y+2,7);g.restore();
   }
   return true;
  }
  return {ready,castle,site,get builds(){return builds;},reset(){key=null;plate=null;}};
 }
 root.GameBattleCastle={create,paint,walls,parts,gateStrike};
})(window);
