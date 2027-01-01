/* A separate historical layer. Its static countries are not campaign owners.
 * Keep the campaign SVG mounted, including its camera and outstanding orders. */
'use strict';
(function(root){
 // The mission visits foreign places on the historical atlas. None of these
 // points is a military city, an ownership claim or a new transport shortcut.
 const embassy=Object.freeze({
  southern_linyi:{site:'linyi',title:['林邑通使','林邑との交渉'],
   story:['使團渡海西行，沿林邑海岸收帆候風。市上有人以沉香換絹。朱應問起金砂，商人遙指西山，又說了南下扶南的航期。','使節団は西へ渡り、林邑の海岸で風を待った。市では沈香と絹を交換している。朱応が砂金の産地を尋ねると、商人は西の山々を指し、扶南行きの船の時期を教えた。'],
   note:['《三國志·呂岱傳》並記林邑、扶南、堂明奉貢。《梁書》記林邑金山、沉香。寄港和交談為推演。','『三国志』呂岱伝は林邑・扶南・堂明の朝貢を記す。『梁書』に金山と沈香の記事がある。寄港と会話は創作。']},
  southern_funan:{site:'funan',title:['舟入扶南','扶南の王廷へ'],
   story:['船隊沿湄公河下游的水道進入扶南。朱應入見王廷。康泰在埠頭見金銀、銅錫與香木同船，又向客商問起寶石來處。','一行はメコン下流の水路から扶南へ。朱応は王廷へ、康泰は船着き場へ。金銀、銅、錫、香木を積んだ船を見て、商人に宝石の産地を尋ねた。'],
   note:['《梁書》記通使及金銀銅錫等物產，未指明礦址。《水經注》引康泰記商人來訪。埠頭見聞為推演。','『梁書』は遣使と金銀・銅・錫を記すが、鉱山の位置は不明。『水経注』所引の康泰に商人来訪の記事がある。港の情景は創作。']},
  southern_jinlin:{site:'jinlin',title:['金鄰問銀','金隣の銀と陸路'],
   story:['船隊沿海灣北上，朱應隨嚮導登岸。商人把銀塊放在秤上，又在沙地畫出通往林楊的車馬道。康泰問起水程，商人搖頭，指了指岸上的車轍。','湾を北上し、朱応は案内人と岸に上がった。商人は銀を量り、砂に林楊への陸路を描いた。康泰が水路を尋ねると、商人は首を振り、車の跡を指した。'],
   note:['《太平御覽》引《異物志》記金鄰又名金陳，出銀。《水經注》記往林楊走陸路。地望未定，吳使到訪和稱銀交易為推演。','『太平御覧』所引の『異物志』は金隣の別名を金陳とし、銀の産出を記す。『水経注』は林楊への陸路を記す。所在地は未詳で、寄港と秤量銀の取引は推定。']},
  southern_dunxun:{site:'dunxun',title:['頓遜的東西市舶','頓遜に集う商船'],
   story:['交州來船卸貨時，天竺商人已在市上等候。腳夫挑著西岸運來的錫砂，回程時再把絹帛帶過地峽。朱應嚐了以樹花汁釀成的酒，記下兩海交市的盛況。','交州からの船を天竺の商人が待っていた。人足は西岸から錫の砂鉱を運び、帰りには絹を担いで地峡を越えた。朱応は花の汁から造る酒を味わい、東西の市の様子を書き留めた。'],
   note:['《梁書》載頓遜五王羈屬扶南，東通交州、西接天竺，並記酒樹。春蓬一帶、運錫與使團到訪為推演。','『梁書』は扶南に属す五王、交州・天竺との交易や酒樹を記す。チュムポーンへの比定と寄港、錫の運搬は推定。']},
  southern_panpan:{site:'panpan',title:['盤盤灣泊舟','盤盤の湾で停泊'],
   story:['半島東岸的風歇了。使團在灣內補水，船工趁退潮搬運香木。譯者向舵手問清南下的礁灘，把泊舟處畫進海圖。','半島東岸で風がやんだ。使節が湾で水を補い、船乗りは干潮のうちに香木を運んだ。通訳は南の岩礁の位置を尋ね、泊地を海図に記した。'],
   note:['《梁書》記盤盤於劉宋、梁遣使獻香等。《舊唐書》記其鄰狼牙修、習婆羅門書。萬倫灣停泊為推演，三國時國名未確證。','『梁書』は劉宋・梁への遣使と香の献上を伝え、『旧唐書』は狼牙修と隣り、婆羅門の書を学んだと記す。バンドン湾への寄港は推定。三国時代の国名は未確認。']},
  southern_langyaxiu:{site:'langyaxiu',title:['狼牙脩的香舟','狼牙脩の香木船'],
   story:['船入河口，沉香的氣味隨風飄來。朱應隨商隊進城，穿過兩重磚門。樓上鼓聲響起，象隊從旗下走過，康泰停筆望了許久。','河口に入ると沈香の香りが漂った。朱応は商隊とともに、れんが造りの二重の門をくぐった。楼上で太鼓が鳴り、旗の下を象が進む。康泰は筆を止めて見入った。'],
   note:['狼牙脩亦作狼牙修。《梁書》記磚城、香料及梁天監十四年遣使。立國四百餘年為當地傳說。北大年亞郎一帶、三國時城貌與吳使到訪均為推演。','狼牙脩は狼牙修とも書く。『梁書』には城壁と香料、梁の天監十四年の遣使が見える。建国四百余年は伝承。パッターニーのヤランへの比定、三国時代の城と訪問は推定。']},
  southern_sidiao:{site:'sidiao',title:['斯調潮汐','斯調の潮待ち'],
   story:['船隊繞過半島南端，乘潮探入島嶼東岸的河口。譯者將沿途聽到的島名逐一記下。','半島南端を回り、潮に乗って島の東岸の河口へ進む。通訳は耳にした島の名を一つずつ記録した。'],
   note:['斯調的名稱及位置有異說。此處採蘇門答臘東部說，航程為遊戲推演。','斯調の名称と場所には異説がある。スマトラ東部説を採用した架空の航程。']},
  southern_yediao:{site:'yediao',title:['葉調遠帆','葉調の遠帆'],
   story:['南行至葉調，已是此行最南的一站。使團整理諸島見聞，候風循原航道折返地峽。','南端の寄港地、葉調に着いた。使節は島々の記録をまとめ、風を待って同じ航路で地峡へ戻る。'],
   note:['葉調古址未定。此處採西爪哇說，沒有二人到訪此島的確證。','葉調の所在地は未確定。西ジャワ説に基づく寄港で、二人が訪れた確証はない。']},
  southern_pyu:{site:'pyu',title:['驃城商道','驃の交易路'],
   story:['從頓遜越過地峽，在西岸換船。沿海北上後，循伊洛瓦底江流域的水陸商道，訪問驃人城邑。','頓遜から地峡を越え西岸で船を換えた。海岸を北上した後、イラワジ流域の水陸の交易路をたどり驃の町を訪れた。'],
   note:['室利差呾羅、毗濕奴城、哈林為不同遺址。串聯各城的行程為推演。','シュリークシェートラ、ベイタノー、ハリンは別々の遺跡。これらを結ぶ旅程は推定。']},
  southern_shan:{site:'shan',title:['撣國問道','撣国への道'],
   story:['使團在上游向商旅問路，經哈林走訪撣地。書吏把親見與傳聞分記兩冊，循來路返回江東。','上流で商人に道を尋ね、ハリンを経て撣の地を訪れた。見聞と伝聞を分けて記し、来た道を江東へ戻る。'],
   note:['《後漢書》記撣國遣使，未記朱應、康泰到此。採上緬甸說，內陸行程為推演。','『後漢書』には撣国の遣使が見える。二人の訪問は記されず、上ビルマ説による架空の陸路。']}
 });
 // An ordinal in a Map 2.22 save still points to its original port.
 const gulfStops=Object.freeze(Object.values(embassy).map(row=>row.site));
 const originalStops=Object.freeze(gulfStops.filter(site=>site!=='jinlin'&&site!=='langyaxiu'));
 const itinerary=record=>record?.visited!=null&&!record.itinerary?originalStops:gulfStops;
 const downCoast=[[99.55,9.45],[99.79,9.61],[100.19,9.61],[100.63,9.45],[100.86,8.41],[100.96,7.49]];
 const toSumatra=[[101.85,7.05],[102.71,6.47],[103.19,5.91],[103.81,4.42],[103.98,3.03],[104.55,1.49],[105.14,.35],[105.16,-.52],[105,-1.03],[104.67,-1.24]];
 const pattani=[101.29,7.05];
 const makeLegs=gulf=>[
  ['linyi','link',['luzon','quay',[121.59,18.46]]],
  ['linyi','sea',[[121.59,18.46],[121.34,18.81],[120.68,18.87],[119.99,18.67],[116.1,17.43],[111.6,16.62],[109.1,16.14],[108.55,15.98]]],
  ['linyi','link',[[108.55,15.98],'linyi']],
  ['funan','sea',[[108.55,15.98],[109.05,15.24],[109.5,14.17],[109.72,12.62],[109.4,11.59],[108.52,10.75],[107.1,10.01],[106.49,9.12],[105.3,8.27],[104.55,8.38],[104.43,9.36],[104.9,10.06]]],
  ['funan','link',[[104.9,10.06],'oceo','funan']],
  ...gulf?[
   ['jinlin','sea',[[104.9,10.06],[104.53,9.89],[103.87,10.19],[103.16,10.63],[102.8,11.23],[102.38,11.68],[101.89,12.12],[101.13,12.33],[100.64,12.62],[100.53,13.11],[100.31,13.41]]],
   ['jinlin','link',[[100.31,13.41],[100.17,13.58],'jinlin']],
   ['dunxun','sea',[[100.31,13.41],[100.29,12.88],[100.22,12.36],[100.09,11.87],[99.82,11.36],[99.59,10.92],[99.55,10.5]]]
  ]:[['dunxun','sea',[[104.9,10.06],[104.53,9.89],[103.24,10.06],[101.3,10.28],[99.55,10.5]]]],
  ['dunxun','link',[[99.55,10.5],'dunxun']],
  ['panpan','sea',[[99.55,10.5],[99.58,10.12],[99.79,9.66],[99.55,9.45]]],
  ['panpan','link',[[99.55,9.45],'panpan']],
  ...gulf?[
   ['langyaxiu','sea',[...downCoast,pattani]],
   ['langyaxiu','link',[pattani,'langyaxiu']],
   ['sidiao','sea',[pattani,...toSumatra]]
  ]:[['sidiao','sea',[...downCoast,...toSumatra]]],
  ['sidiao','link',[[104.67,-1.24],'sidiao']],
  ['yediao','sea',[[104.67,-1.24],[105.19,-1.18],[105.97,-1.24],[106.47,-1.66],[106.94,-2.32],[107.07,-2.96],[106.98,-3.48],[106.79,-4.37],[107.12,-5.72]]],
  ['yediao','link',[[107.12,-5.72],'yediao']],
  ['pyu','link',['dunxun',[98.29,10.35]]],
  ['pyu','sea',[[98.29,10.35],[97.95,10.39],[97.54,11.01],[97.18,12.59],[97.21,14.1],[96.99,15.48],[96.32,16.11]]],
  ['pyu','link',[[96.32,16.11],[95.54,16.89],[95.26,17.89],'ksetra','pyu']],
  ['shan','link',['pyu',[95.72,21.35],'halin','shan']]
 ];
 const legs=makeLegs(false),gulfLegs=makeLegs(true);
 function voyageLines(project,focus,includeApproach=true,stops=gulfStops){
  const positions=new Map(root.GameHistoricalPlaces.map(r=>[r.id,r.ll]));
  const coordinates=p=>extent().inverse(extent().fromBase(p));
  positions.set('quay',coordinates(root.GameMapGeography.paths['1141 697:1127 923'].at(-1)));
  const line=(key,type,coords)=>{
   const d=coords.map(p=>project(...(typeof p==='string'?positions.get(p):p)).map(v=>v.toFixed(2)).join(',')).join(' L');
   return '<path data-embassy-leg="'+key+'" class="'+type+(key===focus?' current':'')+'" d="M'+d+'"/>';
  };
  const approach=includeApproach?['1142 512:1183 537','1183 537:1203 533','1203 533:1155 587',
   '1155 587:1117 635','1117 635:1141 697','1141 697:1127 923'].map((key,i)=>
    line('luzon',i?'sea':'link',root.GameMapGeography.paths[key].map(coordinates))).join(''):'';
  return '<g class="embassy-lines" pointer-events="none">'+approach+(stops===originalStops?legs:gulfLegs).map(p=>line(...p)).join('')+'</g>';
 }
 const colors=['#269f99','#dc8160','#b8ad46','#53a6df','#b687c1','#62b580','#e2a54e','#d27192'];
 // Historical polities keep their own colors when the Wa hypothesis changes.
 // Commandery colors below remain administrative, independent of ownership.
 const polities=Object.freeze({
  yueban:'#59510b',wusun:'#f8d28d',cheshi:'#d65e86',shule:'#bf76f8',qiuci:'#9114f8',
  yanqi:'#0bf40b',xiyu:'#1211a0',yutian:'#a08e0c',wucha:'#86246d',shanshan:'#0b95e8',
  gaya:'#9eace2',tsushima:'#0bae0b',iki:'#f30bf6',matsura:'#0b3533',ito:'#d7f70e',
  na:'#0b0bfe',fumi:'#cf180b',yamatai:'#f28126',kuna:'#0bf0cc',toma:'#620bb0',
  funan:'#f890cc',linyi:'#2467ac',shan:'#8a78ae',pyu:'#770b0b',jinlin:'#318345',
  dunxun:'#441d5f',panpan:'#b9c30b',langyaxiu:'#c30ba3',yediao:'#0bbcb4',sidiao:'#946553'
 });
 const placeColor=(r,i)=>polities[r.id]||colors[(i*5+Math.floor(i/7))%colors.length];
 const highlights=new Set(['jingzhao','henan','danyang','shujun','jiaozhi','liaodong','wei','changsha','dunhuang','jianan','jiuzhen','luzon','guonei','zhuya','yizhou']);
 const names={W:'魏',U:'吳',S:'蜀',H:'漢末・三國'};
 const frames={core:[111.7,33.5,26,18],west:[85,41.6,26,12],wa:[133.4,33.7,11,5.5],
  northKyushu:[130.3,33.46,2.8,1.85],south:[102.5,12.8,19,26],islands:[109,-2.8,22,14],
  embassy:[108.9,12.2,31,40],jiao:[107,20.3,10,7]};
 // Keep the whole atlas (including Java and the West) in the same LAEA
 // used on the campaign board. Reproject the two rasters only on request.
 const extent=()=>root.GameMapExtent;
 let equalAtlas;
 // The historical overlays and their land stencil remain independent of owners.
 const chartAsset=file=>file||!root.GameMapLandscape?.surveySource?extent().asset(file):
  root.GameMapLandscape.surveySource(document.querySelector('#world-map')?.dataset.mapMonth,1);
 async function reproject(){
  const {equalArea,fromBase,inverse}=extent();
  const sourceUrl=chartAsset();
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
   img.crossOrigin='anonymous';
   img.src=file?chartAsset(file):sourceUrl;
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
  return {sourceUrl,width,height,project,path,asset:file=>file?land:map};
 }
 function open(t,initialSite,view=null,region='core',theoryId='K',showSeats=false,stops=gulfStops){
  if(document.getElementById('history-map'))return;
  const {project,width,height,path=d=>d}=view||extent();
  const asset=view?.asset||chartAsset;
  const dialog=document.createElement('dialog');
  dialog.id='history-map';
  // Preserve historical proper names such as 吉野里 through OpenCC.
  dialog.dataset.l10nNative=t('zh-Hant','ja');
  dialog.setAttribute('aria-labelledby','history-title');
  const title=t('三國史圖','三国史図');
  const regions={embassy:t('使團航線','使節航路'),core:t('中原與諸郡','中原と諸郡'),west:t('西域','西域'),jiao:t('交州','交州'),wa:t('倭地','倭の諸国'),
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
    <g id="embassy-overlay"></g>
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
  const epoch=root.GameMapRegistration?.epoch;
  const dated=epoch&&root.GameMapChronology?.seats(epoch);
  const cursor=Number(document.querySelector('#world-map')?.dataset.diannongDate);
  const records=root.GameHistoricalPlaces.map((r,i)=>{
   if(r.id==='yanqi'){
    r={...r,seat:'南河城',locality:t('《後漢書》作南河城，《漢書》作員渠城。城址推定。','『後漢書』では南河城、『漢書』では員渠城。位置は推定。')};
   }
   if(cursor&&r.id==='piling'){
    const name=cursor>=31101?'晉陵郡':cursor>=28101?'毗陵郡':cursor>=23401?'毗陵典農校尉':'毗陵縣';
    r={...r,name,seat:cursor>=31101?'晉陵':'毗陵',locality:cursor>=23401&&cursor<28101?
     t('治毗陵縣，領毗陵、武進、雲陽','毘陵県を治所とし、毘陵・武進・雲陽を管轄'):t('今江蘇常州','現在の江蘇省常州')};
   }
   if(cursor&&r.id==='xiangcheng'){
    const name=cursor>=26401?'襄城郡':cursor>=19610?'襄城典農中郎將':'襄城縣';
    r={...r,name,locality:cursor>=26401?t('治襄城，領襄城、定陵、昆陽、舞陽、父城、郟、繁昌','襄城を治所とし、襄城・定陵・昆陽・舞陽・父城・郟・繁昌を管轄'):t('潁川郡 · 今河南襄城','潁川郡 · 現在の河南省襄城')};
   }
   const station=r.id==='xiyu'&&epoch&&!root.GameMapRegistration?.gis?.legacyStation&&root.GameSurveyView?.station?.(epoch);
   const entry=station?[station.site[1]+'～',...station.ll]:r.region==='C'&&dated?.[r.id];
   if(entry){
    const [seat,lon,lat]=entry;
    r={...r,seat:seat.replace('～',''),source:seat.endsWith('～')?'H?':'H',
     locality:t('劇本開局 · ','シナリオ開始 · ')+Math.floor(epoch/100)+'年',ll:[lon,lat],dated:true};
   }
   const [x,y]=project(...r.ll);
   return {...r,x,y,color:placeColor(r,i)};
  });
  const groups=[['X',t('西域','西域')],['WKQ',t('倭地及渡海口','倭と海峡')],['FLBIT',t('南海諸國','南海諸国')],['C',t('戰役地名','戦役地名')],['A',t('補錄郡縣','補録郡県')]];
  const home=t('選取地區或城點查看古治與定位依據。州屬與郡界為跨時期概繪。','地名を選んで治所と位置の根拠を確認。州・郡界は異なる時期を含む概略図です。');
  let nav,selected,sites,lastScale,seatNames=false;
  const route=find('#embassy-overlay'),legend=find('footer small'),normal=legend.textContent;
  let sailing=false;
  function showRoute(enabled,focus){
   sailing=enabled;
   route.innerHTML=enabled?voyageLines(project,focus,true,stops):'';
   legend.textContent=enabled?t('金線　推演航道　┄　水陸接駁','金線　推定航路　┄　水陸の連絡路'):normal;
  }
  const aliases={jinlin:'金陳',langyaxiu:'狼牙修'};
  const caption=r=>seatNames||!r.d?r.seat:r.name;
  function describe(r){
   list.value=r?.id||'';
   if(!r){
    info.textContent=sailing?t('227–230 · 朱應、康泰出使南海　選取站點查看史料與推演。','227–230年 · 朱応と康泰の南海行　地点を選ぶと史料と推定が表示されます。'):home;
    return;
   }
   const site=({oceo:'funan',halin:'pyu',ksetra:'pyu'})[r.id]||r.id;
   const stop=embassy['southern_'+site];
   if(sailing){
    showRoute(true,site);
    if(stop){
     const extra=!stops.includes(site)?t('舊檔航線未經此地。','旧航路には含まれません。'):'';
     info.innerHTML='<strong>'+r.name+'　'+r.seat+'</strong><span>'+extra+t(...stop.note)+'</span>';
     return;
    }
   }
   const [lon,lat]=r.ll,code=r.source[0];
   const source=r.dated?t('分期參照點','時期別の参考地点'):'CA'.includes(r.region)?(code==='P'?t('遊戲代用點','ゲーム上の位置'):
    names[code]+t(' · 治所約址',' · 治所の概位')):t('區域推定','推定範囲');
   const qualifier=r.source.endsWith('?')?t(' · 存疑',' · 異説あり'):'';
   const province=root.GameMapAdministration.provinces[r.id];
   info.innerHTML=`<strong>${province?province+' · ':''}${r.name}　${r.seat}</strong> <span>${r.locality}</span>
    <span>${source}${qualifier}</span><span>${lon.toFixed(2)}°E　${Math.abs(lat).toFixed(2)}°${lat<0?'S':'N'}</span>`;
  }
  function build(){
   sites=records.filter(r=>r.region!==(theory.value==='K'?'Q':'K'));
   list.innerHTML=`<option value="">${t('查找郡國 · 古治','郡国・地名検索')}</option>`+groups.map(([keys,name])=>
    `<optgroup label="${name}">${sites.filter(r=>keys.includes(r.region)).map(r=>`<option value="${r.id}">${r.name}${aliases[r.id]?'（'+aliases[r.id]+'）':''} · ${r.seat}</option>`).join('')}</optgroup>`).join('');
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
    r.priority=highlights.has(r.id)||'KQX'.includes(r.region)||gulfStops.includes(r.id);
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
   if(sailing)visible.sort((a,b)=>Number(b.r===selected)-Number(a.r===selected)||
    Number('FLBIT'.includes(b.r.region))-Number('FLBIT'.includes(a.r.region)));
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
   area.value=sailing?'embassy':'';
   const span='WKQ'.includes(r.region)?2.8:'CA'.includes(r.region)?6:10;
   nav.focus(r.x,r.y,Math.max(nav.snapshot().zoom,fit(span,span*.85)));
  }
  function fit(lon,lat){
   return Math.max(width/svg.clientWidth,height/svg.clientHeight)*
    Math.min(svg.clientWidth/(lon*26),svg.clientHeight/(lat*30));
  }
  function frame(key){
   showRoute(key==='embassy');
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
    if(!view&&equalAtlas?.sourceUrl!==chartAsset())equalAtlas=await reproject();
    if(!dialog.open)return;
    const id=selected?.id,zone=area.value||'core',variant=theory.value;
    dialog.onclose=null;
    dialog.close();nav.destroy();dialog.remove();
    open(t,id,view?null:equalAtlas,zone,variant,seatNames,stops);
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
 function openEmbassy(t,record,site){
  open(t,site,null,'embassy','K',false,itinerary(record));
 }
 root.GameMapHistory=Object.freeze({open,openEmbassy,embassy,itinerary,voyageLines,placeColor});
})(globalThis);
