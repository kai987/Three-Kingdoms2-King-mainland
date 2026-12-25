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
   for(const y of gates){
    route([pos(4.44,y),pos(5.58,y)],'#432919',14);
    for(let i=0;i<15;i++)route([pos(4.48+i*.075,y-.25),pos(4.48+i*.075,y+.25)],i%3?'#cca262':'#ab743d',1.65);
   }
  }
  const cells=walls(w,flip).sort((a,b)=>a[1]-b[1]);
  const exists=(x,y)=>cells.some(c=>c[0]===x&&c[1]===y);
  function block(x,y){
   const main=x===side(6),p=E.project(x,y),horizontal=!main&&x!==side(11);
   const neighbors=horizontal?[E.project(x-.53,y),E.project(x+.53,y)]:
     [E.project(x,y-(exists(x,y-1)?.55:.41)),E.project(x,y+(exists(x,y+1)?.55:.42))];
   const shifted=(dx,dy)=>neighbors.map(([u,v])=>[u+dx,v+dy]);
   route(shifted(4,4),'#30281674',17);
   for(let j=0;j<12;j++)route(shifted(0,3-j),j%3?'#786347':'#514435',15);
   route(shifted(0,-9),'#382c20',16);route(shifted(0,-9),'#c2a778',14);route(shifted(0,-9),'#93846a',9);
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
    const size=24+(w?.grade||1)*1.4;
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
  if(w?.opened)for(const y of gates)route([pos(5.62,y),pos(6.47,y)],'#c19d62b8',11);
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
 root.GameBattleCastle={create,paint,walls,parts};
})(window);
