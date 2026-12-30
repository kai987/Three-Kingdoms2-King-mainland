/* Map 2.10. Only the displayed coordinates change. Saved positions, route
 * lengths, campaign timing, ports and their navigation paths stay canonical. */
'use strict';
(function(root){
 const pins={
  guangling:[[1097,387],[1066,386]],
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
  leling:[[940,227],[974,212]],
  lean:[[1005,259],[1000,209]],
  pingyuan:[[918,202],[906,210]],
  zhao:[[780,218],[785,225]],
  yizhou:[[1140,703],[1145,707]],
  zhuya:[[565,885],[607,927]],
  nanhai:[[741,775],[739,754]],
  luzon:[[1145,949],[1152,933]],
  yiling:[[614,487],[619,478]],
  chengyang:[[1052,300],[1051,298]],
  qinghe:[[873,245],[876,238]],
  wuling:[[660,545],[656,548]],
  xiapi:[[996,351],[998,345]],
  dai:[[808,100],[807,97]],
  xinxing:[[741,141],[737,140]],
  guangping:[[829,243],[825,241]],
  zhangwu:[[918,134],[921,133]],
  julu:[[826,210],[828,210]],
  anping:[[860,181],[859,179]],
  bohai:[[951,191],[948,182]],
  ruyin:[[876,392],[877,387]],
  nanyang:[[709,400],[712,400]],
  pengcheng:[[949,335],[958,337]],
  chaisang:[[892,552],[900,552]],
  wuchang:[[857,474],[854,484]],
  jinan:[[973,227],[964,237]],
  liang:[[860,340],[872,338]],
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
  'nanyang:xiangyang':[699,423], '748 436:xiangyang':[730,445],
  'xiangyang:835 410':[781,398], '776 351:xiangyang':[766,393],
  '690 273:hedong':[654,280], '827 340:henei':[785,315],
  'hedong:657 325':[654,314], 'henei:710 316':[718,305],
  'xiangyang:763 432':[737,430], 'jianping:592 503':[582,493],
  'yiling:jianping':[601,481], 'jianping:555 476':[568,468],
  '716 623:xiangdong':[721,636], 'xiangdong:730 671':[727,655],
  'xiangdong:687 643':[700,651],
  '1010 233:lean':[1004,224], '972 263:lean':[988,248],
  'pingyuan:leling':[940,207], 'jinan:leling':[970,224],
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
 // Canonical junctions shared with old orders, mapped to their respective
 // banks. The north route turns at Hedong instead of revisiting the south bank.
 const forks={'638 363':'643 334','642 321':'664 305','682 322':'698 310'};
 const ends=/^M([\d.]+ [\d.]+).*?[LQ ]([\d.]+ [\d.]+)$/;
 function endpoints(d){
  const m=ends.exec(d);
  if(!m)return null;
  return [m[1],m[2]];
 }
 function series(points){
  const n=points.length;
  let d='M'+points[0].join(' ');
  if(n>2)d+='L'+((points[0][0]+points[1][0])/2)+' '+((points[0][1]+points[1][1])/2);
  for(let i=1;i<n-1;i++){
   const [x,y]=points[i],[u,v]=points[i+1];
   d+='Q'+x+' '+y+' '+((x+u)/2)+' '+((y+v)/2);
  }
  return d+'L'+points[n-1].join(' ');
 }
 // Signed reach IDs give the same chart to fleet previews and the
 // background. Only the background suppresses already painted reaches.
 function seaPath(d,seen){
  const atlas=root.GameMapSeaLanes,pair=endpoints(d);
  if(!atlas||!pair)return null;
  const [a,b]=pair;
  let links=atlas.refs[a+':'+b];
  if(!links)links=atlas.refs[b+':'+a]?.slice().reverse().map(i=>-i);
  if(!links)return null;
  return links.map(index=>{
   const id=Math.abs(index);
   if(seen?.has(id))return '';
   seen?.add(id);
   const points=atlas.paths[id-1];
   return series(index>0?points:points.slice().reverse());
  }).join('');
 }
 // Published campaigns retain the canonical port and travel time. Move
 // each visual endpoint on both sides of the sea/land transfer.
 const harbours={'1112 208':'1113 205','1048 233':'1047 229','1283 201':'1283 203','552 868':'567 921','1120 688':'1141 697','1134 925':'1127 923',
   '796 824':'743 779','716 852':'709 835','532 844':'532 842','452 876':'419 871','451 879':'419 871',
   '1148 568':'1151 569','1188 536':'1183 537','1189 537':'1183 537',
   '400 908':'389 907','436 996':'429 1009','1071 691':'1063 683','763 432':'710 426',
   '1176 428':'1154 431','1177 429':'1154 431',
   '1093 397':'1064 397','1089 406':'1067 403','1145 427':'1105 409'};
 function project(piece,arriving){
  const pair0=endpoints(piece),rivers=root.GameMapRivers;
  const sea=seaPath(piece);
  if(sea!==null)return sea;
  if(pair0&&rivers){
   const [from,to]=pair0;
   const line=rivers[from+':'+to],back=rivers[to+':'+from];
   if(line||back)return 'M'+(line||back.slice().reverse()).map(p=>p.join(' ')).join('L');
  }
  const pier=piece.replace(/^M([\d.]+ [\d.]+)(?=[LQ])|L([\d.]+ [\d.]+)$/g,
   (match,first,last)=>harbours[first||last]?match[0]+harbours[first||last]:match);
  const base=stroke(pier,arriving),pair=endpoints(base);
  if(!pair)return base;
  const [a,b]=pair;
  const south='638 363',north='642 321';
  const start=a===south&&b===north?'650 308':forks[a]||a;
  const end=b===south&&a===north?'650 308':forks[b]||b;
  const roads=root.GameMapCorridors;
  const forward=roads?.[start+':'+end],back=roads?.[end+':'+start];
  if(forward||back)return series(forward||back.slice().reverse());
  if(start!==a||end!==b)return 'M'+start+'L'+end;
  return base;
 }
 function path(d,to){
  const pieces=d.split(/(?=M)/);
  return pieces.map((piece,i)=>{
   const pair=endpoints(piece);
   if(pair&&pair.includes('657 385')&&pair.includes('638 363')&&
      [pieces[i-1],pieces[i+1]].some(s=>s&&endpoints(s)?.includes('642 321')))return '';
   return project(piece,i>0||to==='qinghe');
  }).join('');
 }

 // These four old brush strokes have no matching land leg. The remaining
 // multi-leg trunks are split at the same waypoints as the route compiler.
 const unused=new Set(['370 442:382 438','855 389:880 330','896.5 319:904.5 289','949.5 389.5:958.5 323']);
 const splits={'420 341:434 270':'402 300.72','733 266:752 196':'736 232.047715405016',
  '1050 427:1142 456':'1094 448'};
 function bed(d){
  return d.split(/(?=M)/).map(piece=>{
   const pair=endpoints(piece),key=pair.slice().sort().join(':');
   if(unused.has(key))return '';
   const mid=splits[key];
   if(mid)return path('M'+pair[0]+'L'+mid+'M'+mid+'L'+pair[1]);
   return path(piece);
  }).join('');
 }

 // Broad administrative divides, compared with CCTS ad0262. These raise
 // crossing costs only for the territory renderer, never for the pathfinder.
 const divides=[
  // Reference-map divisions registered to local valleys and watershed saddles.
  [[72,44],[66,65],[76,85],[62,106],[79,132],[73,154]], // 敦煌、酒泉
  [[167,48],[157,70],[163,98],[151,118],[162,145]],
  [[210,138],[225,158],[251,164],[273,153],[300,158],[343,146]],
  [[306,177],[292,205],[278,223],[288,251],[310,264]],
  [[317,378],[356,372],[393,385],[429,373],[466,381],[503,375],[544,387]], // 秦嶺
  [[126,437],[159,425],[208,452],[240,439],[282,447]],
  [[253,500],[283,508],[319,496],[359,514],[393,508]],
  [[285,609],[325,600],[371,614],[405,604],[439,620]],
  [[763,133],[770,161],[757,186],[770,212],[755,246],[766,270]], // 太行
  [[845,112],[865,126],[895,119],[916,124],[957,113]],
  [[921,175],[928,198],[906,217],[892,244],[908,258]],
  [[1090,44],[1081,65],[1088,92],[1076,113],[1094,129]],
  [[1236,81],[1245,99],[1267,112],[1280,100],[1312,115]],
  [[960,247],[983,255],[1002,247],[1025,270],[1050,263]],
  [[931,285],[933,303],[949,321],[973,320],[992,332],[1014,320]],
  [[864,320],[850,333],[854,348],[873,357],[863,377]],
  [[920,327],[933,344],[920,367],[926,381]],
  [[973,339],[981,365],[995,377],[972,401],[965,423]],
  [[1031,334],[1026,356],[1036,368],[1058,382]],
  [[756,422],[794,433],[821,426],[852,437],[878,450],[904,437],[927,442]],
  [[1010,415],[1037,431],[1075,424],[1096,441],[1120,434]],
  [[1034,486],[1068,481],[1089,493],[1115,482],[1140,490]],
  [[589,524],[617,536],[651,521],[677,527],[694,519]],
  [[729,468],[751,478],[744,502],[763,522],[752,548]],
  [[776,569],[789,595],[773,618],[790,650],[779,681]],
  [[969,511],[998,528],[989,556],[1004,572],[992,603],[1000,630],[978,675]], // 武夷
  [[1042,574],[1077,580],[1103,566],[1126,591],[1154,586]],
  [[604,679],[639,689],[670,678],[714,707],[753,697],[793,717],[835,705],[860,721]],
  [[825,729],[868,713],[912,722],[944,713],[962,739]], // 南海、建安
  [[691,752],[682,775],[690,793],[672,808],[679,834]],
  [[473,787],[482,807],[463,836],[474,860]],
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
    if(costs[p]&&costs[p]!==3)costs[p]=10;
   }
  }
 }
 // Build once per atlas. Labels query a rectangle in constant time, even
 // when the camera changes scale. A replaced atlas invalidates the sums.
 let source,totals;
 function labelCost([l,t,r,b]){
  const data=root.GameMapLabelCosts;
  if(!data)return 0;
  const {width,height,step}=data,stride=width+1;
  if(source!==data){
   const sums=new Uint32Array(stride*(height+1));
   let i=0;
   for(const run of atob(data.runs)){
    const code=run.charCodeAt(0);
    for(let j=0;j<=(code&15);j++,i++){
     const k=i+Math.floor(i/width)+stride+1;
     sums[k]=(code>>4)+sums[k-1]+sums[k-stride]-sums[k-stride-1];
    }
   }
   if(i!==width*height)throw Error('Label atlas length mismatch');
   totals=sums;
   source=data;
  }
  const x=Math.max(0,Math.floor(l/step)),u=Math.min(width,Math.ceil(r/step));
  const y=Math.max(0,Math.floor(t/step)),v=Math.min(height,Math.ceil(b/step));
  return u>x&&v>y?(totals[v*stride+u]-totals[v*stride+x]-totals[y*stride+u]+totals[y*stride+x])/((u-x)*(v-y)):0;
 }
 root.GameMapRegistration=Object.freeze({position,path,seaPath,bed,divides,applyDivides,labelCost});
})(globalThis);
