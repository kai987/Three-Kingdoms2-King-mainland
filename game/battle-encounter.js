// A read-only close-up of a committed exchange, or a draft formation.
(function(root){
 'use strict';
 const L=root.GameBattleLand,C=root.GameBattleCompanies;
 const project=(x,y)=>[33+x*25.4+(9-y)*5.4,42+y*25+(x-7)*1.25];
 const mix=(a,b,t)=>a+(b-a)*t;
 function flight(g,a,b,p,fire=false){
  const h=Math.min(45,Math.hypot(b[0]-a[0],b[1]-a[1])*.33);
  const x=mix(a[0],b[0],p),y=mix(a[1],b[1],p)-4*p*(1-p)*h;
  g.save();g.translate(x,y);g.rotate(Math.atan2(b[1]-a[1]+4*h*(2*p-1),b[0]-a[0]));
  C.line(g,[-15,0],[0,0],fire?'#ff8e27':'#533220',1.6);
  C.line(g,[-17,0],[-10,0],fire?'#ffff7e':'#fffad1',1);
  C.line(g,[-4,-1.6],[1,0],'#e9e8d6',1.1);
  g.restore();
 }
 function dust(g,x,y,r,t,hit){
  const random=L.rng(117);g.save();g.globalAlpha=.86*(1-t);
  for(let j=0;j<12;j++){
   const a=random()*Math.PI*2,s=r*t*(.2+random());
   const u=x+Math.cos(a)*s,v=y+Math.sin(a)*s*.7;
   if(hit)C.line(g,[u,v],[mix(u,x,.4),mix(v,y,.4)],j%2?'#fffad3':'#fa9f34',1.3);
   else{g.fillStyle='#f6d384a0';g.beginPath();g.arc(u,v,r*.15*(1+t),0,Math.PI*2);g.fill();}
  }
  g.restore();
 }
 function positions(row,{motion,own,preview,contact=.65}){
  const units=[];
  for(const unit of row.units){
   if(unit.withdrawn||(unit.kind==='general'?unit.health<=0:unit.troops<=0))continue;
   const slot=Number(unit.id.slice(1)),px=preview?.x?.[slot],py=preview?.y?.[slot];
   const draft=unit.side===own&&Number.isInteger(px)&&px>=0&&px<=15&&Number.isInteger(py)&&py>=0&&py<=9;
   let x=draft?(unit.side==='defenders'?15-px:px):unit.x,y=draft?py:unit.y;
   const e=motion?.event,t=motion?.progress||0,active=e?.actor===unit.id;
   const moving=active&&['move','retreat','surround'].includes(e.kind);
   let flip=unit.side==='defenders',jump=0;
   if(active&&e.from.x!==e.to.x)flip=e.from.x>e.to.x;
   if(moving){
    x=mix(e.from.x,e.to.x,t);y=mix(e.from.y,e.to.y,t);
    jump=Math.abs(Math.sin(t*Math.PI*(unit.kind==='cavalry'?2:3)))*2;
   }else if(active&&e.kind==='melee'){
    const lunge=.36*Math.sin(Math.PI*.5*Math.min(t/contact,(1-t)/(1-contact)));
    x=mix(e.from.x,e.to.x,lunge);y=mix(e.from.y,e.to.y,lunge);
   }
   const [u,v]=project(x,y);
   units.push({...unit,x:u,y:v,flip,jump,moving,slot,active});
  }
  return units.sort((a,b)=>a.y-b.y||a.x-b.x);
 }
 const alive=p=>!p.withdrawn&&(p.kind==='general'?p.health>1:p.troops>0);
 function pick(row,own,x,y){
  if(!row||row.stage==='formation'||y>=304)return null;
  let nearest=15,id=null;
  for(const p of row.units){
   if(!alive(p))continue;
   const [u,v]=project(p.x,p.y),d=Math.hypot(x-u,(y-v+6)*.92);
   if(d<nearest){nearest=d;id=p.side===own?p.id:null;}
  }
  return id;
 }
 // Same cardinal rays and first occupied square as siege._ray_target.
 function sight(row,p,order){
  const rays=[];
  if(!p||!alive(p)||p.kind!=='archer'||!['volley','advance'].includes(order))return rays;
  const length=4+Number(row.ground?.[p.side]?.[0]===4)+Number(row.works?.fort===p.side&&!row.works.opened)+Number(order==='volley');
  const cells=new Map(row.units.filter(alive).map(u=>[u.x+16*u.y,u]));
  for(const [dx,dy]of [[1,0],[-1,0],[0,1],[0,-1]]){
   for(let i=1;i<=length;i++){
    const x=p.x+dx*i,y=p.y+dy*i;
    if(x<0||x>15||y<0||y>9)break;
    const blocker=cells.get(x+16*y);
    if(i>1||blocker)rays.push({x,y,blocked:!!blocker,target:!!blocker&&blocker.side!==p.side&&i>1});
    if(blocker)break;
   }
  }
  return rays;
 }
 function guide(g,row,unit,order){
  for(const cell of sight(row,unit,order)){
   const [x,y]=project(cell.x,cell.y);
   g.beginPath();
   for(const [dx,dy] of [[-10,-9],[14,-8],[10,10],[-14,9]])g.lineTo(x+dx,y+dy);
   g.closePath();
   g.fillStyle=cell.target?'#b3301da6':cell.blocked?'#4924186b':'#ffe37d4f';g.fill();
   g.lineWidth=cell.blocked?1.6:.75;g.strokeStyle=cell.target?'#ff8259':cell.blocked?'#dba85a':'#fff2b2';g.stroke();
  }
 }
 // Bake the perimeter once per terrain pair. Leave the playable lanes clear.
 function fieldLayer(art,row,opts){
  const layer=L.sheet(496,304,root.innerWidth<600?2:3);
  layer.drawImage(art.valley,0,0,496,304);
  const random=L.rng(538);
  for(const side of ['attackers','defenders']){
   const terrain=row.ground?.[side]?.[0]??2,flip=side==='defenders';
   const blue=C.faction(opts.battle,side);
   layer.save();if(flip){layer.translate(496,0);layer.scale(-1,1);}
   const wash=layer.createLinearGradient(0,0,255,0);
   wash.addColorStop(0,['#183f2990','#deac5a81','#ecd06a22','#287e897b','#59533645','#a48e4d3d'][terrain]||'#ecd06a22');
   wash.addColorStop(1,'#d5b58100');layer.fillStyle=wash;layer.fillRect(0,0,255,304);
   if(art.terrain){
    const k=[0,5,2,1,4,2][terrain]??2;
    for(let j=0;j<22;j++){
     const x=4+random()*218,top=j<11,y=top?(10+random()*16):(308+random()*6);
     const size=12+random()*(terrain===0||terrain===4?35:18);
     L.stamp(layer,art.terrain,L.props[k],x,y,size,size*.74,j%2);
    }
   }
   for(const [x,y]of [[17,94],[8,193]]){
    L.shade(layer,x+3,y+10,21,19,.57);
    for(let j=0;j<10;j++){
     const u=x-j*.49,v=y+j*3.25+random();
     C.line(layer,[u,v],[u+5,v+3],'#42241070',2.4);
     C.line(layer,[u,v],[u,v-10],'#432a16',2.65);
     C.line(layer,[u-.5,v-1],[u-.5,v-10],'#cda362',1);
     C.line(layer,[u-.82,v-9],[u+.2,v-11],'#efd89a',.95);
     C.line(layer,[u,v-4],[u-.55,v-.8],'#7e532e',1);
    }
    C.standard(layer,x+1,y+6,22,blue,'',.6);
   }
   layer.restore();
  }
  return layer.canvas;
 }
 function crest(g,x,y,width,title,fraction){
  g.save();g.translate(x,y);
  const gold='#f5d38e';
  g.beginPath();g.moveTo(-width/2+4,-8);
  for(const a of [[width/2-4,-8],[width/2,-4],[width/2,4],[width/2-4,8],[-width/2+4,8],[-width/2,4],[-width/2,-4]])g.lineTo(...a);
  g.closePath();g.fillStyle='#0d2422ed';g.fill();g.lineWidth=.65;g.strokeStyle=gold;g.stroke();
  C.text(g,title,0,fraction==null?0:-1,8,'#fff2cd','center',width-10);
  if(fraction!=null){
   g.fillStyle='#634e3c';g.fillRect(5-width/2,4,width-10,2);
   g.fillStyle=fraction<=.33?'#ff9765':'#ffd57b';g.fillRect(5-width/2,4,(width-10)*fraction,2);
  }
  g.restore();
 }
 function status(g,row,ja){
  const w=row.works;
  if(w?.capacity){
   const title=w.opened?(w.engine==='ladder'?(ja?'両翼開通':'兩翼已通'):(ja?'開門':'城門已破')):
    '城門 '+w.gate+' / '+w.capacity;
   crest(g,248,14,92,title,w.opened?null:w.gate/w.capacity);
  }else if(row.ground){
   const names=ja?['森林','砂地','平野','水域','高地','城砦']:['林地','沙地','平原','水面','高地','城砦'];
   crest(g,248,14,112,names[row.ground.attackers[0]]+'  ·  第'+(row.round||1)+'巡  ·  '+names[row.ground.defenders[0]]);
  }
 }
 function paint(g,art,row,opts){
  const {motion,leaders,selected,mode,ja,battle,phase=0,contact=.65}=opts;
  const e=motion?.event,t=motion?.progress||0;
  g.save();g.imageSmoothingEnabled=true;g.beginPath();g.rect(0,0,496,304);g.clip();
  if(row.mode==='field'){
   const key=[row.ground?.attackers?.[0],row.ground?.defenders?.[0],C.faction(battle,'attackers'),!!art.terrain].join('|');
   if(art.layerKey!==key){art.layer=fieldLayer(art,row,opts);art.layerKey=key;}
   g.drawImage(art.layer,0,0,496,304);
  }
  else opts.castle(g,row,opts,art);
  const orders=opts.orders||row.piece_orders?.[opts.own];
  if(selected&&!motion)guide(g,row,row.units.find(p=>p.id===selected),orders?.[selected]);
  const ordered=positions(row,opts);
  for(const p of ordered){
   const general=p.kind==='general',blue=C.faction(battle,p.side);
   const w=general?24:p.kind==='infantry'?23:22;
   if(p.moving)dust(g,p.x+(p.flip?8:-8),p.y,11,t,false);
   C.model(g,art.companies,{...p,w,blue,selected:p.id===selected,
    phase:phase+p.slot,letter:general?leaders[p.side]:null,flagSize:33});
   if(!general&&!(p.active&&!p.moving)){
    const kind={infantry:ja?'歩':'步',archer:'弓',cavalry:'騎'}[p.kind];
    const s=mode==='troops'?p.troops:kind+p.slot;
    const order=orders?.[p.id];
    const mark={brace:'槍',volley:'射',pursue:'追',engineer:row.works?.fort===p.side?'固':'攻'}[order];
    const start=p.x-10,top=p.y-2,capacity=row.squad_sizes?.[p.side]||100;
    g.fillStyle='#261c16e8';g.fillRect(start-.6,top-.45,21.2,9.6);
    g.fillStyle=blue?'#123352f5':'#72231af5';g.fillRect(start,top,20,8);
    if(mark){
     g.fillStyle='#ffdc8a';g.fillRect(start-4,top,7,8);
     C.text(g,mark,start-.5,top+4,6.5,'#341e0b');
    }
    if(p.id===selected){g.strokeStyle='#ffec8b';g.lineWidth=.85;g.strokeRect(start-.4,top-.4,20.8,9.1);}
    g.fillStyle=p.troops<capacity*.3?'#ff8460':'#f8d490';g.fillRect(start,p.y+6,20*Math.min(1,p.troops/capacity),1);
    C.text(g,s,p.x+(mark?1.5:0),p.y+2,7.5,'#fff0c9','center',mark?16:19);
   }
  }
  if(e){
   const [ax,ay]=project(e.from.x,e.from.y),[bx,by]=project(e.to.x,e.to.y);
   if(e.kind==='arrow'&&t<contact){
    for(let j=-1;j<=1;j++){
     const p=(t/contact-Math.abs(j)*.09)/(1-Math.abs(j)*.09);
     if(p>=0)flight(g,[ax+j*4,ay-10],[bx+j*4,by-9+j*2],p);
    }
   }
   if(e.loss&&t>=contact){
    const a=(t-contact)/(1-contact);
    dust(g,bx,by-9,22,a,true);
    crest(g,bx,Math.max(10,by-26-5*a),29,'−'+e.loss);
   }
  }
  status(g,row,ja);
  g.restore();
 }
 // Retain just the currently replayed event stream. Rewinding or changing
 // the immutable receipt restarts from its before-state, never from live units.
 function cursor(){
  let source,row,byId,applied;
  function at(next,progress,contact){
   const events=next.after.events;
   if(progress>=1||!events.length)return {row:next.after,motion:null};
   const amount=progress*events.length,index=Math.floor(amount),event=events[index];
   const fraction=amount-index;
   const until=index+Number(fraction>=contact&&['melee','arrow'].includes(event.kind));
   if(source!==next||until<applied){
    source=next;applied=0;
    row={...next.before,units:next.before.units.map(u=>({...u}))};
    byId=new Map(row.units.map(u=>[u.id,u]));
   }
   while(applied<until){
    const e=events[applied++],actor=byId.get(e.actor),target=byId.get(e.target);
    if(actor&&['move','retreat','surround'].includes(e.kind)){
     actor.x=e.to.x;actor.y=e.to.y;
     if(e.kind==='retreat'&&e.from.x===e.to.x&&e.from.y===e.to.y)
      actor.withdrawn=next.after.units.find(u=>u.id===actor.id)?.withdrawn===true;
    }
    if(target&&e.loss){
     if(target.kind==='general')target.health=Math.max(1,target.health-e.loss);
     else target.health=target.troops=Math.max(0,target.troops-e.loss);
    }
   }
   return {row,motion:{event,progress:fraction},index};
  }
  return {at,reset(){source=row=byId=null;applied=0;}};
 }
 function create(redraw){
  let pending,art;
  function ready(){
   if(!pending)pending=L.load(['companies','valley']).then(a=>{
    art=a;if(!art)return;
    redraw();
    L.asset('terrain').then(image=>{if(image){art.terrain=image;redraw();}});
   });
   return art;
  }
  return {ready,paint,reset(){if(art){art.layer=null;art.layerKey=null;}}};
 }
 root.GameBattleEncounter={create,cursor,paint,positions,project,flight,dust,pick,sight};
})(window);
