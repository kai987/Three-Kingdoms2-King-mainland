// Local exhibition. These fixture positions never enter the game or its API.
(function(){
 'use strict';
 const L=window.GameBattleLand,E=window.GameBattleEncounter,A=window.GameBattleCastle,F=window.GameBattleFlotilla;
 const canvas=document.querySelector('canvas'),g=canvas.getContext('2d',{alpha:false});
 const notice=document.querySelector('[role=status]'),play=document.querySelector('#play'),toggle=document.querySelector('#toggle');
 const range=document.querySelector('#range');
 const pages=['danyang','hanzhong','chibi'],tabs=[...document.querySelectorAll('nav a')];
 const cache=A.create(()=>{if(art&&page===1)draw(position);}),media=matchMedia('(prefers-reduced-motion: reduce)');
 let art,page,animation,start,paused=true,position=0,alternate=false;
 const row={mode:'field',units:[],round:1,stage:'orders'};
 const works={fort:'defenders',engine:'stone',grade:3,opened:false,moat:true,capacity:15,gate:15};
 const opts={leaders:{attackers:'孫',defenders:'曹'},own:'attackers',battle:{attacker:'wu',defender:'wei'},castle:cache.castle};
 function setup(){
  row.mode=page===1?'siege':'field';row.units=[];
  row.ground={attackers:[2,false],defenders:[page===1?5:0,false]};
  row.works=page===1?works:null;
  opts.orders=page===1?{a2:'engineer',a5:'engineer',a6:'volley'}:{a1:'pursue',a3:'volley',a5:'brace',a8:'brace'};
  opts.leaders.attackers=page===0?'孫':page===1?'劉':'周';
  for(const side of ['attackers','defenders'])for(let j=0;j<11;j++){
   const n=side==='attackers',defending=!n&&page===1;
   const x=defending?[13,10,12,12,9,12,8,12,10,10,9][j]:[2,4,6,5,4,6,5,4,7,7,6][j];
   const y=defending?[5,2,3,6,4,4,5,7,5,6,6][j]:[5,2,1,3,5,6,7,8,4,5,8][j];
   row.units.push({id:side[0]+j,side,kind:j?['archer','cavalry','infantry'][j%3]:'general',
    x:page===1?n?[1,3,4,3,2,4,3,2,4,5,4][j]:x:n?x:15-x,y,health:96,troops:96-j*3});
  }
 }
 const report={formation:'wedge',order:'fire',owner:'wu',enemy:'wei',weather:{wind:1,flow:1,storm:0},stages:[4,2,-1]};
 function draw(p){
  position=p;
  if(page===2){
   report.formation=alternate?'linked':'wedge';
   const {phase}=F.paint(g,art,report,p,opts.leaders);
   notice.textContent=(alternate?'連環':'鋒矢')+' · '+['遠射','接舷','搶灘'][phase];
  }else{
   opts.mode=alternate&&page===0?'troops':'kind';opts.phase=p*23;
   const source=row.units[3],target=row.units[14];
   const step=Math.min(2,Math.floor(p*3)),progress=p*3-step;
   opts.motion={event:{actor:source.id,target:target.id,from:source,to:target,kind:'arrow',loss:8},progress};
   opts.selected=source.id;
   row.round=step+1;
   if(page===0){
    const rider=row.units[1];
    rider.x=3+2.7*Math.sin(Math.PI*p);rider.y=2+.6*Math.sin(Math.PI*p);
    if(range.getAttribute('aria-pressed')==='true'){
     opts.motion=null;
     notice.textContent='弓 3 · 駐射五格 · 紅框為目標';
    }else notice.textContent=['騎兵前出','弓兵齊射','列槍掩射'][step];
   }else{
    row.works.gate=alternate?0:15-(step+Number(progress>=.62))*5;
    row.works.opened=alternate||!row.works.gate;row.works.engine=alternate?'ladder':'stone';
    opts.orders=works.opened?{}:{a2:'engineer',a5:'engineer',a6:'volley'};
    opts.motion=null;
    notice.textContent=alternate?'雲梯 · 兩翼已通':works.opened?'破門 · 進城':'投石 · 兩隊助攻';
   }
   E.paint(g,art,row,opts);
   if(page===1&&!alternate)A.gateStrike(g,{engine:'stone'},false,progress);
  }
 }
 function stop(){
  cancelAnimationFrame(animation);paused=true;play.textContent=position>=1?'重播演武':'繼續演武';
 }
 function run(){
  if(!paused){stop();return;}
  range.setAttribute('aria-pressed','false');
  if(position>=1)position=0;
  if(media.matches){draw(Math.min(1,position+.25));play.textContent='切換階段';return;}
  paused=false;start=performance.now()-position*6500;play.textContent='暫停演武';
  let prev=-Infinity;
  function tick(now){
   if(document.hidden){stop();return;}
   if(now-prev>31){draw(Math.min(1,Math.max(0,(now-start)/6500)));prev=now;}
   if(position<1)animation=requestAnimationFrame(tick);else stop();
  }
  animation=requestAnimationFrame(tick);
 }
 function select(){
  stop();page=Math.max(0,pages.indexOf(location.hash.slice(1)));alternate=false;
  range.hidden=page!==0;range.setAttribute('aria-pressed','false');
  tabs.forEach((link,i)=>{if(page===i)link.setAttribute('aria-current','page');else link.removeAttribute('aria-current');});
  canvas.setAttribute('aria-label',tabs[page].textContent);canvas.dataset.scene=pages[page];
  toggle.textContent=['切換標註','開閉城門','切換船陣'][page];
  setup();draw(page===2?.47:.2);
  play.textContent=media.matches?'切換階段':'播放演武';
  if(!media.matches){position=0;run();}
 }
 async function boot(){
  art=await L.load(['companies','valley','works','basin','river','fleet','terrain']);
  if(!art){notice.textContent='素材載入失敗，請重新整理。';return;}
  cache.ready();await Promise.resolve();
  if(innerWidth<600){canvas.width=992;canvas.height=608;}
  g.scale(canvas.width/496,canvas.width/496);
  play.disabled=toggle.disabled=false;
  range.onclick=()=>{
   stop();
   range.setAttribute('aria-pressed',String(range.getAttribute('aria-pressed')!=='true'));
   draw(position);
  };
  toggle.onclick=()=>{alternate=!alternate;draw(position);};
  play.onclick=run;
  addEventListener('hashchange',select);document.addEventListener('visibilitychange',()=>{if(document.hidden)stop();});
  media.addEventListener('change',stop);select();
 }
 boot();
})();
