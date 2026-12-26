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
 const symbol=(key,prefix,w,h,y)=>{
  const file='/assets/regional/'+prefix+'-'+key+'.webp';
  const grades=prefix==='town'?['outpost','normal','large','giant'].map((tier,i)=>
    '<g id="town-'+key+'-'+tier+'"><use href="#town-'+key+'" transform="scale('+(i+3)/4+')"/></g>').join(''):'';
  return grades+'<g id="'+prefix+'-'+key+'"><image class="fort-art" width="'+w+'" height="'+h+'" x="'+(-w/2)+'" y="'+y+'" href="'+(root.GamePaths?.asset(file)||file)+'"/></g>';
 };
 root.RegionalArt=Object.freeze({
  town:id=>towns.get(id),port:id=>ports.get(id.split('@')[0]),
  townSymbols:()=>Object.keys(settlement).map(k=>symbol(k,'town',24,24,-12)).join(''),
  portSymbols:()=>Object.keys(landing).map(k=>symbol(k,'port',100,100,-69)).join('')
 });
})(globalThis);
