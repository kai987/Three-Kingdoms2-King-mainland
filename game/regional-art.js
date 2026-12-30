// Location, not current owner, determines local architecture. Keys are GIS site IDs.
'use strict';
(function(root){
 const settlement={
  bactria:'balkh emshi termez dalverzin kabul kapisa',
  gandhara:'purusa nagara',taxila:'taxila',
  mathura:'mathura saketa kausambi ujjain',ganges:'pataliputra campa tamralipti',
  oasis:'cheshi shule qiuci yanqi xiyu yutian wucha shanshan',
  southern:'madurai paithan vijayapuri',lanka:'anuradhapura',
  steppe:'yueban wusun danhan east_xianbei khovd orkhon tuul kerulen zhangbei',
  highland:'huangzhong liangshao zhangzhung',taiga:'selenga',
  yayoi:'tsushima iki matsura ito na fumi yamatai kuna toma',
  fortress:'buyeo baekje guonei',samhan:'okjeo dongye mokji saro gaya zhouhu',
  pyu:'pyu halin ksetra',mekong:'funan oceo',cham:'linyi',
  islands:'luzon yizhou yediao sidiao jinlin dunxun panpan langyaxiu',upland:'shan',woodland:'yilou'
 };
 const landing={
  yayoi:settlement.yayoi,samhan:'gaya zhouhu',india:'tamralipti madurai',lanka:'anuradhapura',
  pyu:'ksetra',mekong:'oceo linyi dunxun',islands:'luzon yizhou panpan langyaxiu yediao sidiao'
 };
 const bind=groups=>new Map(Object.entries(groups).flatMap(([key,sites])=>sites.split(' ').map(id=>[id,key])));
 const towns=bind(settlement),ports=bind(landing);
 const silk=['arsacid','sasan','kangju','sogd','dayuan','khwarazm'];
 const distinct=['xiongnu',...silk];
 function culture(id,camp,court){
  if(camp&&id===camp)return 'xiongnu';
  if(id==='merv')return court==='sasan'?'sasan':'arsacid';
  return silk.includes(id)?id:null;
 }
 const tiers=['outpost','normal','large','giant'];
 const symbol=(key,prefix,w,h,y,graded=true)=>{
  const file='/assets/regional/'+prefix+'-'+key+'.webp';
  const grades=prefix==='town'&&graded?tiers.map((tier,i)=>
    '<g id="town-'+key+'-'+tier+'"><use href="#town-'+key+'" transform="scale('+(i+3)/4+')"/></g>').join(''):'';
  return grades+'<g id="'+prefix+'-'+key+'"><image class="fort-art" width="'+w+'" height="'+h+'" x="'+(-w/2)+'" y="'+y+'" href="'+(root.GamePaths?.asset(file)||file)+'"/></g>';
 };
 root.RegionalArt=Object.freeze({
  town:(id,camp,court)=>culture(id,camp,court)??towns.get(id),
  port:(key,mode,camp,court)=>{
   const id=key.split('@')[0];
   const local=culture(id,camp,court);
   return local?local+'-'+(mode==='river'?'river':'sea'):ports.get(id);
  },
  townSymbols:()=>Object.keys(settlement).map(k=>symbol(k,'town',24,24,-12)).join('')+
   distinct.flatMap(k=>tiers.map((tier,i)=>{const size=18+i*6;return symbol(k+'-'+tier,'town',size,size,-size/2,false);})).join(''),
  portSymbols:()=>[...Object.keys(landing),...distinct.flatMap(k=>[k+'-sea',k+'-river'])].map(k=>symbol(k,'port',100,100,-69)).join('')
 });
})(globalThis);
