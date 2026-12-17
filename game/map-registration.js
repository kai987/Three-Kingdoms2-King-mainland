/* Map 2.8. Only the displayed coordinates change. Saved positions, route
 * lengths, campaign timing, ports and their navigation paths stay canonical. */
'use strict';
(function(root){
 const pins={
  hedong:[[657,385],[650,308]],
  henei:[[666,301],[732,306]],
  xiangyang:[[764,403],[707,437]],
  yunzhong:[[688,123],[656,54]],
  jianping:[[592,536],[580,468]],
  guangwei:[[388,292],[394,311]],
  xihe:[[670,234],[698,212]],
  xiangdong:[[772,656],[716,649]],
  leping:[[747,225],[764,190]],
  hepu:[[552,829],[550,807]],
  leling:[[940,227],[975,201]],
  lean:[[1005,259],[1000,209]],
  pingyuan:[[918,202],[906,210]],
  zhao:[[780,218],[785,225]],
  yizhou:[[1140,703],[1133,699]],
  zhuya:[[565,885],[568,882]],
  luzon:[[1145,949],[1158,933]],
  yiling:[[614,487],[619,478]],
  chengyang:[[1052,300],[1051,298]],
  qinghe:[[873,245],[876,238]],
  wuling:[[660,545],[656,548]],
  xiapi:[[996,351],[998,348]],
  wenshan:[[173,454],[170,454]]
 };
 const anchors=new Map();
 for(const [id,[before,after]] of Object.entries(pins)){
  anchors.set(before.join(' '),id);
  anchors.set(after.join(' '),id);
 }
 function position(city){
  const pin=pins[city.id];
  return pin&&city.position[0]===pin[0][0]&&city.position[1]===pin[0][1]?pin[1]:city.position;
 }

 // Key by both ends of an existing stroke. Keep branches and junctions fixed.
 // A single quadratic control point works in both directions of traversal.
 const bends={
  '638 363:hedong':[634,327], 'hedong:695 346':[679,327],
  '642 321:henei':[670,289], 'henei:682 322':[704,303],
  '709 400:xiangyang':[699,423], '748 436:xiangyang':[730,445],
  'xiangyang:835 410':[781,398], '776 351:xiangyang':[766,393],
  '690 273:hedong':[654,280], '827 340:henei':[785,315],
  'hedong:657 325':[654,314], 'henei:710 316':[718,305],
  'xiangyang:763 432':[737,430], 'jianping:592 503':[582,493],
  'yiling:jianping':[601,481], 'jianping:555 476':[568,468],
  '716 623:xiangdong':[721,636], 'xiangdong:730 671':[727,655],
  'xiangdong:687 643':[700,651],
  '1010 233:lean':[1004,224], '972 263:lean':[988,248],
  'pingyuan:leling':[940,207], '973 227:leling':[980,219],
  'qinghe:pingyuan':[890,229], 'pingyuan:932 218':[919,210],
  '922 254:pingyuan':[925,229], '891.5 163.5:pingyuan':[909,185],
  'pingyuan:925.5 172':[922,194], '696 248:xihe':[692,233],
  '569 56:yunzhong':[621,68], 'hepu:532 844':[540,819]
 };
 function stroke(d,arriving){
  const pair=/^M([\d.]+ [\d.]+).*L([\d.]+ [\d.]+)$/.exec(d);
  if(!pair)return d;
  const a=anchors.get(pair[1]),b=anchors.get(pair[2]);
  if(!a&&!b)return d;
  const start=a?pins[a][1].join(' '):pair[1],end=b?pins[b][1].join(' '):pair[2];
  // The old Qinghe pier was directly under the castle. The river stays put.
  if(a==='qinghe'||b==='qinghe'){
   if(a===b){
    if(pair[1]!==pair[2])return d;
    return arriving?'M873 245L876 238':'M876 238L873 245';
   }
   if([pair[1],pair[2]].some(p=>p==='825 273'||p==='932 218'))return d;
  }
  const key=a||start,last=b||end;
  if(key==='yunzhong'&&last==='738 101')return 'M656 54Q680 77 694 114Q700 120 706 120Q720 123 738 101';
  if(last==='yunzhong'&&key==='738 101')return 'M738 101Q720 123 706 120Q700 120 694 114Q680 77 656 54';
  const bend=bends[key+':'+last]||bends[last+':'+key];
  if(bend)return 'M'+start+'Q'+bend.join(' ')+' '+end;
  return 'M'+start+d.slice(1+pair[1].length,-pair[2].length)+end;
 }
 function path(d,to){
  return d.split(/(?=M)/).map((piece,i)=>stroke(piece,i>0||to==='qinghe')).join('');
 }

 // Broad administrative divides, compared with CCTS ad0262. These raise
 // crossing costs only for the territory renderer, never for the pathfinder.
 const divides=[
  [[620,288],[643,286],[662,291],[679,290],[688,285]], // 平陽、河東
  [[621,327],[654,325],[675,322],[693,318],[713,317],[741,320],[760,316]], // 河南、河內
  [[683,286],[690,298],[686,317]], // 河東、河內
  [[703,286],[722,281],[745,285],[765,275]], // 上黨、河內
  [[552,260],[551,278],[559,292],[555,311],[568,320]], // 北地、馮翊
  [[649,375],[664,387],[675,406],[685,415],[688,429]], // 南鄉、南陽
  [[692,426],[707,423],[732,425],[752,430]], // 襄陽、南陽
  [[185,484],[209,478],[227,482],[240,495],[263,506]], // 蜀、廣漢
  [[179,531],[212,524],[226,530],[246,535]], // 蜀、犍為
  [[915,589],[944,588],[952,595],[978,598]] // 鄱陽、臨川
 ];
 function applyDivides({costs,width,height,step}){
  if(width!==676||height!==512||step!==2)return;
  for(const line of divides)for(let i=1;i<line.length;i++){
   const [x,y]=line[i-1],[u,v]=line[i],length=Math.ceil(Math.hypot(u-x,v-y));
   for(let j=0;j<=length;j++){
    const p=Math.floor((y+(v-y)*j/length)/step)*width+Math.floor((x+(u-x)*j/length)/step);
    if(costs[p])costs[p]=10;
   }
  }
 }
 root.GameMapRegistration=Object.freeze({position,path,applyDivides});
})(globalThis);
