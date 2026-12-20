/* A separate historical layer. Its static countries are not campaign owners.
 * Keep the campaign SVG mounted, including its camera and outstanding orders. */
'use strict';
(function(root){
 const colors=['#269f99','#dc8160','#b8ad46','#53a6df','#b687c1','#62b580','#e2a54e','#d27192'];
 const highlights=new Set(['jingzhao','henan','danyang','shujun','jiaozhi','liaodong','wei','changsha','dunhuang','jianan','jiuzhen','luzon','guonei','zhuya','yizhou']);
 const names={W:'魏',U:'吳',S:'蜀',H:'漢末・三國'};
 const frames={core:[111.7,33.5,26,18],west:[85,41.6,26,12],wa:[133.4,33.7,11,5.5],
  northKyushu:[130.3,33.46,2.8,1.85],south:[102.5,12.8,19,26],islands:[109,-2.8,22,14],
  jiao:[107,20.3,10,7]};
 // Keep the whole atlas (including Java and the West) in the same LAEA
 // used on the campaign board. Reproject the two rasters only on request.
 const extent=()=>root.GameMapExtent;
 let equalAtlas;
 async function reproject(){
  const {asset,equalArea,fromBase,inverse}=extent();
  const corners=[];
  for(let lat=-10;lat<=50;lat++)for(let lon=72;lon<=144;lon++)corners.push(equalArea(lon,lat));
  const bounds=i=>[Math.floor(Math.min(...corners.map(p=>p[i]))),Math.ceil(Math.max(...corners.map(p=>p[i])))];
  const [left,right]=bounds(0),[top,bottom]=bounds(1),width=right-left,height=bottom-top;
  const project=(lon,lat)=>{
   const [u,v]=equalArea(lon,lat);
   return [u-left,v-top];
  };
  const path=d=>d.replace(/(-?[\d.]+),(-?[\d.]+)/g,(_,x,y)=>
   project(...inverse([+x,+y])).map(n=>n.toFixed(2)).join(','));
  const canvas=document.createElement('canvas'),ctx=canvas.getContext('2d',{willReadFrequently:true});
  const offsets=new Int32Array(width*height).fill(-1);
  for(let y=0;y<height;y++)for(let x=0;x<width;x++){
   const [u,v]=fromBase([x+left+.5,y+top+.5]);
   if(u>=0&&u<1872&&v>=0&&v<1800)offsets[y*width+x]=Math.floor(v)*1872+Math.floor(u);
  }
  async function image(file){
   const img=new Image();
   img.src=asset(file);
   await img.decode();
   canvas.width=1872;canvas.height=1800;
   ctx.drawImage(img,0,0,1872,1800);
   const source=new Uint32Array(ctx.getImageData(0,0,1872,1800).data.buffer);
   canvas.width=width;canvas.height=height;
   const result=ctx.createImageData(width,height),pixels=new Uint32Array(result.data.buffer);
   for(let i=0;i<pixels.length;i++)if(offsets[i]>=0)pixels[i]=source[offsets[i]];
   ctx.putImageData(result,0,0);
   return canvas.toDataURL(file?'image/png':'image/webp',.94);
  }
  const map=await image(),land=await image('land.png');
  return {width,height,project,path,asset:file=>file?land:map};
 }
 function open(t,initialSite,view=null,region='core',theoryId='K',showSeats=false){
  if(document.getElementById('history-map'))return;
  const {project,asset,width,height,path=d=>d}=view||extent();
  const dialog=document.createElement('dialog');
  dialog.id='history-map';
  // Preserve historical proper names such as 吉野里 through OpenCC.
  dialog.dataset.l10nNative=t('zh-Hant','ja');
  dialog.setAttribute('aria-labelledby','history-title');
  const title=t('三國史圖','三国史図');
  const regions={core:t('中原與諸郡','中原と諸郡'),west:t('西域','西域'),jiao:t('交州','交州'),wa:t('倭地','倭の諸国'),
   northKyushu:t('北九州','北部九州'),south:t('南海諸國','南海諸国'),islands:t('南洋諸島','南洋諸島'),all:t('全圖','全図')};
  dialog.innerHTML=`<header>
   <h2 id="history-title">${title}</h2>
   <select id="history-region" aria-label="${t('定位區域','地域へ移動')}"><option value="" disabled>${t('定位區域','地域へ移動')}</option>${Object.entries(regions).map(([id,label])=>`<option value="${id}">${label}</option>`).join('')}</select>
   <select id="history-theory" aria-label="${t('邪馬臺國位置假說','邪馬台国の位置説')}">
    <option value="K">${t('倭 · 畿內說','倭 · 畿内説')}</option>
    <option value="Q">${t('倭 · 九州說','倭 · 九州説')}</option>
   </select>
   <select id="history-site" aria-label="${t('查找郡國與古治','郡国と古地名を探す')}"></select>
   <button type="button" id="history-projection" title="${view?t('等距圓柱投影','正距円筒図法'):t('蘭伯特方位等積投影','ランベルト正積方位図法')}">${view?t('等距圓柱','正距円筒'):t('蘭伯特等積','ランベルト')}</button>
   <button type="button" id="history-close">${t('返回','戻る')} ×</button>
  </header>
  <div class="history-board">
   <svg id="history-svg" data-projection="${view?'laea':'eqc'}" aria-label="${title}" tabindex="0" xmlns="http://www.w3.org/2000/svg">
    <defs><mask id="history-coast" maskUnits="userSpaceOnUse" x="0" y="0" width="${width}" height="${height}" style="mask-type:alpha">
     <image href="${asset('land.png')}" width="${width}" height="${height}"/></mask></defs>
    <image href="${asset()}" width="${width}" height="${height}"/>
    <g mask="url(#history-coast)" class="history-polygons"></g>
    <path class="province-borders" mask="url(#history-coast)" d="${path(root.GameMapAdministration.border)}"/>
    <g class="history-points"></g>
   </svg>
   <button id="history-labels" type="button" aria-pressed="false">${t('顯示古治','治所を表示')}</button>
   <div class="history-zoom"><button type="button" aria-label="${t('放大','拡大')}">＋</button><button type="button" aria-label="${t('縮小','縮小')}">−</button></div>
  </div>
  <footer><div aria-live="polite" id="history-info"></div><small>${view?t('蘭伯特方位等積 · 金線州界　細線郡界　┄ 推定範圍','ランベルト正積方位 · 金線は州界　細線は郡界　┄ 推定範囲'):t('等距圓柱投影 · 金線州界　細線郡界　┄ 推定範圍','正距円筒図法 · 金線は州界　細線は郡界　┄ 推定範囲')}</small></footer>`;
  document.body.append(dialog);
  const find=q=>dialog.querySelector(q);
  const svg=find('svg'),info=find('#history-info'),theory=find('#history-theory');
  const area=find('#history-region'),list=find('#history-site');
  const records=root.GameHistoricalPlaces.map((r,i)=>{
   const [x,y]=project(...r.ll);
   return {...r,x,y,color:colors[(i*5+Math.floor(i/7))%colors.length]};
  });
  const groups=[['X',t('西域','西域')],['WKQ',t('倭地及渡海口','倭と海峡')],['FLBIT',t('南海諸國','南海諸国')],['C',t('戰役地名','戦役地名')],['A',t('補錄郡縣','補録郡県')]];
  const home=t('選取地區或城點查看古治與定位依據。州屬與郡界為跨時期概繪。','地名を選んで治所と位置の根拠を確認。州・郡界は異なる時期を含む概略図です。');
  let nav,selected,sites,lastScale,seatNames=false;
  const caption=r=>seatNames||!r.d?r.seat:r.name;
  function describe(r){
   list.value=r?.id||'';
   if(!r){info.textContent=home;return;}
   const [lon,lat]=r.ll,code=r.source[0];
   const source='CA'.includes(r.region)?(code==='P'?t('遊戲代用點','ゲーム上の位置'):
    names[code]+t(' · 治所約址',' · 治所の概位')):t('區域推定','推定範囲');
   const qualifier=r.source.endsWith('?')?t(' · 存疑',' · 異説あり'):'';
   const province=root.GameMapAdministration.provinces[r.id];
   info.innerHTML=`<strong>${province?province+' · ':''}${r.name}　${r.seat}</strong> <span>${r.locality}</span>
    <span>${source}${qualifier}</span><span>${lon.toFixed(2)}°E　${Math.abs(lat).toFixed(2)}°${lat<0?'S':'N'}</span>`;
  }
  function build(){
   sites=records.filter(r=>r.region!==(theory.value==='K'?'Q':'K'));
   list.innerHTML=`<option value="">${t('查找郡國 · 古治','郡国・地名検索')}</option>`+groups.map(([keys,name])=>
    `<optgroup label="${name}">${sites.filter(r=>keys.includes(r.region)).map(r=>`<option value="${r.id}">${r.name} · ${r.seat}</option>`).join('')}</optgroup>`).join('');
   find('.history-polygons').innerHTML=sites.filter(r=>r.d).map(r=>
    `<path data-place="${r.id}" fill="${r.color}" class="${'CA'.includes(r.region)?'district':'inferred'}" d="${path(r.d)}"/>`).join('');
   find('.history-points').innerHTML=sites.map(r=>`<g data-place="${r.id}" transform="translate(${r.x} ${r.y})">
     <g><circle r="8" fill="transparent"/><circle class="seat" r="3.6"/><text>${caption(r)}</text></g></g>`).join('');
   const index=selector=>new Map([...svg.querySelectorAll(selector)].map(node=>[node.dataset.place,node]));
   const marks=index('g[data-place]'),regionsById=index('path[data-place]');
   for(const r of sites){
    r.mark=marks.get(r.id);
    r.visible=null;
    r.label=r.mark.querySelector('text');
    r.poly=regionsById.get(r.id);
    r.priority=highlights.has(r.id)||'KQX'.includes(r.region)||['funan','linyi'].includes(r.id);
   }
   sites.sort((a,b)=>Number(b.priority)-Number(a.priority));
   lastScale=null;
  }
  // Cull in screen space. All places, even those with suppressed labels,
  // remain selectable from the index. Do not touch game or route state.
  function paint(camera,scale){
   const w=svg.clientWidth,h=svg.clientHeight;
   const visible=[],taken=[];
   for(const r of sites){
    const x=(r.x-camera.x)*scale+w/2,y=(r.y-camera.y)*scale+h/2;
    const show=x>=-10&&y>=-10&&x<=w+10&&y<=h+10;
    if(r.visible!==show)r.mark.style.display=show?'':'none';
    if(show){
     if(!r.visible||lastScale!==scale)r.mark.firstElementChild.setAttribute('transform',`scale(${1/scale})`);
     visible.push({r,x,y});
    }
    r.visible=show;
   }
   lastScale=scale;
   if(selected)visible.sort((a,b)=>(b.r===selected)-(a.r===selected));
   const budget=scale<.7?20:scale<1.5?55:Infinity;
   for(const {r,x,y} of visible){
    const dx=caption(r).length*8+6;
    let position;
    if(taken.length<budget||r===selected){
     for(const [cx,cy] of [[x,y-17],[x,y+18],[x+dx+7,y],[x-dx-7,y]]){
      if(cx-dx<1||cx+dx>w||cy<11||cy>h-11)continue;
      if(taken.some(p=>Math.abs(cx-p.x)<dx+p.dx&&Math.abs(cy-p.y)<23))continue;
      if(r!==selected&&visible.some(p=>p.r!==r&&Math.abs(cx-p.x)<dx&&Math.abs(cy-p.y)<13))continue;
      taken.push({x:cx,y:cy,dx});
      position=[cx-x,cy-y];break;
     }
    }
    r.label.style.display=position?'':'none';
    if(position){r.label.setAttribute('x',position[0]);r.label.setAttribute('y',position[1]);}
   }
  }
  function select(r){
   for(const site of sites){
    site.poly?.classList.toggle('chosen',site===r);
    site.mark.classList.toggle('chosen',site===r);
   }
   selected=r;
   describe(r);
  }
  function jump(id){
   const r=sites.find(row=>row.id===id);
   select(r);
   if(!r){frame(area.value||'core');return;}
   area.value='';
   const span='WKQ'.includes(r.region)?2.8:'CA'.includes(r.region)?6:10;
   nav.focus(r.x,r.y,Math.max(nav.snapshot().zoom,fit(span,span*.85)));
  }
  function fit(lon,lat){
   return Math.max(width/svg.clientWidth,height/svg.clientHeight)*
    Math.min(svg.clientWidth/(lon*26),svg.clientHeight/(lat*30));
  }
  function frame(key){
   select(null);
   area.value=key;
   if(key==='all'){nav.reset();return;}
   const [lon,lat,dx,dy]=frames[key];
   nav.focus(...project(lon,lat),fit(dx,dy));
  }
  theory.value=theoryId;
  build();
  dialog.showModal();
  nav=root.MapNavigation.attach(svg,{world:{width,height,maxZoom:64},onChange:paint});
  frame(region);
  if(initialSite)jump(initialSite);
  svg.addEventListener('click',e=>{
   const id=e.target.closest('[data-place]')?.dataset.place;
   if(id)jump(id);
  });
  const labels=find('#history-labels');
  labels.onclick=()=>{
   seatNames=!seatNames;
   labels.setAttribute('aria-pressed',String(seatNames));
   labels.textContent=seatNames?t('顯示郡國','郡国を表示'):t('顯示古治','治所を表示');
   for(const r of sites)r.label.textContent=caption(r);
   const {x,y,zoom}=nav.snapshot();
   nav.focus(x,y,zoom);
  };
  if(showSeats)labels.click();
  const switcher=find('#history-projection');
  switcher.onclick=async()=>{
   switcher.disabled=true;
   try{
    if(!view)equalAtlas??=await reproject();
    if(!dialog.open)return;
    const id=selected?.id,zone=area.value||'core',variant=theory.value;
    dialog.onclose=null;
    dialog.close();nav.destroy();dialog.remove();
    open(t,id,view?null:equalAtlas,zone,variant,seatNames);
   }catch{
    switcher.textContent=t('重試投影','再試行');
    switcher.disabled=false;
   }
  };
  list.onchange=()=>jump(list.value);
  area.onchange=()=>frame(area.value);
  theory.onchange=()=>{build();frame('wa');jump('yamatai');};
  find('.history-zoom button').onclick=()=>nav.zoomBy(1.6);
  find('.history-zoom button:last-child').onclick=()=>nav.zoomBy(1/1.6);
  dialog.onkeydown=e=>{if(e.key==='Escape')e.stopPropagation();};
  find('#history-close').onclick=()=>dialog.close();
  dialog.onclose=()=>{nav.destroy();dialog.remove();};
 }
 root.GameMapHistory=Object.freeze({open});
})(globalThis);
