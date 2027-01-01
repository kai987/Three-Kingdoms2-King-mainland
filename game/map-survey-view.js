/* The survey stores each interface once in 1/32 world units. Signed arc
 * references orient both adjacent fills. Never fit a faction outline separately. */
'use strict';
(function(root){
 // One additive edition for the survey and runtime. Older campaigns still
 // filter by their own active cities, routes and owners.
 function registerIsland(data,atlas,island){
  if(!island||!data||!atlas||data.ports[island.port])return;
  const {site,port,pier,access,path,trip,arc,area,runs}=island;
  const ring=atlas.arcs.push(arc);
  const shape=atlas.shapes.push([[[ring]],area,runs])-1;
  const road=data.roads.push(access)-1;
  data.ports[port]=pier;
  data.paths[trip.id]=path;
  data.voyages.push(trip);
  for(const [epoch,entry] of Object.entries(data.dates)){
   entry.sites.zhouhu=[...site,{...entry.sites.gaya[3],normal:[0,0,.62]}];
   entry.roads.push(road);
   atlas.dates[epoch].zhouhu=shape;
  }
 }
 function registerRegion(data,atlas,region,anchor){
  if(!region||!data||!atlas||atlas.dates['20810'][anchor]!=null)return;
  if(atlas.arcs.length!==region.base)throw new Error('Incompatible regional survey: '+anchor);
  atlas.arcs.push(...region.arcs);
  if(root.GameBorderCurves)Object.assign(root.GameBorderCurves,region.curves);
  const shapes=Object.entries(region.shapes).map(([id,shape])=>[id,atlas.shapes.push(shape)-1]);
  const roads=region.roads.map(road=>data.roads.push(road)-1);
  for(const [epoch,entry] of Object.entries(data.dates)){
   for(const [id,index] of shapes)atlas.dates[epoch][id]=index;
   Object.assign(entry.sites,region.sites);
   entry.roads.push(...roads);
  }
 }
 registerIsland(root.GameGISData,root.GameMapSurvey,root.GameZhouhu);
 registerRegion(root.GameGISData,root.GameMapSurvey,root.GameIndia,'ujjain');
 registerRegion(root.GameGISData,root.GameMapSurvey,root.GameSilkRoad,'merv');

 // The coastal edition addresses original arc ids and local additions. Append
 // after optional regions so a regional atlas never changes another's offset.
 function registerShores(data,atlas,edition,coast){
  if(!data||!atlas||!edition||atlas.shoreEdition===edition)return;
  const {base,arcs,shapes,service}=edition;
  const offset=atlas.arcs.length-base;
  const id=n=>n>base?n+offset:n;
  for(const [key,points] of Object.entries(arcs)){
   const k=id(+key);
   atlas.arcs[k-1]=points;
   // Never reuse a prior spline, even if its two endpoints are unchanged.
   if(root.GameBorderCurves)delete root.GameBorderCurves[k];
   if(root.GameBorderCurves&&edition.curves?.[key])root.GameBorderCurves[k]=edition.curves[key];
  }
  for(const [index,[rings,area,runs]] of Object.entries(shapes)){
   atlas.shapes[index]=[rings.map(r=>r.map(n=>Math.sign(n)*id(Math.abs(n)))),area,runs];
  }
  atlas.shoreEdition=edition;
  const {port,pier,access,path,trip,shared}=service;
  if(!data.ports[trip.stops[1]]||data.ports[port])return;
  data.ports[port]=pier;
  data.paths[trip.id]=path;
  data.voyages.push(trip);
  const index=data.roads.push(access)-1;
  for(const row of Object.values(data.dates))row.roads.push(index);
  // Both services use the last approach. Preserve a complete independent
  // voyage when either route is hidden, including in pre-v13 saves.
  const other=coast?.refs['gaya:zhouhu:sea'];
  if(other){
   const last=coast.lanes[other.at(-1)-1];
   const trunk=coast.lanes.push(last.slice(-shared));
   coast.lanes[other.at(-1)-1]=last.slice(0,1-shared);
   other.push(trunk);
   coast.refs[trip.id]=[coast.lanes.push(path[1].slice(0,1-shared)),trunk];
  }
 }
 registerShores(root.GameGISData,root.GameMapSurvey,root.GameShores,root.GameCoasts);
 // BEGIN diannong survey
 const farms={"sites":{"xiangcheng":[[1081.4,484.5],"襄城",[757,365],{"normal":[1.5,0,1]}],"piling":[[1247.22,546.9],"毗陵",[1107,432],{"normal":[0,-1,1]}]},"roads":{"yangdi":["yingchuan","xiangcheng",[[0,[[1078.22,475.2],[1081.2,477],[1081.75,480],[1081.4,484.5]]]],[]],"xu":["yingchuan","xiangcheng",[[0,[[1090.96,479.4],[1089.7,481.1],[1088.75,481.1]]],[1,[[1088.75,481.1],[1086.375,481.1]]],[0,[[1086.375,481.1],[1085.5,481.1],[1081.4,484.5]]]],[]],"wu":["wujun","piling",[[0,[[1264.12,560.7],[1261,556.8],[1257.75,554.8],[1253.86,550.84],[1247.22,546.9]]]],[]]},"variants":{"14":{"id":"xiangcheng","split":{"335":[100000,100001]},"child":[[[100001,344,100002]],2056,[[426573,426578],[427665,427671],[428757,428763],[429851,429857],[430943,430950],[432035,432042],[433127,433133],[434220,434224]]],"parent":[[[100000,-100002,-345,-346,-313,-311,-261,280]],13839,[[412377,412380],[413469,413473],[413475,413480],[414560,414573],[415650,415666],[416741,416760],[417833,417853],[418925,418945],[420017,420038],[421109,421131],[422202,422223],[422225,422226],[422227,422230],[423296,423316],[423317,423323],[424389,424415],[425481,425504],[426578,426595],[427671,427686],[428763,428777],[429857,429863],[429866,429868],[430950,430953],[432042,432045],[433133,433137],[434224,434229],[435314,435321],[436408,436412]]]},"330":{"id":"xiangcheng","split":{"929":[100003,100004]},"child":[[[100004,930,100005]],1813,[[426575,426578],[427667,427671],[428760,428763],[429851,429857],[430943,430950],[432035,432042],[433127,433133],[434220,434225],[435314,435316]]],"parent":[[[100003,-100005,931,-932,-313,-926,-261,920]],18500,[[412377,412380],[413469,413473],[413475,413480],[414560,414573],[415651,415666],[416742,416760],[417834,417853],[418926,418945],[420018,420038],[421110,421131],[422203,422226],[422227,422230],[423296,423323],[424390,424415],[425483,425506],[426578,426597],[427671,427689],[428763,428780],[429857,429871],[430950,430963],[432042,432054],[433133,433145],[434225,434238],[435316,435330],[436407,436412],[436416,436423],[437509,437516],[438603,438610],[439697,439703],[440789,440796],[441881,441889],[442974,442981],[444067,444074],[445160,445166]]]},"15":{"id":"piling","split":{"455":[100006,100007]},"child":[[[-100006,-471,391,100008]],3673,[[455045,455049],[456132,456142],[457225,457236],[458318,458334],[459412,459428],[460505,460520],[461597,461612],[462690,462701],[463783,463788],[464876,464879]]],"parent":[[[466,469,-470,-100007,-100008,428]],32605,[[456128,456132],[457219,457225],[458311,458318],[459402,459412],[460493,460505],[461584,461597],[462676,462690],[463767,463783],[464859,464876],[465951,465971],[467042,467063],[468134,468156],[469226,469249],[470318,470342],[471406,471435],[472498,472527],[473587,473617],[474679,474709],[475771,475801],[476862,476893],[477954,477984],[479045,479076],[480136,480167],[481228,481258],[482321,482349],[483413,483441],[484506,484531],[485598,485620],[486689,486709],[487780,487800],[488871,488891],[489963,489974],[489975,489982],[491062,491064],[491069,491074],[492162,492165],[493256,493257]]]},"341":{"id":"piling","split":{"963":[100009,100010]},"child":[[[-948,100009,100011]],3907,[[455045,455049],[456132,456142],[457224,457236],[458317,458334],[459411,459428],[460504,460520],[461596,461610],[462689,462701],[463782,463789],[464876,464880]]],"parent":[[[960,453,-961,-400,-100011,100010],[1134]],24381,[[460520,460525],[461610,461620],[462688,462689],[462701,462712],[463780,463782],[463789,463803],[464871,464876],[464880,464894],[465963,465986],[467055,467080],[468147,468174],[469238,469267],[470330,470360],[471422,471453],[472514,472545],[473606,473638],[474698,474730],[475790,475822],[476882,476914],[477974,478006],[479066,479094],[480160,480167],[480170,480185],[481251,481258],[481264,481275],[482344,482349],[482355,482365],[483436,483441],[483447,483456],[484539,484549],[485631,485641],[486723,486733],[487814,487825],[488908,488912],[488913,488916]]]},"449":{"id":"piling","split":{"1075":[100012,100013],"1076":[100014,100015]},"child":[[[-100012,-471,-948,100014,100016]],3931,[[455045,455049],[456132,456142],[457224,457236],[458317,458334],[459411,459428],[460504,460520],[461596,461612],[462690,462701],[463783,463788],[464876,464880]]],"parent":[[[-1074,-100013,-100016,100015]],11732,[[462687,462690],[463778,463783],[464869,464876],[464880,464881],[465961,465974],[467053,467066],[468145,468158],[469237,469250],[470329,470342],[471421,471435],[472513,472527],[473604,473620],[474696,474714],[475788,475807],[476880,476898],[477972,477990],[479066,479081],[480160,480172],[481251,481264],[482344,482350],[483436,483441],[484529,484531]]]},"221":{"id":"piling","split":{"455":[100006,100007]},"child":[[[-100006,-471,391,100008]],3673,[[455045,455049],[456132,456142],[457225,457236],[458318,458334],[459412,459428],[460505,460520],[461597,461612],[462690,462701],[463783,463788],[464876,464879]]],"parent":[[[739,740,-470,-100007,-100008,428]],32629,[[456128,456132],[457219,457225],[458311,458318],[459402,459412],[460493,460505],[461584,461597],[462676,462690],[463767,463783],[464859,464876],[465951,465971],[467042,467063],[468134,468156],[469226,469249],[470318,470342],[471406,471435],[472498,472527],[473587,473617],[474679,474709],[475771,475801],[476862,476893],[477954,477984],[479045,479076],[480136,480167],[481228,481258],[482321,482349],[483413,483441],[484506,484531],[485598,485620],[486689,486709],[487780,487800],[488871,488891],[489963,489974],[489975,489982],[491062,491064],[491069,491074],[492162,492165],[493256,493257]]]},"245":{"id":"piling","split":{"455":[100006,100007]},"child":[[[-100006,-471,391,100008]],3673,[[455045,455049],[456132,456142],[457225,457236],[458318,458334],[459412,459428],[460505,460520],[461597,461612],[462690,462701],[463783,463788],[464876,464879]]],"parent":[[[739,-759,-100007,-100008,428]],32130,[[456128,456132],[457219,457225],[458311,458318],[459402,459412],[460493,460505],[461584,461597],[462676,462690],[463767,463783],[464859,464876],[465951,465971],[467042,467063],[468134,468156],[469226,469249],[470318,470342],[471406,471435],[472498,472527],[473587,473617],[474679,474709],[475771,475801],[476862,476893],[477954,477984],[479045,479076],[480136,480167],[481228,481258],[482321,482349],[483413,483440],[484506,484531],[485598,485620],[486689,486707],[487780,487797],[488871,488889],[489963,489974],[489976,489981],[491062,491064],[491069,491073],[492162,492165]]]},"364":{"id":"xiangcheng","split":{"929":[100003,100004]},"child":[[[100004,930,100005]],1813,[[426575,426578],[427667,427671],[428760,428763],[429851,429857],[430943,430950],[432035,432042],[433127,433133],[434220,434225],[435314,435316]]],"parent":[[[100003,-100005,970,-971,-967,-313,-926,-261,920]],18365,[[412377,412380],[413469,413473],[413475,413480],[414560,414573],[415651,415666],[416742,416760],[417834,417853],[418926,418945],[420018,420038],[421110,421131],[422203,422226],[422227,422230],[423296,423323],[424390,424415],[425483,425506],[426578,426597],[427671,427689],[428763,428780],[429857,429871],[430950,430963],[432042,432054],[433133,433145],[434225,434238],[435316,435330],[436407,436412],[436416,436423],[437509,437516],[438603,438610],[439696,439703],[440789,440796],[441881,441888],[442974,442981],[444067,444072],[445160,445164]]]}},"arcs":[[34240,14704,34228,14746,34186,14753,34134,14792,34115,14823,34105,14862,34103,14908,34107,14973,34116,15020,34144,15077,34216,15164,34251,15188,34327,15225,34353,15252,34364,15278,34376,15327],[34376,15327,34389,15482,34400,15522,34428,15558,34476,15590,34490,15592,34493,15601,34506,15602,34512,15632],[34528,15856,34624,15840,34720,15898,34816,15856,34912,15776,34944,15680,34880,15576,34792,15536,34720,15424,34632,15376,34520,15360,34432,15344,34376,15327],[34240,14720,34231,14748,34216,14748,34210,14756,34188,14759,34181,14765,34157,14817,34150,14876,34150,14942,34164,15038,34201,15123,34224,15156,34246,15178,34276,15195,34367,15223,34421,15246,34466,15279,34491,15311],[34491,15311,34515,15377,34531,15503,34527,15534,34510,15572,34510,15612,34496,15616],[34768,15968,34864,15872,34912,15776,34944,15680,34880,15576,34792,15536,34720,15424,34632,15376,34536,15352,34491,15311],[40448,17472,40402,17464,40369,17465,40261,17514,40192,17529,40119,17529,40023,17512,39996,17514,39972,17525,39869,17594,39846,17621,39846,17655],[39846,17655,39909,17820,39938,17858,40036,17923,40076,17966,40127,18056,40128,18128],[39169,17057,39240,17208,39344,17280,39456,17352,39512,17488,39584,17544,39656,17640,39744,17683,39846,17655],[39169,17057,39169,17130,39148,17136,39144,17165,39156,17190,39178,17212,39208,17229,39313,17266,39353,17290,39377,17316,39437,17407,39446,17436,39441,17473],[39441,17473,39374,17605,39353,17671,39339,17787,39319,17896,39315,18118,39294,18280,39290,18337,39298,18404,39318,18458,39340,18486,39399,18532,39387,18573,39387,18610,39395,18667,39409,18719,39434,18766,39455,18769,39456,18755,39472,18752],[39441,17473,39504,17496,39592,17576,39712,17648,39880,17664,39984,17616,40064,17536,40208,17520,40296,17440,40400,17408,40485,17329],[40448,17472,40402,17464,40369,17465,40261,17514,40192,17529,40119,17529,40006,17512,39983,17522,39967,17549,39966,17576,39977,17606],[39977,17606,40052,17717,40071,17757,40076,17799,40057,17893,40072,17940,40182,18132,40218,18160,40315,18210,40319,18214,40394,18278,40299,18392,40247,18444,40224,18470,40215,18485,40202,18517,40184,18586,40178,18604,40177,18612,40176,18624],[39169,17057,39169,17130,39148,17136,39144,17165,39156,17190,39178,17212,39208,17229,39313,17266,39353,17290,39377,17316,39420,17387,39426,17414,39423,17431],[39423,17431,39409,17456,39261,17630,39236,17685,39226,17743,39222,17824,39232,18028,39223,18068,39176,18188,39152,18317,39151,18356,39162,18386,39190,18414,39261,18454,39361,18496,39391,18518,39398,18535,39387,18581,39387,18620,39396,18680,39408,18719,39436,18762,39462,18784,39483,18784,39489,18814,39504,18816],[39423,17431,39488,17464,39592,17576,39712,17648,39880,17664,39977,17606]],"strokes":{"100013":[[10,17,["1115,501:1135,461"]]]}};
 // END diannong survey
 // BEGIN chencang survey
 const chencang=["fufeng","wudu",[[0,[[948.248,473.954],[948.009612,474.020963],[947.739222,474.148834],[947.503551,474.305787],[946.917668,474.756926],[946.595495,474.92347],[946.317033,474.995475],[946.101803,475.009552],[945.887417,474.988554],[945.679139,474.93277],[945.416355,474.80997],[945.170795,474.646864],[943.850352,473.560501],[943.587983,473.422432],[943.30223,473.344506],[942.779663,473.31527],[933.630068,473.312808],[930.98277,471.845136],[930.771394,471.772006],[929.528157,471.250221],[928.58226,471.01792],[928.28856,470.964555],[922.741791,470.926417],[921.773507,470.82309],[920.575606,470.779243],[920.94,471.55],[920.68,472.44],[920.96,473.12],[920.79,474.31],[920.38,474.64],[919.53,475.58],[918.94,476.14],[917.83,476.31],[917.02,476.57],[916.28,477.15],[915.58,477.19],[914.69,477.95],[913.74,478.82],[912.55,478.92],[911.52,479.76],[910.26,479.8],[909.66,480.29],[909.16,481.12],[908.14,481.94],[906.51,483.56],[905.84,483.57],[904.57,484.65],[903.21,484.81],[901.54,484.59],[902.26,485.27],[902.03,486.35],[901.13,487.23],[899.93,487.13],[899.02,486.76],[898.56,485.63],[897.78,485.11],[896.45,485.22],[895.7,484.64],[894.45,484.25],[893.57,484.55],[892.43,484.41],[891.67,484.85],[890.48,485.36],[889.53,485.18],[887.83,485.47],[886.98,485.23],[885.32,485.92],[884.22,486.08],[882.76,486.88],[881.84,486.68],[880.32,486.94],[879.66,486.47],[878.55,486.16],[876.72,486.3]]]],[]];
 // END chencang survey

 // Never mutate an earlier opening or a legacy save. Split the two sides
 // of each affected common arc together, including river dashes.
 function splitDistricts(data,original,ids){
  const edition={...original},shapes=data.shapes.slice(),split={};
  const offset=data.arcs.length+1-100000;
  const remap=n=>Math.abs(n)<100000?n:n+Math.sign(n)*offset;
  const strokes={...data.shoreEdition?.riverStrokes};
  for(const [n,row] of Object.entries(farms.strokes))strokes[remap(+n)]=row;
  const append=([rings,area,runs])=>shapes.push([rings.map(r=>r.map(remap)),area,runs])-1;
  for(const [host,i] of Object.entries(original)){
   const patch=farms.variants[i];
   if(!patch||!ids.includes(patch.id))continue;
   edition[host]=append(patch.parent);
   edition[patch.id]=append(patch.child);
   Object.assign(split,patch.split);
  }
  function expand(n){
   const parts=split[Math.abs(n)];
   if(!parts)return [n];
   return n>0?parts.map(remap):parts.map(x=>-remap(x)).reverse();
  }
  for(const i of Object.values(edition)){
   const [rings,area,runs]=shapes[i];
   if(rings.some(r=>r.some(n=>split[Math.abs(n)])))
    shapes[i]=[rings.map(r=>r.flatMap(expand)),area,runs];
  }
  const shoreEdition={...data.shoreEdition,riverStrokes:strokes};
  return [{...data,shapes,arcs:data.arcs.concat(farms.arcs),shoreEdition},edition];
 }

 // Opening-specific pins and road indexes. Retain the former station only
 // for saved games, including a reload in the same month as a new game.
 const prior=new Map();
 function station(epoch){
  const table=root.GameXiyu;
  return table&&(epoch<table.cut?table.liuzhong:table.haitou);
 }
 function registerStations(data){
  if(!data||!root.GameXiyu)return;
  const variants=new Map();
  for(const [epoch,entry] of Object.entries(data.dates)){
   const record=station(epoch);
   if(!variants.has(record)){
    variants.set(record,new Map(record.roads.map(row=>[row[0]+':'+row[1],data.roads.push(row)-1])));
   }
   const ids=variants.get(record);
   prior.set(+epoch,entry);
   const roads=entry.roads.map(i=>{
    const [a,b]=data.roads[i];
    return ids.get(a+':'+b)??i;
   });
   data.dates[epoch]={...entry,roads,sites:{...entry.sites,xiyu:record.site}};
  }
 }
 registerStations(root.GameGISData);

 // The signed survey arc is the unit of reuse. Keep the original polyline
 // for input. Only its visible stroke and the two adjoining fills use cubics.
 const pathsByArc=new WeakMap();
 // Vertex intervals use the original direction, independent of which city
 // was visited first. Keep the closed path intact for fills and picking.
 function splitInk(line,runs){
  let cursor=0,land='';
  const water=[];
  const part=(i,j)=>'M'+line.slice(i,j+1).join('L');
  for(const [first,last,keys] of runs){
   if(cursor<first)land+=part(cursor,first);
   water.push({keys,d:part(first,last)});
   cursor=last;
  }
  if(cursor<line.length-1)land+=part(cursor,line.length-1);
  return {land,water};
 }
 function arcPaths(coords,controls,runs){
  const known=pathsByArc.get(coords);
  if(known&&known.controls===controls&&known.runs===runs)return known;
  function pair(v,i,scale){return v[i]/scale+' '+v[i+1]/scale;}
  const line=[];
  for(let i=0;i<coords.length;i+=2)line.push(pair(coords,i,32));
  const knots=[];
  if(controls&&controls.length%6===2&&pair(controls,0,64)===line[0]&&
     pair(controls,controls.length-2,64)===line.at(-1)){
   for(let i=0;i<controls.length;i+=2)knots.push(pair(controls,i,64));
  }
  function side(){
   const hit='L'+line.slice(1).join('L');
   return {start:'M'+line[0],hit,draw:knots.length?'C'+knots.slice(1).join(' '):hit};
  }
  const forward=side(),ink=runs?splitInk(line,runs):null;
  line.reverse();knots.reverse();
  const entry={controls,runs,ink,forward,backward:side()};
  pathsByArc.set(coords,entry);
  return entry;
 }

 function districts(data,epoch,ids,curves=data===root.GameMapSurvey?root.GameBorderCurves:null){
  let edition=data.dates[epoch];
  if(edition&&ids.some(id=>Object.hasOwn(farms.sites,id)&&edition[id]==null))
   [data,edition]=splitDistricts(data,edition,ids);
  if(!edition||ids.length!==Object.keys(edition).length||!ids.every(id=>edition[id]!=null))return null;
  const areas=new Map(),paths=[],hitPaths=[],edges=[],outer=[],sides=new Map();
  const grid={ox:-312,oy:-300,width:1092,height:1050,step:2};
  const zones=new Uint16Array(grid.width*grid.height);
  grid.costs=new Uint8Array(zones.length).fill(1);
  for(const [a,b] of data.wet)grid.costs.fill(3,a,b);
  const surface=data.shoreEdition?.surface;
  if(surface){
   for(const i of surface.dry)grid.costs[i]=1;
   for(const i of surface.wet)grid.costs[i]=3;
  }
  ids.forEach((id,i)=>{
   const [rings,area,runs]=data.shapes[edition[id]];
   let path='',hit='';
   for(const ring of rings){
    for(const [j,ref] of ring.entries()){
     const key=Math.abs(ref);
     let arc=sides.get(key);
     if(!arc){
      arc={a:i,b:ids.length,paths:arcPaths(data.arcs[key-1],curves?.[key],data.shoreEdition?.riverStrokes?.[key])};
      sides.set(key,arc);
     }else arc.b=i;
     const side=ref<0?arc.paths.backward:arc.paths.forward;
     if(!j){path+=side.start;hit+=side.start;}
     path+=side.draw;hit+=side.hit;
    }
    path+='Z';hit+='Z';
   }
   paths.push(path);hitPaths.push(hit);
   areas.set(id,area);
   for(const [a,b] of runs)zones.fill(i+1,a,b);
  });
  for(const {a,b,paths:{forward,ink}} of sides.values()){
   (b===ids.length?outer:edges).push({a,b,d:forward.start+forward.draw,ink});
  }
  return {areas,grid,zones,paths,edges,outer,hitPaths:curves?hitPaths:undefined};
 }

 // Generated by tools/outlets75/compile.py. These lines include the gate
 // vertex. Earlier charts keep the original crossing within a segment.
 const outletPaths={"1147,101:1175,82":[[1302.688,278.688],[1317.312,264.062]],"1111,131:1147,101":[[1282.174826,303.012124],[1302.5262680264464,279.31576081586775],[1302.688,278.688]],"996,379:1101,359":[[1208.562,507.938],[1235.8322002592354,476.4372806221646],[1236.812,476.688]],"1145,427:1155,425":[[1264.062,544.312],[1279.812,544.188]],"1155,425:1183,415":[[1279.812,544.188],[1279.7337271558729,547.9501851463417],[1288.548758,556.388838],[1289.112594,557.007871],[1289.781698,557.695894],[1292.948721,560.820268],[1294.562,562.438]],"1131,503:1147,483":[[1264.562,596.562],[1273.562,593.812]],"sea425:1147,483:bay":[[1273.562,593.812],[1274.9,592.9793834391188],[1275.783522624,592.652755296],[1276.877255247,592.209154739],[1277.843232971,591.869429381],[1278.681550694,591.634013424],[1279.319695718,591.515184066],[1279.891094191,591.435114859],[1280.535170465,591.343527001],[1281.111391288,591.285603294],[1281.689798712,591.237725337],[1282.343481335,591.190252329],[1282.926859959,591.165204322],[1283.586788432,591.146416464],[1284.325227806,591.142899057],[1285.067440429,591.156708049],[1285.889157803,591.190349192],[1286.867644776,591.253371634],[1290.71087025,591.699693227],[1292.078515474,591.834902069],[1293.289825947,591.958787912],[1294.651976721,592.125315704],[1296.010018194,592.315268847],[1297.441421268,592.53827579],[1300.242992491,593.069005732],[1301.443121015,593.239560925],[1302.489524538,593.358181767],[1303.457702512,593.43182781],[1304.272412235,593.457106052],[1305.084871009,593.450999695],[1305.820497182,593.419331437],[1306.628472256,593.35072498],[1307.434255529,593.251562022],[1308.238273403,593.127795265],[1309.114287226,592.962167207],[1310.135708,592.732533]]};
 function outlets(data){
  const paths={...data.paths};
  for(const [key,points] of Object.entries(outletPaths)){
   if(paths[key])paths[key]=[paths[key][0],points,paths[key][2]];
  }
  return {...data,paths};
 }
 // Split only the visible stroke. Route access, ice and voyage length are
 // indexed by the unchanged section id, regardless of travel direction.
 function reaches(data,key,mode,points,rev=false){
  const cut=data?.mouths[key];
  let parts;
  if(!cut)parts=[[mode,points]];
  else if(cut.length===1)parts=[['river',points]];
  else{
   const [end,i,x,y]=cut,gate=[x,y];
   const pivot=points===outletPaths[key]?points.findIndex(p=>p[0]===x&&p[1]===y):-1;
   if(pivot>=0){
    const slices=[[end?mode:'river',points.slice(0,pivot+1)],[end?'river':mode,points.slice(pivot)]];
    return rev?slices.reverse().map(([kind,p])=>[kind,p.reverse()]):slices;
   }
   parts=[[end?mode:'river',[...points.slice(0,i),gate]],
          [end?'river':mode,[gate,...points.slice(i)]]];
  }
  return rev?parts.reverse().map(([kind,p])=>[kind,p.slice().reverse()]):parts;
 }
 // Branch at the surveyed southern gate. Reuse the first two signed arcs
 // of the exploration chart up to the west buoy. No exploration stop,
 // destination, or discovery requirement is added to regular services.
 const southSea='sea425:992,184:west',southRiver='941,165:992,184';
 const southRefs=coast=>coast.refs['992,184:1048,233'].slice(0,2);
 // Generated by tools/bohai73/compile.py from the dated mouth transect.
 const southChannel={"river":[[1165.312,349.562],[1165.40932,349.33695],[1165.50985,349.11369],[1165.61679,348.89401],[1165.73335,348.67971],[1165.86179,348.47211],[1166.00046,348.27061],[1166.14674,348.07412],[1166.29812,347.88161],[1166.45365,347.69278],[1166.61345,347.50781],[1166.77767,347.32692],[1166.9464,347.15024],[1167.1193,346.97754],[1167.29578,346.80834],[1167.47526,346.64215],[1167.65715,346.4785],[1167.84086,346.31692],[1168.02598,346.15705],[1168.21244,345.99887],[1168.40025,345.84237],[1168.5894,345.68757],[1168.7799,345.53448],[1168.97175,345.3831],[1169.16491,345.23342],[1169.35928,345.08528],[1169.55467,344.93845],[1169.75092,344.79273],[1169.94786,344.6479],[1170.14532,344.50374],[1170.34313,344.36004],[1170.54111,344.21658],[1170.73912,344.07315],[1170.93713,343.92974],[1171.13518,343.78641],[1171.33334,343.64326],[1171.53167,343.50035],[1171.73022,343.35777],[1171.92904,343.2156],[1172.1282,343.07392],[1172.32775,342.9328],[1172.52775,342.79233],[1172.72825,342.6526],[1172.92931,342.51365],[1173.13089,342.37546],[1173.33291,342.23791],[1173.53532,342.10091],[1173.73804,341.96435],[1173.941,341.82813],[1174.14413,341.69214],[1174.34735,341.55627],[1174.55059,341.42044],[1174.75379,341.28452],[1174.95688,341.14842],[1175.15978,341.01205],[1175.36255,340.87548],[1175.56526,340.73883],[1175.76801,340.60224],[1175.97089,340.46586],[1176.17397,340.32982],[1176.37736,340.19426],[1176.58114,340.05932],[1176.7854,339.92513],[1176.99023,339.79183],[1177.19569,339.65953],[1177.40174,339.52815],[1177.60825,339.39749],[1177.81512,339.26738],[1178.02224,339.13763],[1178.22948,339.00807],[1178.43675,338.87851],[1178.64392,338.74877],[1178.85088,338.61867],[1179.05752,338.48802],[1179.26374,338.35665],[1179.46941,338.22438],[1179.67443,338.09103],[1179.87888,337.95675],[1180.08302,337.82198],[1180.232941136,337.722940966]],"link":[[1180.232941136,337.722940966],[1180.28712,337.68715],[1180.49144,337.55273],[1180.69623,337.41915],[1180.90178,337.28687],[1181.10833,337.15632],[1181.31616,337.02797],[1181.52553,336.90225],[1181.73667,336.77957],[1181.94954,336.65985],[1182.16393,336.54271],[1182.37961,336.4278],[1182.59638,336.31474],[1182.81401,336.20316],[1183.03229,336.09268],[1183.25101,335.98295],[1183.46994,335.87359]],"join":5};
 function bohai(data,priorSouth=false){
  const coast=root.GameCoasts;
  if(!coast||!data.paths[southRiver])return data;
  const line=southRefs(coast).flatMap((r,i)=>{
   const arc=coast.lanes[Math.abs(r)-1];
   return (r<0?arc.slice().reverse():arc).slice(i?1:0);
  });
  const paths={...data.paths,[southSea]:['sea',line,null]};
  if(!priorSouth){
   const {river,link,join}=southChannel;
   paths[southRiver]=['river',river,null];
   paths[southSea]=['sea',link.concat(line.slice(join+1)),null];
  }
  const voyages=data.voyages.map(v=>{
   if(v.group!=='sea'||(v.from!=='bohai'&&v.to!=='bohai'))return v;
   const inbound=v.to==='bohai';
   const outward=inbound?v.parts.slice().reverse():v.parts;
   if(outward[3]?.[0]!=='sea425:west:delta')return v;
   const parts=[[southRiver,inbound],[southSea,inbound],...outward.slice(3)];
   return {...v,parts:inbound?parts.reverse():parts};
  });
  // The old landing was an isolated single dry cell. End the existing
  // approach on the near bank and keep the registered river berth.
  const port='hejian@879,168',bank=[1144.6875,366.4375];
  const [,berth,modes]=data.ports[port];
  const roads=data.roads.map(row=>{
   if(row[1]!==port)return row;
   const [a,b,p]=row;
   return [a,b,[...p.slice(0,4),[0,[...p[4][1].slice(0,-2),bank]]],[bank,berth]];
  });
  return {...data,paths,voyages,roads,ports:{...data.ports,[port]:[bank,berth,modes]}};
 }
 // Compile exact undirected river edges once per immutable chart. Keep
 // only overlaps, including reversed approaches and partial mouth pieces.
 // Visibility is resolved separately: a locked route must never claim ink.
 const rivers=new WeakMap();
 function sharedEdges(paths){
  if(rivers.has(paths))return rivers.get(paths);
  const edges=new Map(),shared=[];
  // Keep ice-bearing routes first, then regular routes, then discoveries.
  const priority=([key,[kind]])=>kind==='explore'?2:root.GameIceSurfaces?.[key]?0:1;
  const entries=Object.entries(paths).sort((a,b)=>priority(a)-priority(b)||a[1][1].length-b[1][1].length);
  for(const [key,[mode,ps]] of entries){
   if(mode!=='river'&&mode!=='canal'&&!root.GameMapSurvey?.mouths?.[key])continue;
   for(const [medium,path] of reaches(root.GameMapSurvey,key,mode,ps)){
    if(medium!=='river'&&medium!=='canal')continue;
    let a=String(path[0]);
    for(let i=1;i<path.length;i++){
     const b=String(path[i]),token=edgeKey(a,b);
     if(a!==b){
      const prior=edges.get(token);
      if(!prior)edges.set(token,[[key,i-1]]);
      else{
       if(prior.length===1)shared.push(prior);
       prior.push([key,i-1]);
      }
     }
     a=b;
    }
   }
  }
  rivers.set(paths,shared);
  return shared;
 }
 function riverInk(paths,visible){
  const skip=new Map();
  for(const group of sharedEdges(paths)){
   let owned=false;
   for(const [key,index] of group){
    if(!visible.has(key))continue;
    if(owned){
     if(!skip.has(key))skip.set(key,new Set());
     skip.get(key).add(index);
    }
    owned=true;
   }
  }
  return (key,pieces,rev=false)=>{
   const hidden=skip.get(key);
   if(!hidden)return pieces;
   const result=[];
   for(const piece of pieces){
    const [mode,ps]=piece;
    if(mode!=='river'&&mode!=='canal'){result.push(piece);continue;}
    let start=0;
    for(let i=0;i<ps.length-1;i++){
     if(!hidden.has(rev?ps.length-2-i:i))continue;
     if(i>start)result.push([mode,ps.slice(start,i+1)]);
     start=i+1;
    }
    if(ps.length>start+1)result.push([mode,ps.slice(start)]);
   }
   return result;
  };
 }
 // Separate exploration arcs can have different ids for the very same
 // two-point connector. Canonicalize only its paint id, never its direction.
 function edgeKey(a,b){return a<b?a+'>'+b:b+'>'+a;}
 const connectors=new WeakMap();
 function coastalIds(lanes){
  if(connectors.has(lanes))return connectors.get(lanes);
  const first=new Map(),aliases=new Map();
  lanes.forEach((p,i)=>{
   if(p.length!==2)return;
   const key=edgeKey(String(p[0]),String(p[1]));
   if(first.has(key))aliases.set(i+1,first.get(key));
   else first.set(key,i+1);
  });
  connectors.set(lanes,aliases);
  return aliases;
 }
 // Each view owns its set of visible signed chains. An unopened route can
 // never reserve the trunk. Join consecutive arcs to keep dash phase and ships.
 function visibleReaches(seen,key,mode,points,rev=false){
  const pieces=reaches(root.GameMapSurvey,key,mode,points,rev);
  const coast=root.GameCoasts,refs=key===southSea?southRefs(coast):coast?.refs[key];
  if(!refs)return pieces;
  const result=[],aliases=coastalIds(coast.lanes);
  for(const [medium,path] of pieces){
   if(medium==='river'){result.push([medium,path]);continue;}
   let current;
   for(let i=0;i<refs.length;i++){
    const id=rev?-refs[refs.length-1-i]:refs[i],k=Math.abs(id);
    // Only the first signed arc changed. Yangtze keeps its shared tail.
    let arc=coast.lanes[k-1];
    if(points===outletPaths[key]&&k===Math.abs(refs[0])){
     const forward=rev?path.slice().reverse():path;
     arc=refs.length===1?forward:forward.slice(0,1-coast.lanes[Math.abs(refs[1])-1].length);
    }
    // Only part of the old approach is shared with exploration. Give the
    // two approaches distinct paint ids and the unchanged tail one id.
    const first=coast.refs['992,184:1048,233']?.[0];
    if(k!==Math.abs(first)){
     append(aliases.get(k)??k,arc,id<0);
     continue;
    }
    const forward=first<0?arc.slice().reverse():arc;
    const modern=key===southSea&&String(points[0])===String(southChannel.link[0]);
    const entry=modern?southChannel.link:forward.slice(0,southChannel.join+1);
    const head=modern?'south-channel':k;
    const tail=forward.slice(southChannel.join);
    // Whichever approach was seen first already painted the common tail.
    const shared=seen.has(k)||seen.has('south-channel');
    if(id===first){
     append(head,entry,false);
     if(!shared)append(null,tail,false);
     else current=null;
    }else{
     if(!shared)append(null,tail,true);
     else current=null;
     append(head,entry,true);
    }
   }
   function append(paint,arc,reverse){
    if(seen.has(paint)){current=null;return;}
    if(paint!==null)seen.add(paint);
    if(!current){current=[];result.push([medium,current]);}
    for(let j=+!!current.length;j<arc.length;j++)current.push(arc[reverse?arc.length-1-j:j]);
   }
  }
  return result;
 }
 // Share surveyed landings only for verified approaches on BOTH banks.
 // Never cluster by distance alone (adjacent channels and islands are common).
 // This private chart feeds ink, highlights and moving units together.
 function shareLandings(roads,extra,priorBohai=false){
  const byEdge=new Map(roads.map(r=>[r[0]+':'+r[1],r[2]]));
  const north=byEdge.get('jiameng:hanzhong'),south=byEdge.get('fuxian:zitong');
  const west=byEdge.get('jianning:xinggu'),east=byEdge.get('julu:anping');
  const same=(p,q)=>String(p)===String(q);
  // A single clear-water crossing just west of the Changshan sandbar.
  // Use the same approach past the northern bend for both dated seats.
  const northBank=[1105.3125,352.875],southBank=[1105.3125,357.375];
  const bend=[northBank,[1105.375,352.5],[1105.75,352.25],[1106.5,352.125],
   [1108.75,352.125],[1109.5,351.9375],[1110.25,351.5625]];
  const lu=byEdge.get('shanyang:lu'),dai=byEdge.get('dai:taiyuan');
  function join(row){
   const [a,b,original,pier]=row;
   let parts=original;
   const dry=ps=>[0,ps];
   const back=ps=>ps.slice().reverse();
   for(let i=1;i+1<parts.length;i+=2){
    const [wet,ps]=parts[i];
    if(!wet)continue;
    const left=parts[i-1][1],right=parts[i+1][1];
    const replace=(inland,span,outland,end=i+2)=>{
     parts=[...parts.slice(0,i-1),dry(inland),[1,span],dry(outland),...parts.slice(end)];
    };
    if(!priorBohai&&a==='dai'&&b==='taiyuan'&&same(ps[0],[1110.62738805,353])){
     const exit=parts[i+3][1];
     replace([...left.slice(0,-6),...back(bend)],[northBank,southBank],[southBank,...exit.slice(1)],i+4);
    }else if(!priorBohai&&a==='changshan'&&b==='zhongshan'&&i===1&&dai&&parts.length===5){
     const later=same(ps[0],[1105.625,357.54500962]);
     const entry=later?left.slice(0,-1):[...left.slice(0,9),[1106.4375,358.75],dai[4][1][1]];
     replace([...entry,southBank],[southBank,northBank],[...bend,...parts[4][1].slice(later?6:9)],i+4);
    }else if(!priorBohai&&a==='donghai'&&b==='shanyang'&&i===3&&lu){
     // Branch east of the confluence. Both roads use the lower crossing.
     replace([...left.slice(0,-3),...back(lu[2][1].slice(0,17))],
      back(lu[1][1]),back(lu[0][1]),parts.length);
    }else if(a==='yinping'&&b==='zitong'&&same(ps[0],[850.375,543.35156244])&&south){
     // Join the Jinniu road inland, and split only at the common eastern bend.
     replace([...left.slice(0,-3),...south[0][1].slice(-3)],south[1][1],
      [...south[2][1].slice(0,3),...right.slice(5)]);
    }else if(a==='baxi'&&b==='hanzhong'&&north&&
       (same(ps[0],[908.625,510.375])||same(ps[0],[908.25,509.875]))){
     // Both editions finish on the same bank. The old approach also
     // crossed a tiny side arm which the Jiameng approach bypasses.
     replace([...left.slice(0,-2),...north[0][1].slice(-2)],north[1][1],north[2][1],parts.length);
    }else if(a==='xinggu'&&b==='zangke'&&same(ps[0],[839.375,765.5])&&west){
     const branch=left.findIndex(p=>same(p,west[4][1][7]));
     if(branch>=0)replace([...left.slice(0,branch),...back(west[4][1].slice(0,8))],
      back(west[3][1]),[...back(west[2][1].slice(-3)),...right.slice(3)]);
    }else if(a==='anping'&&pier.length&&same(ps[0],[1135,372.38367844])&&east){
     replace(back(east[4][1]),back(east[3][1]),[...back(east[2][1].slice(-2)),...right.slice(1)]);
    }else if(a==='jiangxia'&&b==='yiyang'&&same(ps[0],[1100.125,588.43530815])){
     const match=roads.find(([from,to,p])=>from===a&&to==='nanjun'&&same(p[1]?.[1][0],[1100.125,588.43397601]));
     if(match)replace(match[2][0][1],match[2][1][1],right);
    }else if(a==='wuchang'&&b==='jiangxia'&&same(ps.at(-1),[1082.40160819,577.375])){
     const match=byEdge.get('jiangxia:changsha');
     if(match)replace(left,back(match[1][1]),back(match[0][1]));
    }else if(a==='buyeo'&&b==='xuantu'&&same(ps.at(-1),[1415.62452098,180.875])){
     const match=byEdge.get('east_xianbei:buyeo');
     if(match)replace(left,back(match[1][1]),[match[1][1][0],...right.slice(1)]);
    }
   }
   return parts===original?row:[a,b,parts,pier];
  }
  return {roads:roads.map(join),extra:extra&&Object.fromEntries(Object.entries(extra).map(([k,row])=>[k,join(row)]))};
 }
 root.GameSurveyView={outlets,bohai,riverInk,shareLandings,farms,chencang,station,priorEdition:epoch=>prior.get(+epoch),districts,reaches,visibleReaches};
})(globalThis);
