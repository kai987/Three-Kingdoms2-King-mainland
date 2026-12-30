// The atlas host supplies the camera, palettes, marker collision and canvas.
const cache=new Map(),pending=new Set(),queue=new Set();
const xinKey='historical_canal_xin', rows=new Map();
const kindNames={city:'城池',port:'港口',road:'道路',cross:'过水点',ferry:'津渡',canal:'运河',voyage:'航程',river:'水系'};
const defaults={city:'城池',port:'港口津渡',road:'城际道路',access:'接港道路',cross:'过水点',pass:'山口候选',river:'内河航线',sea:'沿海航线',explore:'探索航线',canal:'运河工程',grid:'分幅边界',old:'原线对照'};
let study,connectivity,d,epoch,date,open,selection,roads,ports,lanes,activeCross,needed=[],loaded=0;
export let xin;
const palette={'褒斜道':'#83341e','傥骆道':'#075460','子午道':'#633784'};
const month=pair=>pair[0]*100+pair[1];
const stamp=t=>Math.floor(t/100)+' 年 '+t%100+' 月';
const label=k=>epoch.active[k]?.label||d.towns[k]?.name||k;
const esc=v=>String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const optionsFor=pairs=>pairs.map(([v,n])=>`<option value="${esc(v)}">${esc(n)}</option>`).join('');
const link=(id,n)=>`<button data-pick="${esc(id)}">${esc(n)}</button>`;
const src=(url,title)=>/^https?:\/\//.test(url)?`<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(title)} ↗</a> `:'';
const datesOK=v=>(!v.event||open.has(v.event))&&(!v.dates||v.dates.some(k=>open.has(k)));
const title=r=>(r.valley?r.valley+' · ':'')+label(r.src)+' — '+(r.pier?d.ports[r.dst].label:label(r.dst));
const bounds=(x,y,w,h)=>[[x,y],[x+w,y+h]];
const visibleBox=([x,y,w,h])=>Math.abs(x+w/2-center[0])<(W/z+w)/2&&Math.abs(y+h/2-center[1])<(H/z+h)/2;
export const wet=(r,i)=>r.water[i]===1||r.water[i]===2&&xin;
async function obtain(key){
 const [x,y,w,h]=key==='overview'?(d.world426?[0,0,1872,1800]:[312,0,1248,1200]):d.tiles[key].bounds;
 const scale=key==='overview'?1:8,n=w*h*scale*scale;
 const sheet=d.world426&&key==='overview'?'world':key;
 const [raw,added]=await Promise.all([binary(sheet+'.bin'),
  !study&&d.changedSheets?.includes(sheet)?binary('added-'+sheet+'.bin'):null]);
 if(added&&added.byteLength!==Math.ceil(n/8))throw Error('added-'+key);
 if(raw.byteLength!==n*9)throw Error(key);
 const r={k:key,added:added&&new Uint8Array(added),national:true,x,y,w,h,scale,width:w*scale,height:h*scale,heightM:new Int16Array(raw,0,n),
  slope:new Uint16Array(raw,2*n,n),relief:new Uint16Array(raw,4*n,n),form:new Uint8Array(raw,6*n,n),
  shade:new Uint8Array(raw,7*n,n),water:new Uint8Array(raw,8*n,n)};
 cache.set(key,r);
}
function pump(){
 while(pending.size<2&&queue.size){
  const k=queue.values().next().value;queue.delete(k);
  if(!needed.includes(k)||pending.has(k)||cache.has(k))continue;
  pending.add(k);
  obtain(k).catch(()=>{$('readout').textContent=k+' 图幅读取失败，请刷新'}).finally(()=>{
   pending.delete(k);pump();schedule();
  });
 }
}
function terrain(){
 const list=Object.keys(d.tiles).filter(k=>visibleBox(d.tiles[k].bounds));
 needed=(z>2||W<500&&z>=1.3)?list.sort((a,b)=>distance(a)-distance(b)).slice(0,4):[];
 function distance(k){
  const [x,y,w,h]=d.tiles[k].bounds;
  return Math.hypot(x+w/2-center[0],y+h/2-center[1]);
 }
 for(const k of cache.keys())if(k!=='overview'&&!needed.includes(k))cache.delete(k);
 loaded=0;
 for(const k of ['overview',...needed]){
  const r=cache.get(k);
  if(!r){queue.add(k);continue}
  g.drawImage(paint(r),r.x,r.y,r.w,r.h);
  if(k!=='overview')loaded++;
 }
 pump();
 if(layers.grid)for(const k of list){
  const [x,y,w,h]=d.tiles[k].bounds;
  g.strokeStyle='#26443892';g.lineWidth=1/z;g.setLineDash([4/z,5/z]);g.strokeRect(x,y,w,h);g.setLineDash([]);
  g.fillStyle='#123a33';g.font=`600 ${12/z}px system-ui`;g.fillText(k,x+6/z,y+17/z);
 }
 const tier=needed.length?loaded===needed.length?'精查格网':'加载图幅 '+loaded+'/'+needed.length:'全图概览';
 const key=base+tier+layers.delta;
 if(!study&&$('guide').dataset.key!==key){
  $('guide').dataset.key=key;
  const legend=base==='form'?forms.slice(1).map((n,i)=>`<i style="background:#${palettes.form[i+1]}"></i>${n}`).join(''):
   `<b style="background:linear-gradient(90deg,${palettes[base].map(c=>'#'+c)})"></b>${stops[base].join('　')} ${base==='grade'?'°':'m'}`;
  $('guide').innerHTML=`<strong>${tier}</strong>　城 ●　港 ◆　津 ■　${layers.delta?'<b style="background:#77d6cd;width:16px;height:9px;display:inline-block"></b> 新增水面　':''}<em style="color:#91411d">陆路</em><em style="color:#00617c">航线</em><br>${legend}`;
 }
}
export function render(){
 terrain();
 if(study)return study.render();
 const selected=rows.get(selection),thin=z<1.5;
 if(layers.canal)for(const t of d.joins){
  if(!open.has(t.event)||!datesOK(d.paths[t.host]))continue;
  if(t.proposed)line(t.p,'#793f76',2.4,[3,4]);
  if(z>2)pin(t.p[0],t.event,'diamond','#723872',z>12?(t.proposed?'拟接渠':'拟转运'):'');
 }
 function pin(point,id,shape,color,name=''){
  pins.push([point,id,shape,color,name,selection===id]);
 }
 for(const [k,c] of Object.entries(d.canals)){
  if(!layers.canal||date<month(c.start))continue;
  for(const edge of c.edges){
   const p=d.paths[edge].p;
   if(!open.has(k))line(p,'#8c381b',2.4,[5,4]);
   else if(c.course.length)line(p,'#297994',Math.max(2,.68*z));
  }
 }
 if(layers.seaOld)for(const p of Object.values(d.seaSurvey.previous))line(p,'#ffbc80',1.4,[3,4]);
 for(const [k,l] of lanes){
  if(!layers[l.kind]||l.kind==='canal'&&!layers.canal)continue;
  const sea=l.kind==='sea',explore=l.kind==='explore';
  line(l.p,explore?'#ffedb871':sea?'#b1e5eb':'#043d5a',explore?.9:thin?1:1.75,explore?[2,6]:sea?[6,4]:[]);
 }
 for(const r of roads){
  if(!(r.pier?layers.access:layers.road))continue;
  line(r.p,r.pier?'#955123':'#754127',thin?.9:2);
  if(r.pier)line(r.pier,'#673719',2);
  if(layers.pass&&r.pass)pin(r.pass,'r'+r.num,'diamond','#573e61','山口候选');
 }
 for(const [k,v] of activeCross){
  if(!layers.cross||z<1.7&&k!==selection)continue;
  if(v.track&&(v.ends||!d.survey)){
   line(v.track,'#fff0bb',3);
   line(v.track,'#87401e',1.6,[4,4]);
   if(z>10){
    for(const p of v.ends||v.p)pin(p,k,'square','#853c1c');
   }else pin(v.at,k,'square','#853c1c');
   continue;
  }
  if(v.p.length===2)line(v.track||v.p,'#f9db97',2.3);
  pin(v.at,k,'square','#a44a28',z>28?v.kind:'');
 }
 for(const s of Object.values(d.studies))if(s.ends&&layers.port&&s.id!==selection){
  for(const l of s.links)line(l.points,'#87471b',2);
  line(s.track424||s.ends,'#fff2ba',2,[4,3]);pin(s.ends[0],s.id,'square','#872917',s.name);
 }
 if(layers.old){
  if(selected?.type==='river'&&selected.obj.p)line(selected.obj.p,'#822861',2,[4,3]);
  for(const [k,c] of Object.entries(epoch.active)){
   const old=d.towns[k].old;
   if(String(c.xy)!==String(old)){line([old,c.xy],'#822861',1.6,[3,3]);pin(old,k,'square','#822861','原'+label(k))}
  }
  for(const [k,v] of ports)if(String(v.old)!==String(v.position)||v.priorBank){
   const prior=v.priorBank||v.old,now=v.bank||v.position;
   if(String(prior)!==String(now)){line([prior,now],'#822861',1.5,[2,3]);pin(prior,k,'square','#822861','原港')}
  }
  for(const v of Object.values(d.paths))if(v.old)line(v.old,'#822861',1.5,[4,3]);
 }
 for(const [k,v] of ports)if(layers.port&&selection!==k)
  pin(v.bank||v.position,k,'diamond',v.modes.some(m=>m==='sea'||m==='explore')?'#164584':'#016471',z>5?v.label:'');
 for(const [k,c] of Object.entries(epoch.active))if(layers.city&&selection!==k)
  pin(c.xy,k,'circle','#163c34',c.label);
 if(thin&&layers.city)for(const k of ['liaodong','dunhuang','nanhai','jiangxia','henan','shujun','wujun','jincheng','yan','jiaozhi'])
  if(epoch.active[k])pins.push([epoch.active[k].xy,k,'circle','#163c34',label(k),true]);
 if(selection==='qinling'){
  for(const r of selected.obj){
   const color=palette[r.valley];
   line(r.p,'#ffefc8',6);line(r.p,color,3.4);
   pin(r.controls[Math.floor(r.controls.length/2)][1],'r'+r.num,'diamond',color,r.valley);
  }
 }else if(selected&&selected.type!=='coast'){
  if(selected.obj.controls)for(const [name,p]of selected.obj.controls)pin(p,selection,'diamond','#573e61',name);
  for(const p of selected.lines){
   if(!p.length)continue;
   line(p,'#582c20',5);line(p,'#ffcc53',3,selected.preview?[5,5]:[]);
  }
  for(const [i,p]of selected.dots.entries()){
   const name=selected.type==='ferry'?selected.obj.name+(i?' · 乙岸':' · 甲岸'):selected.name;
   pin(p,selection,selected.type==='port'?'diamond':selected.type==='ferry'?'square':'circle','#9f3020',name);
  }
 }
}
function catalog(){
 rows.clear();
 open=new Set(Object.keys(d.canals).filter(k=>date>=month(d.canals[k].opens)));
 xin=open.has(xinKey);
 const enter=(id,type,name,obj,lines=[],dots=[],extra='',preview=false)=>rows.set(id,{id,type,name,obj,lines,dots,preview,query:[name,extra,id].join(' ').toLowerCase()});
 for(const [k,c] of Object.entries(epoch.active))enter(k,'city',c.label,c,[],[c.xy],[c.seat,d.towns[k].name,d.towns[k].traditional,c.tile].join(' '));
 roads=epoch.roads.map(i=>d.roads[i]).filter(r=>!r.pier||datesOK(d.ports[r.dst]));
 const byPort=new Map(roads.filter(r=>r.pier).map(r=>[r.dst,r]));
 ports=Object.entries(d.ports).filter(([,v])=>epoch.active[v.id]&&datesOK(v));
 for(const [k,v] of ports){
  const access=v.bank&&byPort.get(k);
  enter(k,'port',v.label,v,access?[access.p,access.pier]:[],[v.bank||v.position],v.tile);
 }
 lanes=Object.entries(d.paths).filter(([,v])=>datesOK(v));
 connectivity=new Map();
 for(const proposals of [false,true]){
  const graph=new Map();
  function join([a,b]){
   if(!graph.has(a))graph.set(a,new Set());
   if(!graph.has(b))graph.set(b,new Set());
   graph.get(a).add(b);graph.get(b).add(a);
  }
  for(const [,v] of lanes)if(v.kind!=='explore')join(v.nodes);
  for(const t of d.joins)if(open.has(t.event)&&datesOK(d.paths[t.host])&&(proposals||!t.proposed))
   join([d.paths[t.edge].nodes[0],d.paths[t.host].nodes[0]]);
  const reach=new Set([d.ports['bohai@992,184'].node]);
  for(const key of reach)for(const j of graph.get(key)||[])reach.add(j);
  for(const n of reach)if(!connectivity.has(n))connectivity.set(n,proposals?'依赖拟接渠，不能确认直航。':'可接常规海路 · 按勘察线及拟转运点计算。');
 }
 activeCross=[];
 if(d.valleys){
  const three=d.valleys.map(i=>d.roads[i]);
  enter('qinling','road','汉中至长安 · 秦岭三道',three,three.map(v=>v.p),[],'京兆 秦岭 古道');
  enter('hun','river',d.hun.name,d.hun,[d.hun.p]);
 }
 for(const [key,c]of Object.entries(d.channels||{})){
  enter('bank-'+key,'river',c.name+' · 通航河宽',{...c,key},c.parts.map(t=>t.p),[],'扩宽 '+(c.multiplier??3)+' 倍');
 }
 for(const [k,v] of Object.entries(d.seaSurvey?.areas||{}))
  enter('coast-'+k,'coast',v.name+' · 沿海航线',v,v.keys.map(key=>d.paths[key].p));
 const crossings=new Map();
 for(const r of roads){
  enter('r'+r.num,'road',title(r),r,r.pier?[r.p,r.pier]:[r.p],[],r.id+(r.valley?' 长安 '+r.controls.map(c=>c[0]).join(' '):''));
  r.cross.forEach((c,j)=>{
   if(!datesOK(c))return;
   if(c.ford){
    if(!crossings.has(c.ford))crossings.set(c.ford,[]);
    crossings.get(c.ford).push(r);
    return;
   }
   const id='c'+r.num+'-'+j,at=c.p[0].map((n,i)=>(n+c.p.at(-1)[i])/2);
   activeCross.push([id,{...c,at}]);
   enter(id,'cross',title(r)+' · '+c.kind,{...c,r},[r.p],[at],d.reviews[c.review]?.name||'');
  });
 }
 for(const [id,members]of crossings){
  const f=d.fords[id],at=f.track[Math.floor(f.track.length/2)];
  activeCross.push([id,{...f,at}]);
  const name=f.name+' · '+title(members[0]);
  enter(id,'ferry',name,{...f,roads:members},[f.track],f.ends,'津渡 '+members.map(title).join(' '));
 }
 for(const v of d.voyages){
  if(!v.stops.every(k=>rows.has(k))||!v.parts.every(([k])=>datesOK(d.paths[k])))continue;
  enter('v'+v.id,'voyage',label(v.from)+' — '+label(v.to)+' · '+({river:'内河',sea:'海路',explore:'探索',canal:'运河'})[v.group],v,v.parts.map(([k])=>d.paths[k].p));
 }
 for(const s of Object.values(d.studies))if(s.ends)enter(s.id,'ferry',s.name,s,[s.track424||s.ends,...s.links.map(l=>l.points)],s.ends);
 for(const [k,c] of Object.entries(d.canals))enter(k,'canal',c.name,c,c.edges.map(edge=>d.paths[edge].p),[],c.route,!open.has(k));
 for(const v of d.strokes){
  const river=v.name||d.rivers[v.river]?.name_tc||({Yalong:'雅砻江',Jinsha:'金沙江',Yangtze:'长江',liao:'辽河',yongding:'永定河',zhang:'漳水',hutuo:'滹沱河',fuyang:'滏阳河',ziya:'子牙河',daqing:'大清河',si:'泗水',yi_shu:'沂沭水系',hai:'海河'})[v.river]||v.key;
  const p=v.aligned?[v.aligned]:(v.replacement?[d.paths[v.replacement].p]:[v.p]);
  enter('h'+v.index,'river',river+' · '+(v.index+1),v,p,[],river.replace('黃','黄').replace('長','长').replace('漢','汉')+' '+v.key);
 }
 const pearl=d.paths['737,796:796,824'];
 enter('pearl','river','珠江口 · 番禺古海湾',{key:'珠江口',refs:['GZ']},[pearl.p],[],'南海');
 $('summary').textContent=`${Object.keys(epoch.active).length} 城 · ${ports.length} 港 · ${roads.length} 路 · ${open.size} 项通航`;
 $('work-state').textContent=stamp(date);
 $('work').value=date;
 $('epoch').value=epoch.date;
 $('when').textContent=stamp(date);
 if(!rows.has(selection))selection=null;
 list();details();schedule();
}

function list(){
 const q=$('search').value.trim().toLowerCase(),t=$('type').value;
 const pairs=[];
 for(const [k,v] of rows)if((!t||t===v.type)&&v.query.includes(q))pairs.push([k,kindNames[v.type]+' · '+v.name]);
 $('item').innerHTML=optionsFor(pairs.length?pairs:[['','本期开局没有匹配项']]);
 if(pairs.some(([k])=>k===selection))$('item').value=selection;
 $('locate').disabled=!pairs.length;
}
function details(){
 const chosen=rows.get(selection);
 if(!chosen){
  $('record').innerHTML=`<h2>全国城港路网</h2><p>跨 30 个开局共 ${Object.keys(d.towns).length} 城，分布在 ${Object.values(d.tiles).filter(t=>t.towns.length).length} 幅。切换剧本查看当时启用的城池，切换工程月份可单独比较运河。点选图标或检索对象查看线路和证据。</p>
   <p>海港为蓝色菱形，内河港为青色菱形。${d.channels?'勾选「扩宽对照」以浅青色查看新增水面。通航河流水面渐宽至下游，贴城处局部收岸。':''}当前有 ${activeCross.filter(([,v])=>v.track).length} 处选定津口，另有延津、白马津、仓亭津。编号津口是规划选址。</p>
   <h3>重点复核</h3>${link('pearl','珠江出海')}${link('hanzhong','汉中')}${link('jiangxia','江夏')}${link(xinKey,'新河')}${link('baima','白马津')}${link('jincheng','金城')}`;
  return;
 }
 const {type,name,obj:v,id}=chosen;
 let html=`<div class="rowTitle">${kindNames[type]}　/　${esc(epoch.title)}</div><h2>${esc(name)}</h2>`;
 const para=t=>{if(t)html+='<p>'+esc(t)+'</p>'};
 const sources=urls=>{html+=[...new Set(urls||[])].map((u,i)=>src(u,'资料 '+(i+1))).join('')};
 const cite=s=>{
  if(!s)return;
  if(s.evidence)para('史据 '+s.evidence+'　定位 '+s.location);
  para(s.reason);para(s.caveat);
  for(const ref of s.refs||[]){
   const q=d.sources[ref];
   if(q){html+=src(q.url,q.title);para(q.note)}
  }
 };
 const related=items=>{if(items.length)html+='<div>'+items.join('')+'</div>'};
 if(id==='qinling'){
  para('西、中、东三路。点选其中一条查看谷口、里程、高程和依据。');
  for(const key of ['褒斜道','傥骆道','子午道']){
   const r=v.find(t=>t.valley===key);
   html+='<p><i style="display:inline-block;width:20px;height:4px;vertical-align:middle;background:'+palette[key]+'"></i> '+link('r'+r.num,key)+' '+r.km+' km · 最高 '+r.peak+' m</p>';
   para(r.controls.map(c=>c[0]).join(' → '));
  }
 }else if(type==='coast'){
  para('这里有 '+v.keys.length+' 段海线，其中 '+v.shared+' 段由多条航程共用。');
  para('浅青虚线为现航线。勾选「旧海线」查看橙色旧线，选择航程可高亮全程。');
  related(d.voyages.filter(t=>rows.has('v'+t.id)&&t.parts.some(([k])=>v.keys.includes(k))).map(t=>link('v'+t.id,label(t.from)+' — '+label(t.to))));
 }else if(type==='ferry'&&v.track){
  para('两岸共用 · 本期 '+v.roads.length+' 条道路');
  for(const [i,p]of v.ends.entries())para((i?'乙岸　':'甲岸　')+coord(p));
  related(v.roads.map(r=>link('r'+r.num,title(r))));
  cite(v);
 }else if(type==='ferry'&&v.track424){
  for(const [i,p]of v.ends.entries())para((i?'乙岸　':'甲岸　')+coord(p)+' · 接路 '+v.links[i].km+' km');
  para(v.action);cite(v);
 }else if(type==='city'){
  const c=d.towns[id];
  para(v.tile+'　'+v.seat+'　'+v.height+' m');
  para('接道点　'+coord(v.xy));
  para('史地参照　'+v.ref.map(n=>Number(n).toFixed(4)+'°').join(' / '));
  para('原图　'+coord(c.old)+'　·　'+c.place);
  para(c.note||'沿用项目治所表，已核对地形与接道，精确城址待考。');
  if(!c.sources.length&&!['hanzhong','xicheng'].includes(id))para('来源为项目 3.17 地名表，缺独立城址引文。');
  if(c.attestation){
   const ref=c.attestation;
   html+=src(ref.url,ref.title+' · '+ref.name);
   para(ref.note);
  }
  sources(c.sources.filter(url=>url!==c.attestation?.url));
  if(['hanzhong','xicheng'].includes(id))cite(d.studies[id]);
  const changes=[];
  let old='';
  for(const e of d.epochs){
   const t=e.active[id],key=t?t.seat+' '+t.label:'未启用';
   if(key!==old){changes.push(stamp(e.date)+'　'+key);old=key}
  }
  if(changes.length>1)para('开局对照　'+changes.join(' · '));
  related(ports.filter(([,p])=>p.id===id).map(([k,p])=>link(k,p.label)));
  related(roads.filter(r=>!r.pier&&[r.src,r.dst].includes(id)).map(r=>link('r'+r.num,(r.valley?r.valley+' · ':'')+'至'+label(id===r.src?r.dst:r.src))));
 }else if(type==='port'){
  para(v.tile+'　'+(v.bank?'陆侧港址　':'')+coord(v.bank||v.position));
  if(v.bank)para('靠船点　'+coord(v.position));
  if(v.dates)related(v.dates.map(k=>link(k,d.canals[k].name)));
  if(v.priorBank)para('扩宽前港址　'+coord(v.priorBank));
  para('原泊位　'+coord(v.old));
  const route=roads.find(r=>r.dst===id);
  related([link(v.id,label(v.id)),...(route?[link('r'+route.num,'接港路 '+route.km+' km')]:[])]);
  if(!v.study&&!v.reason)para('按登记泊位及水陆格网校核，码头位置为推定。');
  cite(v);cite(d.studies[v.study]);
  const direct=lanes.filter(([,l])=>l.kind!=='explore'&&l.nodes.includes(v.node));
  const status=connectivity.get(v.node);
  para(status||(direct.length?'本区可通航，未与渤海主网直接连通。':'本期未通航，需经陆路转运。'));
  para('常规相接航段 '+direct.length+' 条。'+(direct.some(([,l])=>l.coastal)?'已补入沿海支线。':''));
  related([...rows.values()].filter(r=>r.type==='voyage'&&r.obj.stops.includes(id)).map(r=>link(r.id,r.name)));
 }else if(type==='road'){
  para(`${v.km} km　平均坡度 ${v.mean}°　最高 ${v.peak} m`);
  const min=Math.min(...v.profile),span=Math.max(...v.profile)-min||1;
  html+=`<svg viewBox="0 0 284 55" role="img" aria-label="沿线现代高程"><path fill="#b7cda8" stroke="#457356" d="M0 54 ${v.profile.map((h,i)=>'L'+i*4+' '+(51-47*(h-min)/span)).join(' ')} L284 54Z"/></svg>`;
  if(v.valley){
   related([link('qinling','对照秦岭三道')]);
   para(v.controls.map(c=>c[0]).join(' → '));cite(v);
  }else if(v.method==='4.24')para('按新岸线、坡度与共用津头重接。过水方式为规划推定。');
  else para(v.method==='DEM'?'现代高程、坡度与过水成本推算，优先共用通道。线位及渡法待考。':'沿用 '+v.method+' 勘察线。');
  related([link(v.src,label(v.src)),link(v.dst,v.pier?d.ports[v.dst].label:label(v.dst))]);
  const parents=Object.keys(epoch.routes).filter(k=>epoch.routes[k].some((t,i,arr)=>
   (t===v.src&&arr[i+1]===v.dst)||(t===v.dst&&arr[i+1]===v.src)));
  if(!v.valley&&!v.pier&&!parents.some(k=>d.catalog[k].history?.basis))para('该段缺单独道路史证，按剧本连接和地形推定。');
  for(const key of v.valley?[]:parents){
   const rec=d.catalog[key].history;
   if(epoch.routes[key].length>2)para(epoch.routes[key].map(label).join(' → '));
   para(rec?.basis);sources([rec?.source,...(rec?.sources||[])].filter(t=>typeof t==='string'));
  }
  related(v.cross.flatMap((c,i)=>datesOK(c)?[link(c.ford||'c'+v.num+'-'+i,c.ford?d.fords[c.ford].name:c.kind)]:[]));
 }else if(type==='cross'){
  para(v.kind+'　'+coord(v.p[0]));
  if(v.review)cite(d.reviews[v.review]);
  else para('按道路与水面交叠定位。图面河宽经过夸张，无法据此确定古桥长度或渡口年代。');
  related([link('r'+v.r.num,title(v.r))]);
 }else if(type==='voyage'){
  para(v.parts.length+' 段　'+(v.group==='explore'?'探索线单列，不计入常规海路。':'按共同节点衔接。'));
  related(v.stops.map(k=>link(k,d.ports[k].label)));
  const h=d.catalog[v.id]?.history;
  para(h?.basis);sources(h?.sources);
  for(const [k] of v.parts){
   const edge=d.paths[k],r=d.rivers[edge.river];
   if(r){para(r.name_tc);sources(r.sources)}
   if(edge.event)related([link(edge.event,d.canals[edge.event].name)]);
  }
 }else if(type==='canal'){
  para((open.has(id)?'已通航':date<month(v.start)?'未动工 · 虚线预览':'施工中 · 未通航')+'　'+stamp(date));
  para('开工 '+stamp(month(v.start))+'　通航 '+stamp(month(v.opens)));
  para(v.history[0]);para('工程月份按游戏事件推算。切换下列节点只改变工程状态，保留当前剧本城池。');
  html+=`<button data-date="${month(v.start)}">开工时</button><button data-date="${month(v.opens)}">通航时</button>`;
  related(v.stops.filter(k=>rows.has(k)).map(k=>link(k,d.ports[k].label)));
  for(const t of d.joins.filter(t=>t.event===id)){
   para((t.proposed?'紫色虚线为拟接渠，待证，未计入直航。':'与既有水道相交，拟作转运点。')+' '+coord(t.p[0]));
  }
  sources(v.refs);
 }else if(type==='river'){
  if(v.parts){
   para(v.profile?'河面全宽 · 图上单位 · 连续渐宽':'相对图宽 · 扩宽前 → 扩宽后');
   for(const [i,t] of v.parts.entries())para((v.profile?['上游','中游','下游'][i]:['前段','中段','后段'][i])+'　'+t.base+' → '+t.width+'　×'+(v.multiplier??3));
   para('沿 4.22 水系与浑河展开，保留原有航槽。城址附近局部收岸，汇流及河口取水面并集。图宽不代表古代实测米数。');
   html+='<a href="#hydro/'+esc(v.key)+'">查看古水系依据 ↗</a>';
  }else{para(v.key);cite(v)}
  if(v.flag)para(v.flag+' 开启原线对照查看旧线。');
  if(v.study)cite(d.history.find(q=>q.id===v.study));
  if(v.inside)para('原线 '+v.inside+' 个格网内顶点，'+v.dry+' 个偏离新水面。'+(v.aligned?'循新水面重拟中心线，古槽位置待核。':v.replacement?'改用登记水上走廊。':'保留参考线。'));
  sources(d.rivers[v.river]?.sources);
 }else cite(v);
 $('record').innerHTML=html;
}
function chooseRecord(id,zoom=true){
 const row=rows.get(id);if(!row)return;
 selection=id;
 if($('item').querySelector('option[value="'+CSS.escape(id)+'"]'))$('item').value=id;
 else{$('search').value='';$('type').value='';list()}
 if(zoom)fit([...row.dots,...row.lines.flat()],row.type==='city'?52:row.obj.bank||row.obj.track?12:30);
 $('readout').textContent='';details();schedule();
 history.replaceState(null,'','#national/'+epoch.date+'/'+date+'/'+encodeURIComponent(id));
}
export function inspect(x,y){
 if(study)return study.inspect(x,y);
 const hit=hits.slice().reverse().find(([u,v,w,h])=>x>=u&&x<=u+w&&y>=v&&y<=v+h);
 if(hit&&rows.has(hit[4])){chooseRecord(hit[4],false);return}
 const p=world(x,y);
 const r=[...cache.values()].reverse().find(t=>p[0]>=t.x&&p[0]<t.x+t.w&&p[1]>=t.y&&p[1]<t.y+t.h);
 if(!r)return;
 const i=Math.floor((p[1]-r.y)*r.scale)*r.width+Math.floor((p[0]-r.x)*r.scale);
 g.save();g.lineWidth=.68;
 const cut=lanes.some(([,v])=>v.kind==='canal'&&g.isPointInStroke(path(v.p),...p));
 g.restore();
 $('readout').textContent=`${coord(p)}　${r.k==='overview'?'概览':r.k} · ${wet(r,i)||cut?'水面':forms[r.form[i]]} · ${r.heightM[i]} m · ${r.slope[i]/10}° · 高差 ${r.relief[i]} m`;
}
export function home(){
 if(study)return study.home();
 selection=null;
 center=d.world426?[936,900]:[1017,610];
 z=d.world426?Math.min((W-36)/1872,(H-66)/1800):Math.min((W-36)/873,(H-66)/838);
 details();schedule();
 $('tile').value='';history.replaceState(null,'','#national/'+epoch.date+'/'+date);
}
function setTime(t){
 date=+t;catalog();
 if(selection)chooseRecord(selection,false);
 else history.replaceState(null,'','#national/'+epoch.date+'/'+date);
}
export async function startSurvey(){
 document.body.classList.add('national');
 document.querySelector('nav').innerHTML='<button id="home">全国</button><button id="deltaView">D2-2</button><a href="#xinhe">分区详查 ↗</a>';
 document.querySelector('header div').innerHTML='<b id="when"></b><small>MAP 4.21 · GIS</small>';
 document.querySelector('.phase').remove();document.querySelector('[data-base="game"]').remove();
 document.querySelector('aside').innerHTML=`
 <a class="hydro-link" href="#hydro">208 年古水系　进入专项勘察　↗</a>
 <div class="line"><h2>时序勘察</h2><span id="summary"></span></div>
 <div class="line"><select aria-label="剧本开局" id="epoch"></select></div>
 <div class="line"><select aria-label="运河事件" id="work"></select><span id="work-state"></span></div>
 <div class="line"><select aria-label="图幅" id="tile"></select></div>
 <div class="line"><select id="type" aria-label="类别"></select><input id="search" type="search" placeholder="搜城池、港口、河流…" aria-label="检索"></div>
 <div class="line"><select id="item" aria-label="勘察对象"></select><button id="locate">定位</button></div>
 <div id="readout" role="status"></div>
 <details open id="layers"><summary>图层管理 <small>可叠加</small></summary><div id="checks"></div></details>
 <section id="record" aria-live="polite"></section>
 <details id="files"><summary>全国 GIS 数据下载</summary><div id="links"><a download href="national.gpkg">WGS84 线路、坐标、年代与来源 ↓ GPKG</a><a download href="national.json">完整时序索引 ↓ JSON</a><a download href="national.tif">高程、坡度、高差、地貌、晕渲、水陆 ↓ TIFF</a></div></details>
 <details><summary>底图来源与判读</summary><p>以 208 年为水系底本。分幅精查格网约 0.46 公里，全图概览为抽样。现代高程用于推算地形，古河槽、海岸及泊位不等同现代测量值。未定过水方式仅作候选。时序模拟不改变战役。</p>
 <p>${src('https://registry.opendata.aws/terrain-tiles/','Mapzen Terrain Tiles')}${src('https://github.com/tilezen/joerd/blob/master/docs/attribution.md','数据署名')} · Natural Earth</p><p id="notice"></p></details>`;
 const world=new URLSearchParams(location.search).has('world')&&!location.hash.startsWith('#hydro');
 d=await (await fetch(world?'world.json':'national.json')).json();
 if(location.hash.startsWith('#hydro')){
  layers.water=false;
  study=await import('./water.js');
  await obtain('overview');
  W=canvas.clientWidth;H=canvas.clientHeight;
  await study.mount(d,cache);
  ready=true;cameraControls();schedule();
  $('loading').hidden=true;
  window.addEventListener('hashchange',()=>location.reload());
  return;
 }
 if(d.fords){
  document.querySelector('header small').textContent=d.channels?'MAP 4.24 · GIS':'MAP 4.23 · GIS';
  const mouth=Object.values(d.fords).find(f=>f.members.some(([i,j])=>d.roads[i].cross[j].huai));
  $('summary').parentElement.insertAdjacentHTML('afterend','<div id="quick423">'+link('qinling','秦岭三道')+link('xuantu@1205,23','玄菟港')+link('luzon@1134,925','吕宋港')+(mouth?link(mouth.id,'淮口津渡'):'')+'</div>');
  if(d.channels){
   defaults.delta='扩宽对照';
   $('quick423').insertAdjacentHTML('beforeend',link('bank-jiang','长江')+link('bank-yellow','黄河')+link('bank-hun','浑河')+link('baima','白马津'));
  }
  if(d.seaSurvey){
   document.querySelector('header small').textContent='MAP 4.25 · GIS';
   kindNames.coast='沿海航线';
   defaults.seaOld='旧海线';
   $('quick423').insertAdjacentHTML('beforeend',link('coast-bohai','渤海湾')+link('coast-zhemin','浙闽')+link('coast-lingnan','岭南')+link('coast-gulf','北部湾'));
   if(!d.survey)$('links').insertAdjacentHTML('beforeend','<a download href="banks425.geojson">通航河面 · 1 倍与 3 倍 ↓ GeoJSON</a>');
  }
  $('quick423').onclick=e=>{if(e.target.dataset.pick)chooseRecord(e.target.dataset.pick)};
 }
 if(d.world426){
  document.querySelector('header small').textContent='MAP 4.26 · 全域 GIS';
  $('links').innerHTML='<a download href="world.gpkg">全域线路、城港与年代 ↓ GPKG</a><a download href="world.json">全域时序索引 ↓ JSON</a>';
  $('quick423').insertAdjacentHTML('afterbegin',link('shule','疏勒')+link('yamatai','邪马台')+link('madurai','南印度')+link('yediao','叶调'));
  d.notice='全域 48 幅 · 扩展区依据剧本地望与高程推定，港津为规划位置。河宽对照限原全国范围的分幅精查。';
 }
 if(d.survey){
  const {version,ratio}=d.survey;
  document.querySelector('header small').textContent='MAP '+version+(world?' · 全域':' · 全国')+' GIS';
  document.title='建安十三年 · '+(world?'全域':'全国')+'勘察 | Map '+version;
  $('links').insertAdjacentHTML('beforeend','<a download href="banks.geojson">通航河面 · 1 倍与 '+ratio+' 倍 ↓ GeoJSON</a>');
  $('quick423').insertAdjacentHTML('afterend','<p>与实机同步 · 通航河宽 ×'+ratio+' · 上游窄，下游宽</p>');
  if(world)d.notice='全域 48 幅 · 扩展区依据剧本地望与高程推定，港津为规划位置。';
 }
 $('summary').insertAdjacentHTML('afterend',world?'<a href="?#national">返回全国勘察</a>':'<a href="?world=1#national">全域勘察 · 214 城</a>');
 d.roads.forEach((v,i)=>v.num=i);
 const [,opening,work,id]=location.hash.split('/');
 epoch=d.epochs.find(e=>e.date===+opening)||d.epochs.find(e=>e.date===20810);
 date=+work||epoch.date;
 $('notice').textContent=d.notice;
 $('epoch').innerHTML=optionsFor(d.epochs.map(e=>[e.date,e.title]));
 $('tile').innerHTML=optionsFor([['',world?'全域 · 48 幅':'全国 · 22 幅有城地区'],...Object.entries(d.tiles).map(([k,v])=>[k,k+'　'+(v.towns.length?v.towns.slice(0,3).map(t=>d.towns[t].name).join('、')+' · '+v.towns.length+' 城':'过境图幅')])]);
 $('type').innerHTML=optionsFor([['','全部资料'],...Object.entries(kindNames)]);
 function workMenu(){
  const events=new Map([[epoch.date,'工程随开局']]);
  for(const v of Object.values(d.canals))for(const [key,n] of [['start','施工'],['opens','通航']]){
   const t=month(v[key]);events.set(t,[events.get(t),v.name+n].filter(Boolean).join(' / '));
  }
  $('work').innerHTML=optionsFor([...events].sort((a,b)=>a[0]-b[0]));
 }
 workMenu();
 $('epoch').onchange=()=>{epoch=d.epochs.find(e=>e.date===+$('epoch').value);workMenu();setTime(epoch.date);if(selection)chooseRecord(selection)};
 $('work').onchange=()=>setTime($('work').value);
 $('tile').onchange=()=>{const k=$('tile').value;if(!k)return home();selection=null;fit(bounds(...d.tiles[k].bounds));details()};
 $('home').onclick=home;
 $('deltaView').onclick=()=>{$('tile').value='D2-2';$('tile').onchange()};
 $('search').oninput=list;$('type').onchange=()=>{$('search').value='';list()};
 $('item').onchange=()=>chooseRecord($('item').value);
 $('search').onkeydown=e=>{if(e.key==='Enter')chooseRecord($('item').value)};
 $('locate').onclick=()=>{chooseRecord($('item').value);canvas.scrollIntoView({block:'nearest'})};
 $('focus').onclick=()=>selection?chooseRecord(selection):home();
 $('record').onclick=e=>{
  if(e.target.dataset.pick)chooseRecord(e.target.dataset.pick);
  if(e.target.dataset.date)setTime(e.target.dataset.date);
 };
 layers.water=true;
 for(const [k,n] of Object.entries(defaults)){
  const l=document.createElement('label'),box=document.createElement('input');
  box.type='checkbox';box.id='show-'+k;layers[k]=box.checked=!['old','explore','pass','grid','delta','seaOld'].includes(k);
  box.onchange=()=>{layers[k]=box.checked;schedule()};l.append(box,n);$('checks').append(l);
 }
 const buttons=document.querySelectorAll('[data-base]');
 for(const b of buttons)b.onclick=()=>{base=b.dataset.base;for(const q of buttons)q.setAttribute('aria-pressed',b===q);schedule()};
 buttons[0].click();
 await obtain('overview');
 W=canvas.clientWidth;H=canvas.clientHeight;
 ready=true;cameraControls();catalog();
 if(id&&rows.has(decodeURIComponent(id)))chooseRecord(decodeURIComponent(id));else home();
 $('loading').hidden=true;
 window.addEventListener('hashchange',()=>location.reload());
}
