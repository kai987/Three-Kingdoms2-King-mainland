/* Read-only family graph. Historical identities and campaign slots are different namespaces. */
'use strict';
(function(root){
 const cache=new WeakMap();
 const stats=p=>p&&[p.leadership??50,p.martial_strength??p.martial,p.intellect,p.politics,p.virtue];
 const ratingsFor=raw=>raw&&raw[0]==null?[50,...raw.slice(1)]:raw;
 const own=(o,k)=>o&&Object.hasOwn(o,k)?o[k]:undefined;

 function graph(data,catalog,game,pending={}){
  const people=new Map(),slots=new Map();
  const person=(key,fields={})=>{
   if(!people.has(key))people.set(key,{key,up:new Map(),down:new Map(),mates:new Map(),kin:new Map()});
   return Object.assign(people.get(key),fields);
  };
  const link=(a,b,kind,source,row=null,rank=null,start=null)=>{
   if(!a||!b||a===b)return;
   const both=(left,right)=>{
    for(const [group,p] of [[left,b],[right,a]]){
     if(!group.has(p.key))group.set(p.key,[]);
     group.get(p.key).push({kind,source,row,rank,start});
    }
   };
   // Adoption and foster care are independent of biological parentage.
   if(kind==='p'&&a.gender)b[a.gender==='female'?'mother':'father']=a.key;
   if(kind==='w')both(a.mates,b.mates);
   else if('suc'.includes(kind))both(a.kin,b.kin);
   else both(a.down,b.up);
  };
  const ext=game?.extension,book=ext?.households;
  // A catalogue slot may be unborn, never deployed or already dead at scenario start.
  // Index the active roster first. Pre-campaign widows can also reference
  // a deceased husband, without giving him a slot in the live roster.
  const roster=new Map();
  for(const p of catalog.library||[]){
   if(game){roster.set(String(p.id),p);continue;}
   const node=person(p.person_id,{name:p.name,slot:p.id,birth:p.birth,stats:stats(p),reference:true});
   slots.set(String(p.id),node);
  }
  if(game){
   for(const [id,o] of Object.entries(game.officers||{})){
    const record=roster.get(id),key=o.person_id||record?.person_id||id;
    const clerk=own(ext?.civil_staff?.people,id);
    const node=person(key,{slot:o.runtime_id??record?.id??id,record,live:o,age:o.age,alive:o.alive,
     name:clerk?.name||record?.name||own(catalog.names,id),portrait:clerk?.portrait,gender:clerk?.gender,
     stats:stats(o.profile)||stats(record)});
    slots.set(id,node);
   }
   // Born children and generated spouses can exist before receiving an officer slot.
   for(const [id,p] of Object.entries(pending)){
    if(!own(book?.children,id)&&!own(book?.matches,id))continue;
    if(!slots.has(id))slots.set(id,person(id,{...p,stats:ratingsFor(p.stats),pending:true}));
   }
   if(book?.opening_version)for(const row of catalog.opening_widows||[]){
    const [a,b]=row.parents.map(String),record=roster.get(a),wife=slots.get(b);
    if(!record||!wife||slots.has(a))continue;
    const husband=person(record.person_id,{slot:record.id,record,name:record.name,alive:false,
     birth:record.birth,stats:stats(record)});
    link(husband,wife,'w','R',row,row.secondary?'side':'wife',row.opening_date);
   }
  }
  const fixed=data.people.map(([key,name,gender,raw,birth])=>{
   // A historical entry may not have a matching slot in this scenario.
   const ratings=ratingsFor(raw);
   if(!game)return person(key,{name,gender,stats:ratings,birth,reference:true,external:key.startsWith('@')});
   const node=people.get(key);
   if(node){node.name??=name;node.gender??=gender;node.stats??=ratings;node.birth=birth;}
   return node;
  });
  const absentParents=new Map(),openingDates=new Map();
  for(const [kind,a,b,source,rank,start,end] of data.edges){
   if(!game&&source==='L')continue; // Literary additions do not belong to the historical register.
   if(game&&kind==='w'){
    // Only a recorded pre-campaign separation can appear here. Never invent a live spouse.
    const x=fixed[a],y=fixed[b];
    if(x&&y&&start&&end){
     const k=[String(x.slot),String(y.slot)].sort().join('|');
     openingDates.set(k,start);
     const old=book?.social?.edges?.[k];
     if(old?.kind==='former'){
      const month=date=>Math.floor(date/100)*12+date%100-1;
      link(x,y,'w','game',{parents:[old.a,old.b],start:month(start),secondary:rank==='side',
       ended:{month:month(end),reason:'former'}},rank,start);
     }
    }
    continue;
   }
   if(game&&kind==='p'&&!fixed[a]&&fixed[b]){
    if(!absentParents.has(a))absentParents.set(a,[]);
    absentParents.get(a).push(fixed[b]);
   }
   link(fixed[a],fixed[b],kind,source,null,rank,start);
  }
  // Preserve siblings without inserting a placeholder for their absent parent.
  for(const children of absentParents.values()){
   for(let i=1;i<children.length;i++)for(let j=0;j<i;j++){
    const a=children[i],b=children[j];
    if(!a.kin.get(b.key)?.some(t=>t.kind==='s'))link(a,b,'s','R');
   }
  }
  if(game){
   const ref=k=>slots.get(String(k));
   // Live adoptions keep the biological branches and the historical register intact.
   for(const edge of Object.values(book?.social?.edges||{})){
    if(edge.kind==='adopt')link(ref(edge.a),ref(edge.b),'a','game',edge);
   }
   for(const row of book?.couples||[]){
    const [a,b]=row.parents.map(ref);
    const start=row.opening?openingDates.get(row.parents.map(String).sort().join('|')):null;
    link(a,b,'w','game',row,null,start);
   }
   for(const [id,child] of Object.entries(book?.children||{})){
    const node=ref(id);
    if(!node)continue;
    node.child=child;
    const [father,mother]=book.couples[child.pair]?.parents.map(ref)||[];
    link(father,node,'p','game',child);
    link(mother,node,'p','game',child);
    node.father=father?.key;
    node.mother=mother?.key;
   }
  }
  // Preserve live marriages in campaign order. Rank only breaks undated historical ties.
  for(const p of people.values()){
   if(p.mates.size<2)continue;
   const order=([key,ties])=>game?0:2*spouseOrder(ties)+Number(!!people.get(key).external);
   p.mates=new Map([...p.mates].sort((a,b)=>marriageDate(a[1])-marriageDate(b[1])||order(a)-order(b)));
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

 function load(v,preview,request,mode=preview||!v.game?'history':'campaign'){
  const key=preview||v;
  let entry=cache.get(key);
  if(!entry||entry.revision!==v.revision||entry.view!==v){
   entry={revision:v.revision,view:v};
   cache.set(key,entry);
  }
  if(entry[mode])return entry[mode];
  const game=mode==='campaign'&&!preview?v.game:null,book=game?.extension?.households;
  entry[mode]=Promise.resolve().then(async()=>{
   const missing=rows=>Object.keys(rows||{}).some(id=>!own(game.officers,id));
   let pending={};
   if(book&&(missing(book.children)||missing(book.matches))){
    const reply=await request('/api/lineage?revision='+entry.revision);
    if(reply.revision!==entry.revision)throw Error('Stale family records');
    pending=reply.people;
   }
   return graph(root.GameLineageData,preview?{}:v.catalog,game,pending);
  }).catch(error=>{delete entry[mode];throw error;});
  return entry[mode];
 }

 // Keep each sibling set in its own interval, including descendants' space.
 function marriageDate(ties){
  const tie=ties?.at(-1),month=tie?.row?.start;
  // The register uses YYYYMM, live marriages use a zero-based month.
  return tie?.start??(month==null?Infinity:Math.floor(month/12)*100+month%12+1);
 }
 function spouseOrder(ties){
  const tie=ties.at(-1);
  if(tie.row?.ended)return 2;
  return tie.row?.secondary||tie.rank==='side'?1:0;
 }
 // A father and each of his children must see the same maternal branches.
 // Keep the separate marriage record chronological.
 function orderBranches(people,row){
  const birth=n=>{
   const p=people.get(n.id);
   if(p.child?.birth!=null)return 3*p.child.birth+(p.child.birth_phase??0);
   return p.birth?36*p.birth:Infinity;
  };
  const older=(a,b)=>birth(a)-birth(b)||
   (people.get(a.id).child?.order??0)-(people.get(b.id).child?.order??0)||
   (a.id<b.id?-1:a.id>b.id?1:0);
  for(const g of row)g.children.sort(older);
  return row.sort((a,b)=>a.order-b.order||marriageDate(a.marriage)-marriageDate(b.marriage)||
   (a.children.length&&b.children.length?older(a.children[0],b.children[0]):b.children.length-a.children.length));
 }
 // A common child alone never establishes a marriage between the adults.
 function childBranches(index,center,children,width,byId){
  const groups=new Map(),other=center.gender==='female'?'father':'mother';
  for(const n of children){
   const child=index.people.get(n.id);
   const kind=n.ties[0].kind;
   const parent=kind==='p'?index.people.get(child[other]):null;
   const id=parent?.key??kind;
   const marriage=parent&&center.mates.get(id);
   const order=marriage?(other==='mother'?spouseOrder(marriage):0):parent?3:kind==='p'?4:5;
   if(!groups.has(id))groups.set(id,{kind,parent,marriage,order,children:[],width:0});
   const group=groups.get(id);
   group.children.push(n);
   group.width+=width.get(n);
  }
  if(![...groups.values()].some(g=>g.parent))return [];
  // Reserve a card, but no child band or mother shortcut, for spouses
  // without children. Otherwise a childless wife sits beyond every branch.
  if(other==='mother'&&center.mates.size>1){
   for(const [id,marriage] of center.mates){
    if(!groups.has(id)&&!byId.has(id))groups.set(id,{kind:'w',parent:index.people.get(id),
     marriage,order:spouseOrder(marriage),children:[],width:104});
   }
  }
  const sorted=orderBranches(index.people,[...groups.values()]);
  let x=-sorted.reduce((sum,g)=>sum+g.width+26,0)/2;
  for(const [i,g] of sorted.entries()){
   g.x=x+(g.width+26)/2;
   x+=13;
   if(!g.children.length)x+=g.width;
   for(const n of g.children){
    n.branch=i;
    n.x=x+width.get(n)/2;
    x+=width.get(n);
   }
   x+=13;
  }
  return sorted;
 }

 // At a child's level, order biological branches by the father's recorded
 // marriage, then by date. Never infer a spouse from a shared child.
 function siblingRow(people,center,nodes,origin){
  if(!nodes.length)return [];
  const father=people.get(center.father),groups=new Map();
  for(const n of [...nodes,origin]){
   const p=people.get(n.id),mother=people.get(p.mother);
   // Separate unknown mothers even when the children have the same surname.
   const key=mother?.key??n;
   if(!groups.has(key)){
    const marriage=mother&&father?.mates.get(mother.key);
    const order=marriage?spouseOrder(marriage):mother?3:4;
    groups.set(key,{mother,marriage,order,children:[],own:false});
   }
   const g=groups.get(key);
   g.children.push(n);
   if(n===origin)g.own=true;
  }
  const row=orderBranches(people,[...groups.values()]);
  let x=0;
  for(const g of row){
   for(const n of g.children){
    const half=n===origin?59:52;
    n.x=x+half;
    x+=2*half;
   }
   x+=20;
  }
  const offset=origin.x;
  for(const g of row)for(const n of g.children)n.x-=offset;
  return row;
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
  let groups=[];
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
   if(direction==='down')groups=childBranches(index,center,branches.get(origin)||[],width,byId);
   for(const from of todo){
    if(groups.length&&from===origin)continue;
    let left=from.x-width.get(from)/2;
    for(const n of branches.get(from)||[]){
     n.x=left+width.get(n)/2;
     left+=width.get(n);
    }
   }
  }
  // Use the actual other parent's card as the fork. Unrecorded parents,
  // adoption and foster care use a caption, never a synthetic person.
  for(const g of groups){
   const id=g.parent?.key;
   if(id&&!byId.has(id)){
    g.head=add(id,0,g.marriage?'mates':'coParent',g.marriage);
    g.head.parentBranch=true;
    g.head.x=g.x;
   }else g.head={x:g.x,y:166,caption:true};
   links.push({from:origin,to:g.head,ties:[]});
  }
  for(const edge of links){
   if(edge.from===origin&&edge.to.branch!=null)edge.from=groups[edge.to.branch].head;
  }
  // A sibling can share just one parent with the focus. Use their own
  // biological record, never the father's current spouse or a foster parent.
  const peers=[];
  for(const [id,ties] of siblings){
   if(!byId.has(id))peers.push(add(id,0,'siblings',ties));
  }
  const siblingGroups=siblingRow(people,center,peers,origin);
  if(siblingGroups.length){
   const own=siblingGroups.find(g=>g.own);
   const parents=[center.father,center.mother].map(k=>byId.get(k)).filter(n=>n?.row===-1);
   if(parents.length){
    const mid=(own.children[0].x+own.children.at(-1).x)/2;
    const shift=mid-parents.reduce((sum,p)=>sum+p.x,0)/parents.length;
    for(const n of nodes)if(n.row<0)n.x+=shift;
   }
   // The maternal fork replaces only the direct birth lines. Keep adoption,
   // foster care and every older generation connected independently.
   for(let i=links.length-1;i>=0;i--){
    const l=links[i];
    if(l.from===origin&&parents.includes(l.to)&&l.ties.every(t=>t.kind==='p'))links.splice(i,1);
   }
   for(const g of siblingGroups){
    g.parents=parents.filter(n=>g.children.every(child=>{
     const p=people.get(child.id);
     return p.father===n.id||p.mother===n.id;
    }));
   }
   // A shared mother can have children with different fathers.
   for(const parent of parents)if(!own.parents.includes(parent))links.push({from:origin,to:parent,ties:[]});
  }
  let right=(siblingGroups.at(-1)?.children.at(-1).x??0)+118;
  const remaining=[...center.mates].filter(([id])=>!byId.has(id));
  if(center.gender!=='female')remaining.sort((a,b)=>spouseOrder(a[1])-spouseOrder(b[1]));
  for(const [id,ties] of remaining){
   const n=add(id,0,'mates',ties);
   n.x=right;right+=104;
   links.push({from:origin,to:n,ties});
  }
  const parentGap=siblingGroups.some(g=>!g.own)?116:0;
  for(const n of nodes)n.y=n.parentBranch?166:n.row*154+(n.row<0?-parentGap:groups.length&&n.row>0?166:0);
  return {nodes,links,origin,counts,siblings,collateral,groups,siblingGroups,parentGap};
 }

 const escape=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const loc=()=>root.GameI18n.locale;
 const t=(zh,ja)=>loc()==='ja'?ja:zh;
 const displayName=p=>p.portrait?root.GameI18n.generatedName(p.name):root.GameI18n.t(p.name);
 const label=p=>escape(displayName(p));
 const when=m=>Math.floor(m/12)+'年'+(m%12+1)+'月';
 const ended={
  separate:['和離','協議離婚'],repudiate:['休妻','離縁'],dismiss:['遣妾','側室離縁'],break_treaty:['解除聯姻','婚姻解消']
 };
 function marriage(row,a,b){
  if(row.ended)return t(...(ended[row.ended.reason]||['前配偶','元配偶者']));
  if(a.alive===false||b.alive===false)return t('喪偶','死別');
  if(row.promoted)return t('扶正','正室昇格');
  if(row.secondary)return t('側室','側室');
  if(row.opening)return t('正妻','正室');
  if(row.kind==='treaty')return t('聯姻','政略婚');
  return t('正婚','婚姻');
 }
 function source(code){
  return code==='game'?t('本局','戦役'):code==='L'?t('文學','物語'):code==='R'?t('家錄','登録'):t('史載','史伝');
 }
 function historicalRank(tie,person,detail=false){
  if(!tie.rank)return t('配偶','配偶者');
  if(!detail&&person.gender==='male')return t('丈夫','夫');
  if(detail&&tie.rank==='promoted')return t('側室轉正妻','側室から正室へ');
  return tie.rank==='side'?t('側室','側室'):t('正妻','正室');
 }
 function role(n,p,center){
  if(n.group==='center')return t('本人','本人');
  const tie=n.ties.findLast(x=>x.row)||n.ties[0];
  if(n.parentBranch||n.group==='mates'){
   if(!tie)return '';
   const row=tie.row;
   if(!row)return historicalRank(tie,p);
   // A campaign couple stores the husband first. Keep events such as
   // promotion and treaty formation in the marriage record, off the card.
   if(String(row.parents[0])!==String(center.slot??center.key)){
    if(row.ended)return t('前夫','元夫');
    return p.alive===false?t('已故丈夫','亡き夫'):t('丈夫','夫');
   }
   if(row.ended)return row.secondary?t('前側室','元側室'):t('前妻','元妻');
   if(p.alive===false)return row.secondary?t('已故側室','亡き側室'):t('已故正妻','亡き正室');
   return row.secondary?t('側室','側室'):t('正妻','正室');
  }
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
  if(p.external){
   // Localize the full name once. A standalone 金 would be relabelled as currency.
   const name=root.GameI18n.t(p.name);
   const title=/^(.{2})公主$/u.exec(name);
   const mark=title?title[1]:[...name][0];
   return '<span class="kin-monogram'+(title?' kin-title':'')+'" aria-hidden="true" data-l10n-literal>'+escape(mark)+'</span>';
  }
  if(p.portrait)return root.GamePortraits.civilHtml(p.portrait,p.name);
  return root.GamePortraits.html(p.key,p.name,{size:large?'detail':'roster',
   year:opt.preview?.year,enthroned:opt.preview?.crowned?.has(p.key)});
 }
 function parentTitle(center){
  return center.gender==='female'?t('生父','実父'):t('生母','実母');
 }
 function branchLabel(g,center){
  if(g.parent)return label(g.parent);
  if(g.kind==='a')return t('收養','養子');
  if(g.kind==='f')return t('撫養','養育');
  if(g.kind==='g')return t('孫輩','孫');
  return parentTitle(center)+t('未載','不詳');
 }
 function branchNav(tree,center){
  if(tree.groups.filter(g=>g.children.length).length<2)return '';
  const title=center.gender==='female'?t('按生父定位','実父別'):t('按生母定位','実母別');
  return '<div class="kin-branches"><span>'+title+'</span><div>'+
   tree.groups.map((g,i)=>!g.children.length?'':'<button type="button" data-kin-branch="'+i+'">'+branchLabel(g,center)+
    ' <b>'+g.children.length+'</b></button>').join('')+'</div></div>';
 }
 function siblingNav(tree){
  const links=tree.siblingGroups.map((g,i)=>g.mother?
   '<button type="button" data-kin-siblings="'+i+'">'+label(g.mother)+' <b>'+g.children.length+'</b></button>':'').join('');
  return links&&tree.siblingGroups.length>1?'<div class="kin-branches"><span>'+t('子女按生母','実母別の子ども')+'</span><div>'+links+'</div></div>':'';
 }
 // The branch already identifies the other parent visually. Keep that
 // information available when a card is read without the surrounding tree.
 function parentDescription(index,center,n,p){
  if(n.parentBranch)return parentTitle(center);
  if(n.group==='siblings'){
   const mother=index.people.get(p.mother);
   return mother?t('生母','実母')+' · '+label(mother):t('生母未載','実母不詳');
  }
  if(n.group!=='down'||n.row!==1)return '';
  const other=index.people.get(center.gender==='female'?p.father:p.mother);
  return parentTitle(center)+(other?' · '+label(other):t('未載','不詳'));
 }
 function info(p,index,opt,tree){
  const {people}=index;
  const pairs=[];
  for(const [key,ties] of p.mates){
   const other=people.get(key);
   for(const tie of [...ties].reverse()){
    const r=tie.row;
    const desc=r?.widowed_date?[historicalRank(tie,other),Math.floor(r.opening_date/100)+t(' 年成婚',' 年婚姻'),
     Math.floor(r.widowed_date/100)+t(' 年喪偶',' 年死別')].join(' · '):
     r?[marriage(r,p,other),r.opening?t('開局已有','開始時から'):when(r.start),r.promoted?when(r.promoted)+' '+t('扶正','正室昇格'):'',
     r.ended?when(r.ended.month)+' '+t('解除','解消'):''].filter(Boolean).join(' · '):historicalRank(tie,other,true);
    pairs.push('<li><button data-person-key="'+escape(key)+'">'+label(other)+'</button><small>'+source(tie.source)+' · '+desc+'</small></li>');
   }
  }
  const side=[...tree.collateral].map(([id,ties])=>'<li><button data-person-key="'+escape(id)+'">'+label(people.get(id))+
   '</button><small>'+t(...({c:['旁系','傍系'],u:['叔舅甥姪','叔伯・甥姪']}[ties[0].kind]))+'</small></li>');
  const year=opt.preview?.year??(p.reference?null:opt.view.game?.year);
  const age=p.age??(p.birth&&year?year-p.birth:null);
  const phase=p.record?.year_state;
  const unborn=phase==='not_born'||age<0;
  const missing=p.record?.retirement_reason==='whereabouts_unknown';
  const deceased=!unborn&&(p.alive===false||(!p.live&&phase==='dead'));
  const status=[
   missing?t('下落不明','消息不明'):unborn?t('尚未出生','未出生'):deceased?t('已故','故人'):Number.isInteger(age)?age+t(' 歲',' 歳'):'',
   phase==='not_appeared'&&!unborn?t('未登場','未登場'):'',
   p.pending&&p.alive?t('未入仕','未仕官'):'',
   p.record?.year_state==='uncommissioned'&&!opt.preview?t('未入仕','未仕官'):'',
   !opt.preview&&!deceased&&!missing&&p.live?.faction_id?escape(opt.faction(p.live.faction_id)):'',
   p.external?t('史籍人物','史伝の人物'):'',
   p.reference&&!opt.preview&&p.birth?p.birth+t(' 年生',' 年生まれ'):'',
   p.child?when(p.child.birth)+'生':''
  ].filter(Boolean);
  const canOpen=p.record||p.live||p.pending||p.stats;
  return '<div class="kin-id">'+portrait(p,opt,true)+'<div><h3>'+label(p)+'</h3><p>'+status.join(' · ')+'</p>'+
   (canOpen?'<button class="kin-detail" data-kin-info>'+t('武將情報','武将情報')+' ↗</button>':'')+'</div></div>'+
   (p.stats?'<dl>'+[...t('統武智政魅','統武知政魅')].map((a,i)=>'<div><dt>'+a+'</dt><dd>'+escape(p.stats[i]??'—')+'</dd></div>').join('')+'</dl>':'')+
   (pairs.length?'<h4>'+t('婚姻紀錄','婚姻記録')+'</h4><ul>'+pairs.join('')+'</ul>':'')+
   (side.length?'<h4>'+t('旁系親屬','傍系親族')+'</h4><ul>'+side.join('')+'</ul>':'')+
   '<p class="kin-note">'+(opt.mode==='history'?
    t('史實家譜含未登場人物，妻妾按生前最終名分顯示，部分名分為推定。','史実では未登場の人物を含み、生前の最終的な続柄を表示します。一部は推定です。'):
    t('保留開局前已故配偶的家錄。開局後的婚姻與子女依本局紀錄。','開始前に死別した配偶者の記録を含みます。開始後の婚姻・出生は戦役の記録に従います。'))+
    t('紅線表示婚配，虛線表示收養或撫養。','赤線は婚姻、破線は養子・養育です。')+'</p>';
 }
 function draw(host,index,focus,opt,steps,scale){
  const center=index.people.get(focus),tree=layout(index,focus);
  const jumps=[['up',t('先祖','先祖'),tree.counts.up],['siblings',t('兄弟姊妹','兄弟姉妹'),tree.siblings.size],
   ['mates',t('婚配','婚姻'),center.mates.size],['down',t('子孫','子孫'),tree.counts.down]];
  const button=(cmd,text,disabled=false)=>'<button type="button" data-kin="'+cmd+'"'+(disabled?' disabled':'')+'>'+text+'</button>';
  const tab=(mode,text)=>'<button type="button" data-kin-mode="'+mode+'" aria-pressed="'+(mode===opt.mode)+'"'+
   (mode!==opt.mode&&!opt.canSwitch(center)?' disabled':'')+'>'+text+'</button>';
  host.dataset.l10nNative=loc();
  host.innerHTML='<div class="kin-controls"><div class="kin-modes" role="group" aria-label="'+t('家譜來源','家系図の種類')+'">'+
   tab('campaign',t('本局家譜','戦役家系図'))+tab('history',t('史實家譜','史実家系図'))+'</div>'+button('back','‹ '+t('上一步','戻る'),!steps.length)+
   '<div class="kin-jumps">'+jumps.map(([k,title,count])=>button(k,title+' '+count,!count)).join('')+'</div>'+
   '<div class="kin-zoom">'+button('minus','−')+button('home',t('居中','中央'))+button('plus','＋')+'</div></div>'+
   branchNav(tree,center)+siblingNav(tree)+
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
  for(const g of tree.groups)if(g.head.caption){g.head.x+=tree.origin.x;g.head.y+=tree.origin.y;}
  const strokes=tree.links.map(({from:a,to:b,ties})=>{
   const mid=(a.y+b.y)/2-(a===tree.origin&&b.row<0?tree.parentGap/2:0);
   const along=a.y===b.y;
   const path=along&&tree.siblingGroups.length&&b.group==='mates'?
    'M'+a.x+' '+a.y+'v78H'+b.x+'V'+b.y:along?'M'+a.x+' '+a.y+'H'+b.x:'M'+a.x+' '+a.y+'V'+mid+'H'+b.x+'V'+b.y;
   const kind=along||b.parentBranch&&b.group==='mates'?b.group:ties.some(e=>e.kind==='a'||e.kind==='f')?'adopt':'line';
   return '<path class="kin-'+kind+'" d="'+path+'"/>';
  });
  const bands=tree.groups.filter(g=>g.children.length).map((g,i)=>{
   const x=tree.origin.x+g.x;
   return '<rect class="kin-band kin-band-'+(i%2)+'" x="'+(x-g.width/2-7)+'" y="'+(tree.origin.y+95)+
    '" width="'+(g.width+14)+'" height="296" rx="10"/>';
  });
  const captions=tree.groups.filter(g=>g.head.caption);
  const labels=[];
  const mothers=tree.siblingGroups.map(g=>{
   const {mother,children}=g;
   const first=children[0].x,last=children.at(-1).x,x=(first+last)/2,y=tree.origin.y;
   const joinY=y-80;
   // Keep the father's other branches above the parents' joint fork.
   const bar=tree.parentGap?y-(g.own?165:192):joinY;
   g.head={x,y:g.own?joinY:y-122};
   const stems=g.parents.map(p=>'M'+p.x+' '+p.y+'V'+bar+'H'+x).join('');
   const fork='M'+x+' '+(stems?bar:g.head.y)+'V'+joinY+'M'+first+' '+joinY+'H'+last+
    children.map(n=>'M'+n.x+' '+joinY+'V'+(y-55)).join('');
   strokes.push('<path class="kin-siblings" d="'+stems+fork+'"/>');
   if(g.own)return '';
   if(!g.parents.length){
    // A sibling-only record has no parent to attach to. Preserve the
    // horizontal relationship without inventing a common mother.
    const edge=last<tree.origin.x?last:first;
    strokes.push('<path class="kin-siblings" d="M'+tree.origin.x+' '+y+'H'+edge+'"/>');
   }
   labels.push(g);
   const tag=mother?'button':'span';
   return '<'+tag+' class="kin-sib-mother"'+(mother?' type="button" data-kin-mother="'+escape(mother.key)+'"':'')+'>'+
    (mother?portrait(mother,opt)+'<span><small>'+t('生母','実母')+'</small><strong>'+label(mother)+'</strong></span>':
     t('生母未載','実母不詳'))+'</'+tag+'>';
  });
  canvas.innerHTML='<svg width="'+w+'" height="'+h+'" aria-hidden="true">'+bands.join('')+strokes.join('')+'</svg>'+
   mothers.join('')+
   captions.map(g=>'<span class="kin-caption">'+branchLabel(g,center)+'</span>').join('')+
   positions.map(n=>{
    const p=index.people.get(n.id);
    const tags=opt.mode==='campaign'||n.parentBranch||n.group==='mates'?[]:[...new Set(n.ties.map(e=>source(e.source)))];
    const relation=(tags.length?tags.join('·')+' ':'')+role(n,p,center);
    const description=parentDescription(index,center,n,p);
    return '<button type="button" data-person-key="'+escape(n.id)+'" data-kin-group="'+n.group+'"'+
     (description?' aria-description="'+description+'"':'')+
     (n.id===focus?' aria-current="true"':'')+'>'+portrait(p,opt)+'<strong>'+label(p)+'</strong>'+
     (relation?'<small>'+relation+'</small>':'')+'</button>';
   }).join('')+
   (positions.length===1?'<p class="kin-empty">'+t('尚無可考的直系、手足或婚姻紀錄。','直系・兄弟姉妹・婚姻の記録はありません。')+'</p>':'');
  canvas.querySelectorAll('.kin-caption').forEach((el,i)=>{
   const {x,y}=captions[i].head;
   el.style.left=x+'px';el.style.top=y+'px';
  });
  canvas.querySelectorAll('.kin-sib-mother').forEach((el,i)=>{
   const {x,y}=labels[i].head;
   el.style.left=x+'px';el.style.top=y+'px';
  });
  const cards=canvas.querySelectorAll('button[data-person-key]');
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
  // Fit compact family groups on first display without shrinking large clans to illegibility.
  if(scale.value==null){
   const compact=root.innerWidth<640;
   const span=tree.groups.reduce((sum,g)=>sum+g.width+26,0);
   const preferred=compact ? .82 : .88;
   const fit=span?Math.min((paper.clientWidth-8)/span,(paper.clientHeight-6)/464):preferred;
   scale.value=Math.max(.74,Math.min(preferred,fit));
  }
  const resize=()=>{
   canvas.style.transform='scale('+scale.value+')';
   sheet.style.width=Math.ceil(w*scale.value)+'px';sheet.style.height=Math.ceil(h*scale.value)+'px';
   host.querySelector('[data-kin=minus]').disabled=scale.value<=.4;
   host.querySelector('[data-kin=plus]').disabled=scale.value>=1.6;
   // Include both direct parents and children when the viewport fits three generations.
   const fitParents=center.up.size&&paper.clientHeight>=(154+tree.parentGap+320+132)*scale.value;
   const offset=fitParents?(320-154-tree.parentGap)/2:160;
   if(tree.siblingGroups.length&&!tree.groups.length&&!center.mates.size){
    const left=tree.siblingGroups[0].children[0].x,right=tree.siblingGroups.at(-1).children.at(-1).x;
    const limit=Math.max(0,paper.clientWidth/(2*scale.value)-114);
    const own=tree.siblingGroups.find(g=>g.own);
    const middle=(right-left+120)*scale.value<=paper.clientWidth?(left+right)/2:own.head.x;
    const shift=Math.max(-limit,Math.min(limit,middle-tree.origin.x));
    jump({x:tree.origin.x+shift,y:tree.origin.y},-Math.round((154+tree.parentGap)*scale.value/2));
   }else jump(tree.origin,tree.groups.length?Math.round(scale.value*offset):!minY&&maxY?64:minY&&!maxY?-64:0);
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
   if(b.dataset.kinBranch!=null){
    jump(tree.groups[Number(b.dataset.kinBranch)].head,0);
   }else if(b.dataset.kinSiblings!=null){
    jump(tree.siblingGroups[Number(b.dataset.kinSiblings)].head,Math.round(62*scale.value));
   }else if(b.dataset.kinMode){
    if(b.dataset.kinMode!==opt.mode)opt.switchTo(b.dataset.kinMode);
   }else if(b.dataset.kinMother){
    steps.push(focus);opt.render(b.dataset.kinMother);
   }else if(b.dataset.personKey){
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
  const steps=[],scale={value:null};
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
    title.textContent=displayName(p)+' · '+t('家譜','家系図');
    title.dataset.l10nNative=loc();
    draw(host,index,id,opt,steps,scale);
    dialog.scrollTop=0;
    host.querySelector('[aria-current]')?.focus({preventScroll:true});
   };
   dialog.querySelector('#dialog-language').addEventListener('change',()=>queueMicrotask(()=>{
    if(fresh()&&index){opt.render(focus);root.GameI18n.apply();}
   }));
   // Switching preserves the current person. A person who exists on one side
   // only cannot be used to introduce new vertices into the other graph.
   opt.canSwitch=p=>opt.mode==='history'?
    !!(!preview&&view.game&&p.slot!=null&&own(view.game.officers,p.slot)?.person_id===p.key):
    !!p.record;
   let ticket=0;
   opt.switchTo=mode=>{
    const serial=++ticket;
    host.textContent=t('查閱家譜中…','家系図を読み込んでいます…');
    index=null;
    load(view,preview,opt.request,mode).then(g=>{
     if(!fresh()||serial!==ticket)return;
     if(preview&&opt.opening)g.person(key,opt.opening);
     if(!g.people.has(focus))throw Error('Unknown officer');
     if(mode!==opt.mode)steps.length=0;
     index=g;opt.mode=mode;opt.render(focus);
    }).catch(error=>{
     if(!fresh()||serial!==ticket)return;
     console.error(error);
     host.innerHTML='<p>'+t('家譜讀取失敗。','家系図を読み込めません。')+' <button>'+t('重試','再試行')+'</button></p>';
     host.querySelector('button').onclick=()=>opt.switchTo(mode);
    });
   };
   opt.switchTo(opt.mode);
  }
  show();
 }
 const api={graph,layout,load,open};
 if(typeof module==='object'&&module.exports)module.exports={...api,role};
 root.GameLineage=api;
})(globalThis);
