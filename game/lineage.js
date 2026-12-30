/* Read-only family graph. Historical identities and campaign slots are different namespaces. */
'use strict';
(function(root){
 const cache=new WeakMap();
 const stats=p=>p&&[p.leadership,p.martial_strength??p.martial,p.intellect,p.politics,p.virtue];
 const own=(o,k)=>o&&Object.hasOwn(o,k)?o[k]:undefined;

 function graph(data,catalog,game,pending={}){
  const people=new Map(),slots=new Map();
  const person=(key,fields={})=>{
   if(!people.has(key))people.set(key,{key,up:new Map(),down:new Map(),mates:new Map(),kin:new Map()});
   return Object.assign(people.get(key),fields);
  };
  const link=(a,b,kind,source,row=null)=>{
   if(!a||!b||a===b)return;
   const both=(left,right)=>{
    for(const [group,p] of [[left,b],[right,a]]){
     if(!group.has(p.key))group.set(p.key,[]);
     group.get(p.key).push({kind,source,row});
    }
   };
   if(kind==='w')both(a.mates,b.mates);
   else if('suc'.includes(kind))both(a.kin,b.kin);
   else both(a.down,b.up);
  };
  const fixed=data.people.map(([key,name,gender,ratings,birth])=>person(key,{name,gender,stats:ratings,birth,external:key.startsWith('@')}));
  for(const [kind,a,b,source] of data.edges)link(fixed[a],fixed[b],kind,source);
  for(const p of catalog.library||[]){
   const node=person(p.person_id,{name:p.name,slot:p.id,record:p,birth:p.birth,stats:stats(p)});
   slots.set(String(p.id),node);
  }
  const ext=game?.extension,book=ext?.households;
  if(game){
   for(const [id,o] of Object.entries(game.officers||{})){
    const key=o.person_id||slots.get(id)?.key||id;
    const p=person(key);
    const clerk=own(ext?.civil_staff?.people,id);
    Object.assign(p,{slot:o.runtime_id??p.slot??id,live:o,age:o.age,alive:o.alive,
     name:clerk?.name||p.name||own(catalog.names,id),portrait:clerk?.portrait,gender:clerk?.gender||p.gender,
     stats:stats(o.profile)||p.stats});
    slots.set(id,p);
   }
   for(const [id,p] of Object.entries(pending)){
    if(!slots.has(id))slots.set(id,person(id,{...p,pending:true}));
   }
   const ref=k=>slots.get(String(k));
   for(const row of book?.couples||[]){
    const [a,b]=row.parents.map(ref);
    link(a,b,'w','game',row);
   }
   for(const [id,child] of Object.entries(book?.children||{})){
    const node=ref(id);
    if(!node)continue;
    node.child=child;
    for(const parent of book.couples[child.pair]?.parents||[])link(ref(parent),node,'p','game',child);
   }
  }
  // Compare only neighbours of each known biological parent. Never treat
  // surname, co-parenthood, adoption, sworn brotherhood or mentoring as blood.
  function sides(p){
   const siblings=new Map(),collateral=new Map();
   for(const [id,ties] of p.kin)(ties.some(t=>t.kind==='s')?siblings:collateral).set(id,ties);
   for(const [parent,up] of p.up){
    if(!up.some(t=>t.kind==='p'))continue;
    for(const [id,edges] of people.get(parent).down){
     if(id===p.key||siblings.has(id)||!edges.some(t=>t.kind==='p'))continue;
     const sources=[...up,...edges].filter(t=>t.kind==='p').map(t=>t.source);
     siblings.set(id,[{kind:'s',source:sources.includes('game')?'game':sources.includes('L')?'L':'R'}]);
     collateral.delete(id);
    }
   }
   return {siblings,collateral};
  }
  return {people,slots,sides,person};
 }

 function load(v,preview,request){
  const key=preview||v,prior=cache.get(key);
  if(prior&&prior.revision===v.revision&&prior.view===v)return prior.promise;
  const game=preview?null:v.game,book=game?.extension?.households;
  const entry={revision:v.revision,view:v};
  entry.promise=Promise.resolve().then(async()=>{
   const missing=rows=>Object.keys(rows||{}).some(id=>!own(game.officers,id));
   let pending={};
   if(book&&(missing(book.children)||missing(book.matches))){
    const reply=await request('/api/lineage?revision='+entry.revision);
    if(reply.revision!==entry.revision)throw Error('Stale family records');
    pending=reply.people;
   }
   // Opening a scenario from a running campaign must not borrow its officers or their training.
   return graph(root.GameLineageData,preview?{}:v.catalog,game,pending);
  }).catch(error=>{if(cache.get(key)===entry)cache.delete(key);throw error;});
  cache.set(key,entry);
  return entry.promise;
 }

 // A generation grid with a shared vertex for each ancestor reached by
 // multiple branches. The two walks never expand spouses into unrelated clans.
 function layout(index,focus){
  const {people,sides}=index,center=people.get(focus);
  const {siblings,collateral}=sides(center);
  const nodes=[],links=[],byId=new Map(),counts={up:0,down:0};
  const add=(id,row,group,ties=[])=>{
   const n={id,row,group,ties,x:0,y:0};
   byId.set(id,n);nodes.push(n);
   return n;
  };
  const origin=add(focus,0,'center');
  for(const direction of ['up','down']){
   const sign=direction==='up'?-1:1;
   const todo=[origin],branches=new Map(),width=new Map();
   for(let i=0;i<todo.length;i++){
    const from=todo[i];
    for(const [id,ties] of people.get(from.id)[direction]){
     const step=ties[0].kind==='g'?2:1;
     const row=from.row+sign*step;
     let to=byId.get(id);
     if(!to){
      to=add(id,row,direction,ties);
      if(!branches.has(from))branches.set(from,[]);
      branches.get(from).push(to);todo.push(to);counts[direction]++;
     }
     if((to.row-from.row)*sign>0)links.push({from,to,ties});
    }
   }
   // Reserve a disjoint interval for each branch, then centre each parent
   // over its own children. A shared ancestor keeps both links but only one card.
   for(let i=todo.length-1;i>=0;i--){
    const children=branches.get(todo[i]);
    width.set(todo[i],children?children.reduce((sum,n)=>sum+width.get(n),0):104);
   }
   for(const from of todo){
    let left=from.x-width.get(from)/2;
    for(const n of branches.get(from)||[]){
     n.x=left+width.get(n)/2;
     left+=width.get(n);
    }
   }
  }
  for(const [group,entries,sign] of [['siblings',siblings,-1],['mates',center.mates,1]]){
   let i=0;
   for(const [id,ties] of entries){
    const n=add(id,0,group,ties);
    n.x=sign*(118+104*i++);
    links.push({from:origin,to:n,ties});
   }
  }
  for(const n of nodes)n.y=n.row*154;
  return {nodes,links,origin,counts,siblings,collateral};
 }

 const escape=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const loc=()=>root.GameI18n.locale;
 const t=(zh,ja)=>loc()==='ja'?ja:zh;
 const label=p=>escape(root.GameI18n.t(p.name));
 const when=m=>Math.floor(m/12)+'年'+(m%12+1)+'月';
 const ended={
  separate:['和離','協議離婚'],repudiate:['休妻','離縁'],dismiss:['遣妾','側室離縁'],break_treaty:['解除聯姻','婚姻解消']
 };
 function marriage(row,a,b){
  if(row.ended)return t(...(ended[row.ended.reason]||['前配偶','元配偶者']));
  if(a.alive===false||b.alive===false)return t('喪偶','死別');
  if(row.promoted)return t('扶正','正室昇格');
  if(row.secondary)return t('側室','側室');
  if(row.kind==='treaty')return t('聯姻','政略婚');
  return t('正婚','婚姻');
 }
 function source(code){
  return code==='game'?t('本局','戦役'):code==='L'?t('文學','物語'):code==='R'?t('家錄','登録'):t('史載','史伝');
 }
 function role(n,p,center){
  if(n.group==='center')return t('本人','本人');
  const tie=n.ties.findLast(x=>x.row)||n.ties[0];
  if(n.group==='mates')return tie.row?marriage(tie.row,p,center):t('配偶','配偶者');
  if(n.group==='siblings'){
   if(!p.gender)return t('手足','きょうだい');
   return p.gender==='female'?t('姊妹','姉妹'):t('兄弟','兄弟');
  }
  const up=n.group==='up',d=Math.abs(n.row);
  const female=p.gender==='female';
  if(tie.kind==='a'&&d===1)return up?(female?t('養母','養母'):t('養父','養父')):(female?t('養女','養女'):t('養子','養子'));
  if(tie.kind==='f'&&d===1)return up?t('撫養人','養育者'):t('受撫養','被養育者');
  if(d===1){
   if(!p.gender)return up?t('父母','親'):t('子女','子');
   return up?(female?t('母親','母'):t('父親','父')):(female?t('女兒','娘'):t('兒子','息子'));
  }
  if(d===2)return up?(female?t('祖母','祖母'):t('祖父','祖父')):t('孫輩','孫');
  if(d===3)return up?t('曾祖','曽祖'):t('曾孫','曽孫');
  return d+t('代','代')+(up?t('祖','祖'):t('孫','孫'));
 }
 function portrait(p,opt,large=false){
  if(p.external)return '<span class="kin-monogram" aria-hidden="true">'+escape([...root.GameI18n.t(p.name)][0])+'</span>';
  if(p.portrait)return root.GamePortraits.civilHtml(p.portrait,p.name);
  return root.GamePortraits.html(p.key,p.name,{size:large?'detail':'roster',
   year:opt.preview?.year,enthroned:opt.preview?.crowned?.has(p.key)});
 }
 function info(p,index,opt,tree){
  const {people}=index;
  const pairs=[];
  for(const [key,ties] of p.mates){
   const other=people.get(key);
   for(const tie of [...ties].reverse()){
    const r=tie.row;
    const desc=r?[marriage(r,p,other),when(r.start),r.promoted?when(r.promoted)+' '+t('扶正','正室昇格'):'',
     r.ended?when(r.ended.month)+' '+t('解除','解消'):''].filter(Boolean).join(' · '):t('配偶','配偶者');
    pairs.push('<li><button data-person-key="'+escape(key)+'">'+label(other)+'</button><small>'+source(tie.source)+' · '+desc+'</small></li>');
   }
  }
  const side=[...tree.collateral].map(([id,ties])=>'<li><button data-person-key="'+escape(id)+'">'+label(people.get(id))+
   '</button><small>'+t(...({c:['旁系','傍系'],u:['叔舅甥姪','叔伯・甥姪']}[ties[0].kind]))+'</small></li>');
  const year=opt.preview?.year??opt.view.game?.year;
  const age=p.age??(p.birth&&year?year-p.birth:null);
  const phase=p.record?.year_state;
  const unborn=phase==='not_born'||age<0;
  const missing=p.record?.retirement_reason==='whereabouts_unknown';
  const deceased=!unborn&&(phase==='dead'||(p.alive===false&&phase!=='not_appeared'));
  const status=[
   missing?t('下落不明','消息不明'):unborn?t('尚未出生','未出生'):deceased?t('已故','故人'):Number.isInteger(age)?age+t(' 歲',' 歳'):'',
   phase==='not_appeared'&&!unborn?t('未登場','未登場'):'',
   p.pending&&p.alive?t('未入仕','未仕官'):'',
   p.record?.year_state==='uncommissioned'&&!opt.preview?t('未入仕','未仕官'):'',
   !opt.preview&&!deceased&&!missing&&p.live?.faction_id?escape(opt.faction(p.live.faction_id)):'',
   p.external?t('史籍人物','史伝の人物'):'',
   p.child?when(p.child.birth)+'生':''
  ].filter(Boolean);
  const canOpen=p.record||p.live||p.pending||p.stats;
  return '<div class="kin-id">'+portrait(p,opt,true)+'<div><h3>'+label(p)+'</h3><p>'+status.join(' · ')+'</p>'+
   (canOpen?'<button class="kin-detail" data-kin-info>'+t('武將情報','武将情報')+' ↗</button>':'')+'</div></div>'+
   (p.stats?'<dl>'+[...t('統武智政魅','統武知政魅')].map((a,i)=>'<div><dt>'+a+'</dt><dd>'+escape(p.stats[i]??'—')+'</dd></div>').join('')+'</dl>':'')+
   (pairs.length?'<h4>'+t('婚姻紀錄','婚姻記録')+'</h4><ul>'+pairs.join('')+'</ul>':'')+
   (side.length?'<h4>'+t('旁系親屬','傍系親族')+'</h4><ul>'+side.join('')+'</ul>':'')+
   '<p class="kin-note">'+t('家錄取自武將親屬資料。當前婚姻以本局紀錄為準。虛線表示收養或撫養。','登録は武将の親族資料です。現在の婚姻は戦役の記録を参照してください。破線は養子・養育です。')+'</p>';
 }
 function draw(host,index,focus,opt,steps,scale){
  const center=index.people.get(focus),tree=layout(index,focus);
  const jumps=[['up',t('先祖','先祖'),tree.counts.up],['siblings',t('兄弟姊妹','兄弟姉妹'),tree.siblings.size],
   ['mates',t('婚配','婚姻'),center.mates.size],['down',t('子孫','子孫'),tree.counts.down]];
  const button=(cmd,text,disabled=false)=>'<button type="button" data-kin="'+cmd+'"'+(disabled?' disabled':'')+'>'+text+'</button>';
  host.dataset.l10nNative=loc();
  host.innerHTML='<div class="kin-controls">'+button('back','‹ '+t('上一步','戻る'),!steps.length)+
   '<div class="kin-jumps">'+jumps.map(([k,title,count])=>button(k,title+' '+count,!count)).join('')+'</div>'+
   '<div class="kin-zoom">'+button('minus','−')+button('home',t('居中','中央'))+button('plus','＋')+'</div></div>'+
   '<div class="kin-body"><div class="kin-paper" tabindex="0" role="region" aria-label="'+label(center)+' '+t('家譜','家系図')+'">'+
   '<div class="kin-sheet"><div class="kin-canvas"></div></div></div><aside class="kin-record">'+info(center,index,opt,tree)+'</aside></div>';
  const paper=host.querySelector('.kin-paper'),sheet=paper.firstElementChild,canvas=sheet.firstElementChild;
  const positions=tree.nodes;
  let minX=0,maxX=0,minY=0,maxY=0;
  for(const n of positions){
   minX=Math.min(minX,n.x);maxX=Math.max(maxX,n.x);minY=Math.min(minY,n.y);maxY=Math.max(maxY,n.y);
  }
  const padX=Math.max(520,Math.ceil(paper.clientWidth/0.8)),padY=Math.max(384,Math.ceil(paper.clientHeight/0.8));
  const w=maxX-minX+2*padX,h=maxY-minY+2*padY;
  for(const n of positions){n.x+=padX-minX;n.y+=padY-minY;}
  const strokes=tree.links.map(({from:a,to:b,ties})=>{
   const mid=(a.y+b.y)/2;
   const along=a.y===b.y;
   const path=along?'M'+a.x+' '+a.y+'H'+b.x:'M'+a.x+' '+a.y+'V'+mid+'H'+b.x+'V'+b.y;
   const kind=along?b.group:ties.some(e=>e.kind==='a'||e.kind==='f')?'adopt':'line';
   return '<path class="kin-'+kind+'" d="'+path+'"/>';
  });
  canvas.innerHTML='<svg width="'+w+'" height="'+h+'" aria-hidden="true">'+strokes.join('')+'</svg>'+
   positions.map(n=>{
    const p=index.people.get(n.id);
    const tags=n.ties.some(e=>e.row)?[source('game')]:[...new Set(n.ties.map(e=>source(e.source)))];
    return '<button type="button" data-person-key="'+escape(n.id)+'" data-kin-group="'+n.group+'"'+
     (n.id===focus?' aria-current="true"':'')+'>'+portrait(p,opt)+'<strong>'+label(p)+'</strong><small>'+
     (tags.length?tags.join('·')+' ':'')+role(n,p,center)+'</small></button>';
   }).join('')+
   (positions.length===1?'<p class="kin-empty">'+t('尚無可考的直系、手足或婚姻紀錄。','直系・兄弟姉妹・婚姻の記録はありません。')+'</p>':'');
  const cards=canvas.querySelectorAll('button');
  for(let i=0;i<cards.length;i++){
   cards[i].style.left=positions[i].x+'px';cards[i].style.top=positions[i].y+'px';
  }
  if(positions.length===1){
   canvas.lastChild.style.left=tree.origin.x+'px';canvas.lastChild.style.top=tree.origin.y+91+'px';
  }
  const jump=(p,dy=0)=>{
   paper.scrollLeft=scale.value*p.x-paper.clientWidth/2;
   paper.scrollTop=scale.value*p.y-paper.clientHeight/2+dy;
  };
  const resize=()=>{
   canvas.style.transform='scale('+scale.value+')';
   sheet.style.width=Math.ceil(w*scale.value)+'px';sheet.style.height=Math.ceil(h*scale.value)+'px';
   host.querySelector('[data-kin=minus]').disabled=scale.value<=.4;
   host.querySelector('[data-kin=plus]').disabled=scale.value>=1.6;
   jump(tree.origin,!minY&&maxY?64:minY&&!maxY?-64:0);
  };
  resize();
  let drag=null,ignore=false;
  paper.onpointerdown=e=>{
   ignore=false;
   if(e.pointerType==='mouse'&&e.button===0)drag={x:e.clientX,y:e.clientY,left:paper.scrollLeft,top:paper.scrollTop};
  };
  paper.onpointermove=e=>{
   if(!drag||!(e.buttons&1))return;
   const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
   if(!ignore&&Math.hypot(dx,dy)<5)return;
   ignore=true;paper.setPointerCapture(e.pointerId);
   paper.scrollLeft=drag.left-dx;paper.scrollTop=drag.top-dy;
  };
  paper.onpointerup=paper.onpointercancel=()=>{drag=null;};
  paper.ondragstart=()=>false;
  host.onclick=e=>{
   const b=e.target.closest('button');if(!b)return;
   if(ignore&&paper.contains(b)&&e.detail){ignore=false;return;}
   if(b.dataset.personKey){
    if(b.dataset.personKey===focus){if(center.external)jump(tree.origin);else opt.detail(center);return;}
    steps.push(focus);opt.render(b.dataset.personKey);
   }else if(b.hasAttribute('data-kin-info'))opt.detail(center);
   else if(b.dataset.kin==='back'&&steps.length)opt.render(steps.pop());
   else if(b.dataset.kin==='home')jump(tree.origin);
   else if(['plus','minus'].includes(b.dataset.kin)){
    scale.value=Math.min(1.6,Math.max(.4,Math.round((scale.value+(b.dataset.kin==='plus'?.2:-.2))*10)/10));resize();
   }else{
    const n=positions.find(n=>n.group===b.dataset.kin);
    if(n)jump(n);
   }
  };
 }
 function open(opt){
  const {view,preview,dialog,openDialog,key}=opt;
  const previous=[...dialog.childNodes],scroll=dialog.scrollTop;
  const history=[],scale={value:root.innerWidth<640 ? .82 : .88};
  let focus=key,index;
  const back=()=>{
   dialog.replaceChildren(...previous);
   root.GameI18n.apply();
   opt.restore();
   dialog.querySelector('[data-lineage-open]')?.focus({preventScroll:true});
   dialog.scrollTop=scroll;
  };
  function show(){
   const home=t('返回人物','人物に戻る');
   openDialog(t('家譜','家系図'),'<section id="kin-tree" aria-live="polite"></section>',
    '<button type="button" data-kin-return>‹ '+home+'</button><button data-cancel>'+t('關閉','閉じる')+'</button>');
   const host=dialog.querySelector('#kin-tree');
   if(!host)return;
   dialog.querySelector('[data-kin-return]').onclick=back;
   const fresh=()=>host.isConnected&&dialog.open&&view===opt.current();
   opt.detail=p=>opt.profile(p,show);
   opt.render=id=>{
    if(!fresh())return;
    focus=id;
    const p=index.people.get(id);
    const title=dialog.querySelector('#dialog-title');
    title.textContent=root.GameI18n.t(p.name)+' · '+t('家譜','家系図');
    title.dataset.l10nNative=loc();
    draw(host,index,id,opt,history,scale);
    dialog.scrollTop=0;
    host.querySelector('[aria-current]')?.focus({preventScroll:true});
   };
   dialog.querySelector('#dialog-language').addEventListener('change',()=>queueMicrotask(()=>{
    if(fresh()&&index){opt.render(focus);root.GameI18n.apply();}
   }));
   host.textContent=t('查閱家譜中…','家系図を読み込んでいます…');
   load(view,preview,opt.request).then(g=>{
    if(!fresh())return;
    if(preview)g.person(key,opt.opening);
    if(!g.people.has(key))throw Error('Unknown officer');
    index=g;opt.render(focus);
   }).catch(error=>{
    if(!fresh())return;
    console.error(error);
    host.innerHTML='<p>'+t('家譜讀取失敗。','家系図を読み込めません。')+' <button>'+t('重試','再試行')+'</button></p>';
    host.querySelector('button').onclick=show;
   });
  }
  show();
 }
 const api={graph,layout,load,open};
 if(typeof module==='object'&&module.exports)module.exports=api;
 root.GameLineage=api;
})(globalThis);
