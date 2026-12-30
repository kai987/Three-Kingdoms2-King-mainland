// Survey layer shared by the reference atlas and playable world.
'use strict';
(function(root){
 const data=root.GameRimData;
 if(!data)return;
 const cameras={
  indus:{x:-19.5,y:666,zoom:4.8},gujarat:{x:-12,y:816,zoom:11},
  punjab:{x:0,y:566,zoom:10},
  kushan:{x:-48,y:466,zoom:17},bactria:{x:-125,y:382,zoom:21},
  selenga:{x:890.5,y:-29.4,zoom:13},baikal:{x:956,y:-92,zoom:6}
 };
 const places={
  indus:['印度河流域','インダス川流域'],gujarat:['古吉拉特 · 卡奇鹽沼','グジャラート・カッチ湿地'],
  punjab:['旁遮普 · 五河','パンジャーブ・五河'],
  kushan:['貴霜 · 犍陀羅','クシャーナ・ガンダーラ'],bactria:['大夏 · 阿姆河','バクトリア・アム川'],
  selenga:['漠北 · 色楞格','漠北・セレンガ'],baikal:['貝加爾湖','バイカル湖']
 };
 const names={
  '569531631':['白沙瓦','プルシャプラ'],'59942':['那揭羅曷','ナガラハーラ'],
  '59885':['喀布爾','カーブル'],'59668':['迦畢試','カピシ'],
  '961886':['縛喝','バルフ'],'961905':['埃姆希丘','エムシ'],
  '971886':['呾蜜','テルメズ'],'971739':['達爾韋爾津','ダルヴェルジン'],
  selenga:['丁令 · 色楞格','丁令・セレンガ'],kebi:['軻比能部','軻比能の部族'],
  khovd:['科布多牧地','ホブド牧地'],orkhon:['鄂爾渾牧地','オルホン牧地'],
  tuul:['土拉牧地','トーラ牧地'],kerulen:['克魯倫牧地','ケルレン牧地']
 };
 function smooth(points){
  let d='M'+points[0].join(' ');
  for(let i=1;i<points.length-1;i++){
   const [x,y]=points[i],[u,v]=points[i+1];
   d+='Q'+x+' '+y+' '+(x+u)/2+' '+(y+v)/2;
  }
  return d+'L'+points.at(-1).join(' ');
 }
 // The route network and crossing mask change together only on an atlas rebuild.
 const links=data.routes.map(([id,type,pts,crossings])=>{
  const trail=type==='trail',path=smooth(pts);
  const bridges=crossings.map(([p,q])=>'<path d="M'+p.join(' ')+'L'+q.join(' ')+'" stroke="#473522" stroke-width="1.05"/>'+
   '<path d="M'+p.join(' ')+'L'+q.join(' ')+'" stroke="#edc490" stroke-width=".72" stroke-dasharray=".12 .06"/>').join('');
  return '<g data-corridor="'+id+'"><path d="'+path+'" fill="none" stroke="#4d361f" stroke-opacity=".55" stroke-width="'+(trail ? .45 : .94)+'"/>'+
   '<path d="'+path+'" fill="none" stroke="#e6c58f" stroke-width="'+(trail ? .30 : .62)+'" '+(trail?'stroke-dasharray="1 .58"':'')+'/>'+bridges+'</g>';
 }).join('');
 const tent='<path d="M-3 1L-2-1 0-2.2 2-1 3 1 0 1.8Z" fill="#f7deb0" stroke="#583817" stroke-width=".23"/>'+
  '<path d="M-2.4-.2Q0 .7 2.4-.2M0-2V0" fill="none" stroke="#98532f" stroke-width=".31"/><path d="M-.6 1.6V.3H.6V1.6Z" fill="#483228"/>';
 const chart=root.GameRimDistricts;
 const camps=new Set(data.markers.filter(([,kind])=>kind==='camp'||kind==='pasture').map(([key])=>chart?.keys[key]));
 const isCamp=id=>camps.has(id);
 const camp=position=>'<use class="fort-walls" href="#rim-camp"'+position+'/>';
 const tents='<defs><g id="rim-camp"><g transform="translate(-7 -4) scale(2.4)">'+tent+'</g>'+
  '<g transform="translate(7 -4) scale(2.4)">'+tent+'</g><g transform="translate(0 3) scale(3.4)">'+tent+'</g>'+
  '<use class="oil-icon" href="#oil-tent" transform="scale(32)"/></g></defs>';
 let prepared;
 function prepare(pack){
  if(!pack||!chart||prepared)return;
  const {cities,anchors}=root.GameMapGeography;
  const project=root.GameMapExtent.equalArea;
  for(const [id,ll] of Object.entries(chart.sites))cities[id]=project(...ll);
  // World pack positions always encode EQC with a 2000 offset. Newly
  // registered towns west of 72 E have negative EQC abscissae.
  for(const {id,position:[x,y]} of pack.cities||[]){
   if(!cities[id])cities[id]=project(...root.GameMapExtent.inverse([x-2000,y]));
  }
  // Western longitudes are to the left of the original 2000 namespace.
  const western=id=>chart.sites[id]||root.GameSilkRoad?.sites[id];
  for(const row of pack.regional_roads)if(western(row.from)||western(row.to)){
   for(const {points} of row.draw)for(const [x,y] of points)if(x<2000){
    anchors[x+' '+y]=project(72+(x-2000)/26,50-y/30);
   }
  }
  prepared=true;
 }
 function layer(t,playable=false){
  const marks=data.markers.map(([id,type,x,y])=>{
   const title=t(...names[id]),w=title.length*3.18+3;
   const local=root.RegionalArt?.town(chart?.keys[id]);
   const icon=local?'<use transform="scale(.225)" href="#town-'+local+'"/>':type==='pasture'?'<g transform="scale(.75)">'+tent+'</g>':type==='camp'?
    '<g transform="translate(-2 -1) scale(.65)">'+tent+'</g><g transform="translate(1 .5)">'+tent+'</g>':
    '<use transform="scale(.225)" href="#fort-'+type+'"/>';
   const labelY=id==='59885'||id==='961886'?6:-6;
   return '<g data-rim-site="'+id+'" transform="translate('+x+' '+y+')">'+icon+
    '<g class="rim-label" transform="translate(0 '+labelY+')"><rect x="'+(-w/2)+'" y="-2.65" width="'+w+'" height="5.3" fill="#113630" stroke="#f1ce88" stroke-width=".23" rx=".8"/>'+
    '<text text-anchor="middle" y="1.06" fill="#fff1c9">'+title+'</text></g></g>';
  }).join('');
  const regions=[[-102,330,'大夏','バクトリア'],[-60,560,'犍陀羅','ガンダーラ'],
   [925,-146,'貝加爾湖','バイカル湖'],[846,-44,'色楞格','セレンガ']].map(([x,y,zh,ja])=>
    '<text x="'+x+'" y="'+y+'" fill="#ffeaba" stroke="#112825" stroke-width="4" paint-order="stroke" text-anchor="middle">'+t(zh,ja)+'</text>').join('');
  return '<g id="map-rim" data-playable="'+Number(playable)+'" pointer-events="none" stroke-linejoin="round" stroke-linecap="round">'+links+(playable?tents:marks)+'<g class="rim-regions">'+regions+'</g></g>';
 }
 function options(stage,t){
  const menu=stage.querySelector('#map-landmark');
  if(!menu||!stage.querySelector('[data-rim]'))return;
  for(const [id,pair] of Object.entries(places))menu.add(new Option(t(...pair),id));
  return menu;
 }
 function bind(stage,t,focus){
  const menu=options(stage,t);
  if(!menu)return;
  const original=menu.onchange;
  menu.onchange=function(){
   const point=cameras[menu.value];
   if(!point)return original?.call(menu);
   focus(point.x,point.y,point.zoom);
   menu.value='';
  };
 }
 function language(stage,locale){
  const t=(zh,ja)=>locale==='ja'?ja:zh;
  const group=stage.querySelector('#map-rim');
  if(group&&options(stage,t))group.outerHTML=layer(t,group.dataset.playable==='1');
 }
 root.GameMapRim={bounds:{x:-312,y:-300,width:2184,height:2100},cameras,layer,bind,language,smooth,prepare,isCamp,camp};
})(globalThis);
