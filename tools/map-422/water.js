// Shares the atlas camera, terrain tile cache and collision-aware labels.
let db,tiles,towns,cache,choice,sea,modern,mode='new',targets=[];
const rows=new Map();
const kinds={river:'河流',canal:'人工渠',lake:'湖泊与洼地',coast:'岸线',variant:'异说'};
const checks={river:'主要河流',minor:'支流小河',lake:'湖泽范围',coast:'海岸线',canal:'人工渠',variant:'异说',width:'相对河宽',anchor:'沿程地望',city:'208 城池',grid:'分幅边界',uncertain:'标出低可信',proxy:'现代参照'};
const toggles={river:true,minor:true,lake:true,canal:true,coast:true,proxy:true,anchor:true,width:true};
const quick={hun:'浑河',zhang:'漳水',hutuo:'滹沱河',yellow:'黄河',jiang:'长江',yunmeng:'云梦泽',delta:'古河口'};
const related=[['qing','zhuo','zhang','hutuo','shared','alt','pinglu','baigou','qinghe','dalu','bohai'],
 ['yellowUp','yellow','ji','juye','delta'],['huai','huaiLake','huaiSea','r124','r158'],
 ['jiang','han','r213','yunmeng','dongting','gan','pengli','yangSea','tai'],['xi','lingnan','nan','r206','r207']];
const eq=([x,y])=>[(x-72)*26,(50-y)*30];
const esc=s=>String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('"','&quot;');
const keyOf=a=>a.kind==='river'&&a.rank<3?'minor':a.kind;
const button=(id,n)=>`<button data-site="${esc(id)}">${esc(n)}</button>`;
const option=(k,v)=>`<option value="${esc(k)}">${esc(v)}</option>`;
function area(polys){
 const p=new Path2D();
 for(const poly of polys)for(const ring of poly){p.moveTo(...eq(ring[0]));for(const pt of ring.slice(1))p.lineTo(...eq(pt));p.closePath()}
 return p;
}
function thirds(points){
 const lengths=points.map(([x,y],i)=>i?Math.hypot(x-points[i-1][0],y-points[i-1][1]):0);
 const unit=lengths.reduce((a,b)=>a+b,0)/3,parts=[[points[0]]];
 let sum=0;
 for(let i=1;i<points.length;i++){
  const [x,y]=points[i-1],[u,v]=points[i];
  while(parts.length<3&&sum+lengths[i]>=unit*parts.length){
   const t=(unit*parts.length-sum)/lengths[i],q=[x+t*(u-x),y+t*(v-y)];
   parts.at(-1).push(q);parts.push([q]);
  }
  parts.at(-1).push(points[i]);sum+=lengths[i];
 }
 return parts;
}
function frame(points){
 const x=points.map(p=>p[0]),y=points.map(p=>p[1]);
 return [Math.min(...x),Math.min(...y),Math.max(...x),Math.max(...y)];
}
function visible([l,t,r,b]){
 return l<center[0]+W/2/z&&r>center[0]-W/2/z&&t<center[1]+H/2/z&&b>center[1]-H/2/z;
}
export function render(){
 targets=[];
 const old=mode==='old',arch=mode!=='new';
 if(toggles.coast){
  const water=old?modern:sea;
  g.fillStyle='#93c7ce';g.fill(water,'evenodd');
  line(water,'#52767b',1);
  if(mode==='both')line(modern,'#944a28aa',1.2,[4,4]);
 }
 if(!old)for(const a of rows.values()){
  if(!toggles.proxy&&a.method.startsWith('现代参照')||!toggles[keyOf(a)]||!visible(a.box)||a===choice||a.kind==='coast'&&a.method==='现代参照')continue;
  trace(a,false);
 }
 if(arch){
  for(const [i,r] of db.ledger.entries()){
   const selected=choice?.old.includes(i);
   if(!visible(r.box)||(!selected&&(!r.targets.some(k=>toggles[keyOf(rows.get(k))])&&!(r.excluded&&toggles.minor))))continue;
   line(r.xy,selected?'#ac381a':old?'#82592e':'#8b4b2d99',selected?3:1.45,old?[]:[5,4]);
   if(r.targets.length)targets.push([r.xy,r.targets[0],false]);
  }
 }
 const show=choice&&toggles[keyOf(choice)]&&(toggles.proxy||!choice.method.startsWith('现代参照'));
 if(!old&&show)trace(choice,true);
 if(toggles.city)for(const {xy,label} of Object.values(towns))pins.push([xy,'','circle','#424730',z>2?label:'',false]);
 if(!old&&show&&toggles.anchor)for(const [n,x,y]of choice.anchors)
  pins.push([eq([x,y]),choice.id,'diamond','#783817',n,true]);
 $('guide').innerHTML=old?'<strong>4.21 水系原线</strong>　现代岸线参照':
  '<strong>建安十三年</strong>　<span style="color:#075885">━ 河</span>　<span style="color:#673b70">┄ 渠</span>　<span style="color:#803719">━ 所选</span><br>青斑 · 湖泽　深青 · 拟岸　灰 · 今貌'+
  (toggles.width&&checks.baseline?'<br>通航河面 · '+(toggles.baseline?'基准 1 倍':'扩宽 '+(db.survey?.ratio??3)+' 倍'):'')+(arch?'<br><span id="legend-old">棕虚线 · 4.21 水系与现代岸线</span>':'')+(toggles.uncertain?'<br>玫红 · 低可信定位':'')+(toggles.variant?'<br>紫色点线 · 待核异说':'');
}
function trace(a,active){
 const p=a.xy,lake=a.kind==='lake',canal=a.kind==='canal',other=a.kind==='variant';
 const c=active?'#b03e15':toggles.uncertain&&a.location==='低'?'#a23d61':a.method.startsWith('现代参照')?'#52767b':canal?'#743768':other?'#853f99':lake?'#236764':a.kind==='coast'?'#075958':a.rank>=3?'#065e8f':'#2679a0';
 if(lake){g.fillStyle=active?'#f8cb859c':'#5db9b29c';g.fill(path(p))}
 const dash=other?[2,4]:a.method.startsWith('现代参照')?[4,3]:canal||lake?[5,3]:[];
 const scale=clamp(Math.sqrt(z),.7,1.45);
 const draw=(q,w)=>{
  if(active)line(q,'#fff0c6',w+2.5);
  line(q,c,w,dash);
 };
 if(toggles.width&&a.surfaces){
  const face=a.surfaces[toggles.baseline?1:a.multiplier];
  g.fillStyle=c;g.fill(face,'evenodd');
  targets.push([face,a.id,true]);
  if(active)line(face,'#fff0c6',1);
 }else if(toggles.width&&a.rank)a.parts.forEach((q,i)=>draw(q,(a.multiplier||1)*Math.max(active?2.7:1,(.65+(a.widths[i].base??a.widths[i].relative)*.61)*scale)));
 else draw(p,active?3.4:1.55);
 targets.push([p,a.id,lake]);
 if(!active&&!a.method.startsWith('现代参照')&&a.kind==='river'&&((a.rank>=4&&z<2.4)||z>2.4&&a.rank>=3||z>6)){
  const q=p[Math.floor(p.length*.5)];
  pins.push([q,a.id,'circle','#145675',a.name.split(' · ')[0],z<=1.4]);
 }
}
export function inspect(x,y){
 const hit=hits.slice().reverse().find(([u,v,w,h,id])=>id&&x>=u&&x<=u+w&&y>=v&&y<=v+h);
 if(hit)return select(hit[4],false);
 const p=world(x,y);
 g.save();g.resetTransform();g.lineWidth=10/z;
 const match=targets.slice().reverse().find(([q,,fill])=>g.isPointInStroke(path(q),...p)||fill&&g.isPointInPath(path(q),...p,'evenodd'));
 g.restore();
 if(match)return select(match[1],false);
 const r=[...cache.values()].reverse().find(t=>p[0]>=t.x&&p[0]<t.x+t.w&&p[1]>=t.y&&p[1]<t.y+t.h);
 if(!r)return;
 const i=Math.floor((p[1]-r.y)*r.scale)*r.width+Math.floor((p[0]-r.x)*r.scale);
 $('readout').textContent=coord(p)+' · 今高程 '+r.heightM[i]+' m · 坡度 '+r.slope[i]/10+'°';
}
function source(k){
 const v=db.sources[k];
 return `<a class="source" href="${esc(v.url)}" target="_blank" rel="noreferrer">${esc(v.title)} ↗<small>${esc(v.date)}　${esc(v.note)}</small></a>`;
}
function grade(label,v){return `<span class="${v==='低'?'low':''}">${label} · ${v}</span>`}
function controlTable(a){
 if(!a.anchors.length)return '';
 const tr=a.anchors.map(([n],i)=>{
  const {location,refs}=a.control_refs[i];
  return '<tr><td><button data-anchor="'+i+'">'+n+'</button></td><td>'+location+'</td><td>'+refs.map(k=>'<a href="'+esc(db.sources[k].url)+'" target="_blank" rel="noreferrer">'+esc(db.sources[k].title.split(' · ')[0])+'</a>').join(' · ')+'</td></tr>';
 });
 return '<details><summary>逐点定位与史源 · '+tr.length+' 处</summary><table><thead><tr><th>地望</th><th>定位</th><th>参照</th></tr></thead><tbody>'+tr.join('')+'</tbody></table></details>';
}
function details(){
 const a=choice;
 for(const el of document.querySelectorAll('#examples button'))el.setAttribute('aria-pressed',el.dataset.site===a?.id);
 if(!a){
  $('record').innerHTML=`<h2>全国古水系勘察</h2><p>以 208 年赤壁之战为基准。选择河流查看沿程地望、考证分歧与河宽参照。点击空白地形读取现代高程。</p>
  <div class="grades">${Object.entries(kinds).map(([k,v])=>grade(v,db.items.filter(i=>i.kind===k).length)).join('')}</div>
  <p>原始 ${db.ledger.length} 条记录中，${db.ledger.filter(i=>i.excluded).length} 条重复段、域外参考或湖区纹理仅留档。古岸线仅在深青色区段试绘。其余灰线是现代参照。</p>`;
  return;
 }
 const others=related.find(ids=>ids.includes(a.id))||[];
 const old=a.old.length?'对照 4.21 · '+a.old.map(i=>'#'+i).join('、'):'无直接配对旧河段';
 const width=a.rank?`<h3>河宽 · 现代邻近河段</h3>
 ${a.multiplier?`<p><strong>通航图宽 ×${a.multiplier}</strong>${a.faces?' · 上中下游连续河面<br>':''}　${a.widths.map(w=>w.base+' → '+w.relative).join('　')}</p><a href="#national/20810/20810/bank-${esc(a.id)}">查看两岸港津与道路 ↗</a>${a.faces?'<p>勾选「原宽 1 倍」对比基准河面。此处展示设计河岸，城址避让和合流以全国路网图为准。</p>':''}`:''}
 <div class="widths">${a.widths.map(({modern_m,ids},i)=>`<div>${['前','中','后'][i]}段<b>${modern_m?modern_m+' m':'缺测'}</b>${ids.length} 个河段</div>`).join('')}</div>
 <p>${esc(a.width_note)}现代参照按图线三等分。图示宽度 ${a.rank} 级（共 5 级），古宽无实测。表中为现代邻近同向河段中位数，可能属于其他支流。${a.kind==='river'?'':'人工渠与异说不匹配。'}</p>`:'';
 $('record').innerHTML=`<div class="rowTitle">${kinds[a.kind]}　/　${a.method}</div><h2>${esc(a.name)}</h2>
 <div class="grades">${grade('史据',a.evidence)}${grade('定位',a.location)}${a.rank?grade('古宽','低'):''}</div>
 <p>${esc(a.note)}</p>${a.join?`<p>与${rows.get(a.parent).name} · ${a.join}</p>`:''}
 ${a.anchors.length?'<p>◇ '+a.anchors.map(v=>v[0]).join(' → ')+'</p>':''}
 ${mode==='old'&&!a.old.length?'<p><strong>本项无旧河线，请切换至 208 提案。</strong></p>':''}
 ${controlTable(a)}<div class="related">${others.filter(k=>k!==a.id).map(k=>button(k,rows.get(k).name.split(' · ')[0])).join('')}</div>
 ${width}<h3>依据与限制</h3>${[...new Set([...a.refs,...(a.rank?['GW']:[])])].map(source).join('')}<p>${old}</p>`;
}
const aliases=new Map('夢梦 黃黄 雲云 漢汉 澤泽 遼辽 葉叶 滄沧 潁颍 濁浊 陸陆 鄴邺 涇泾 贛赣 陽阳 門门 濟济 峽峡 閩闽 瀘泸 龍龙 潛潜 澗涧 鴨鸭 綠绿 淵渊 臺台 渦涡 島岛 臨临 東东 盤盘 鹽盐 錢钱 鬱郁 無无 瀟潇 貢贡 寧宁 廣广 鉅钜 藝艺 盧卢'.split(' ').map(pair=>[...pair]));
const canon=s=>Array.from(s.toLowerCase(),c=>aliases.get(c)||c).join('');
function list(){
 const q=canon($('search').value.trim()),k=$('type').value;
 const found=db.items.filter(a=>(!k||a.kind===k)&&a.query.includes(q));
 $('item').innerHTML=option('',found.length?'选择对象 · '+found.length+' 项':'没有匹配项')+found.map(a=>option(a.id,a.name)).join('');
 if(found.includes(choice))$('item').value=choice.id;
}
function locate(){
 if(!choice)return home();
 const pts=choice.xy.slice();
 if(mode!=='new')for(const i of choice.old)pts.push(...db.ledger[i].xy);
 fit(pts,12);
}
function select(id,zoom=true){
 choice=rows.get(id);if(!choice)return home();
 if(choice.method.startsWith('现代参照')){toggles.proxy=true;$('layer-proxy').checked=true}
 const key=keyOf(choice);toggles[key]=true;$('layer-'+key).checked=true;
 if(!$('item').querySelector('option[value="'+id+'"]')){$('type').value='';$('search').value='';list()}
 $('item').value=id;$('tile').value='';
 history.replaceState(null,'','#hydro/'+id);details();
 if(zoom)locate();
 schedule();
}
export function home(){
 choice=null;$('tile').value='';$('search').value='';$('type').value='';list();details();
 center=[962,560];z=Math.min((W-40)/1080,(H-120)/905);
 history.replaceState(null,'','#hydro');schedule();
}
function compare(value){
 mode=value;
 for(const b of document.querySelectorAll('[data-mode]'))b.setAttribute('aria-pressed',b.dataset.mode===mode);
 details();schedule();
}
export async function mount(d,rasters){
 db=await (await fetch('water208.json')).json();
 cache=rasters;tiles=d.tiles;towns=d.epochs.find(e=>e.date===20810).active;
 sea=area(db.sea);modern=area(db.modern);
 for(const r of [...db.items,...db.ledger]){
  r.xy=(r.p||r.old).map(eq);
  if(r.kind==='lake')r.xy.push(r.xy[0]);
  r.box=frame(r.xy);
  if(r.faces){
   r.surfaces={1:area([r.faces[1]]),[r.multiplier]:area([r.faces[r.multiplier]])};
   checks.baseline='原宽 1 倍';
   r.box=frame(r.faces[r.multiplier][0].map(eq));
  }
  if(r.rank)r.parts=thirds(r.xy);
  if(r.id){
   r.query=canon([r.id,r.name,r.note,...r.anchors.map(t=>t[0]),...r.old.map(i=>db.ledger[i].basin)].join(' '));
   rows.set(r.id,r);
  }
 }
 const version=db.survey?.version??(checks.baseline?'4.25':'4.24');
 document.body.classList.add('hydro');
 document.title='建安十三年 · 古水系勘察 | Map '+version;
 document.querySelector('header div').innerHTML='建安十三年 · 208<small>MAP '+version+' · GIS</small>';
 document.querySelector('nav').innerHTML='<button id="home">全国</button><a href="#national">城港路网</a><a href="#xinhe">分区详查</a>';
 document.querySelector('aside').innerHTML=`
 <div class="line"><h2>古水系勘察</h2><span id="summary">208 年 · Map ${version}</span></div>
 <div id="examples">${Object.entries(quick).map(([k,n])=>button(k,n)).join('')}</div>
 <div class="line"><select id="type" aria-label="水系类别">${option('','全部类别')+Object.entries(kinds).map(([k,v])=>option(k,v)).join('')}</select>
 <input type="search" id="search" aria-label="水系检索" placeholder="搜河流、湖泊、古地名"></div>
 <div class="line"><select id="item" aria-label="水系对象"></select><button id="locate">定位</button></div>
 <div class="line"><select id="tile" aria-label="图幅">${option('','按图幅定位 · 28 幅')+Object.keys(tiles).map(k=>option(k,k)).join('')}</select></div>
 <details open><summary>图层管理 <small>古宽为示意</small></summary><div id="checks"></div></details>
 <div id="readout"></div><section id="record" aria-live="polite"></section>
 <details><summary>判读规则与数据来源</summary>
 <p>高 · 有明确记载或多个沿程地名相符。中 · 有流域或相邻时代依据。低 · 故渎争议、年代未定或仅用现代地貌。史据指地物或事件存在，定位指大致走廊，均不保证精确坐标。</p>
 <p>海岸以现代陆地外缘为参照，六处候选湾区向内陆调整。湖泽包括滩地、分汊及季节性湿地。通航河流图宽按原相对宽度放大 ${db.survey?.ratio??3} 倍，表内现代河宽不变。图线不代表通航权。4.21 仅对照旧河线，海岸采用现代参照。</p>
 <p>相对宽度按小渠、支流、区域干流、大河、主干五级，分段递增仅为示意。GRWL 排除湖库、潮汐与运河。2 公里内轴向差不超过 30°，同一现代河段至少匹配 3 个采样点才计入。缺测不推值。</p>
 ${['NE','DEM','GW'].map(source).join('')}<a href="https://github.com/tilezen/joerd/blob/master/docs/attribution.md">地形数据署名 ↗</a></details>
 <details id="files"><summary>GIS 数据下载</summary><div id="links">${db.survey?'<a download href="banks.geojson">基准与实机设计河面 ↓ GeoJSON</a>':''}<a download href="water208.gpkg">古水系、旧线与来源 ↓ GeoPackage</a><a download href="water208.geojson">提案要素 ↓ GeoJSON</a><a download href="water208.json">底表、岸线与索引 ↓ JSON</a></div></details>`;
 $('sheet').insertAdjacentHTML('beforeend','<div class="tools phase"><button data-mode="old">4.21 原线</button><button data-mode="both">对照</button><button data-mode="new">208 提案</button></div>');
 for(const b of document.querySelectorAll('[data-mode]'))b.onclick=()=>compare(b.dataset.mode);
 const bases=document.querySelectorAll('[data-base]');
 for(const b of bases)b.onclick=()=>{base=b.dataset.base;for(const q of bases)q.setAttribute('aria-pressed',q===b);schedule()};
 bases[0].click();
 for(const [k,n]of Object.entries(checks)){
  const l=document.createElement('label'),b=document.createElement('input');
  b.type='checkbox';b.id='layer-'+k;b.checked=!!toggles[k];
  b.onchange=()=>{
   toggles[k]=b.checked;
   if(k==='grid')layers.grid=b.checked;
   if(k==='baseline'&&b.checked)toggles.width=$('layer-width').checked=true;
   if(k==='width'&&!b.checked&&checks.baseline)toggles.baseline=$('layer-baseline').checked=false;
   schedule();
  };
  l.append(b,n);$('checks').append(l);
 }
 $('type').onchange=list;$('search').oninput=list;
 $('search').onkeydown=e=>{if(e.key==='Enter'&&$('item').options[1])select($('item').options[1].value)};
 $('item').onchange=()=>select($('item').value);
 $('tile').onchange=()=>{const t=tiles[$('tile').value];if(!t)return home();const [x,y,w,h]=t.bounds;fit([[x,y],[x+w,y+h]])};
 document.querySelector('aside').onclick=e=>{if(e.target.dataset.site)select(e.target.dataset.site);
  if(e.target.dataset.anchor!=null){
   const [,x,y]=choice.anchors[+e.target.dataset.anchor];
   center=eq([x,y]);z=Math.max(12,z);schedule();
  }};
 $('home').onclick=home;$('focus').onclick=$('locate').onclick=locate;
 list();compare('new');select(location.hash.split('/')[1]);
}
