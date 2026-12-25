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
 function paint(g,art,row,opts){
  const {motion,leaders,selected,mode,ja,battle,phase=0,contact=.65}=opts;
  const e=motion?.event,t=motion?.progress||0;
  g.save();g.imageSmoothingEnabled=true;g.beginPath();g.rect(0,0,496,304);g.clip();
  if(row.mode==='field')g.drawImage(art.valley,0,0,496,304);
  else opts.castle(g,row,opts,art);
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
    g.fillStyle=blue?'#102d52f5':'#732015f5';g.fillRect(p.x-10,p.y-2,20,8);
    C.line(g,[p.x-10,p.y+6],[p.x+10,p.y+6],'#f8d490',.6);
    C.text(g,s,p.x,p.y+2,7.5,'#fff0c9','center',19);
   }
  }
  if(e){
   const [ax,ay]=project(e.from.x,e.from.y),[bx,by]=project(e.to.x,e.to.y);
   if(e.kind==='arrow'&&t<contact)flight(g,[ax,ay-10],[bx,by-9],t/contact);
   if(e.loss&&t>=contact){
    const a=(t-contact)/(1-contact);
    dust(g,bx,by-9,22,a,true);
    C.text(g,'−'+e.loss,bx,by-26-5*a,10,'#5a170e');
   }
  }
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
   if(!pending)pending=L.load(['companies','valley']).then(a=>{art=a;if(art)redraw();});
   return art;
  }
  return {ready,paint};
 }
 root.GameBattleEncounter={create,cursor,paint,positions,project,flight,dust};
})(window);
