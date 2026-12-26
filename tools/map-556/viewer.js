let snapshot;
const gates=GATES;
function initSurvey({old,catalog}){
 const dates=$('#epoch');
 for(const [date,row] of Object.entries(catalog))dates.add(new Option(row.title,date));
 function selectDate(){
  const date=Number(dates.value),{sites,colors}=catalog[date],ids=Object.keys(sites);
  const atlas=GameSurveyView.districts(GameMapSurvey,date,ids);
  const owners=ids.map(id=>sites[id][4]);
  const {internal,frontier}=GameMapRealms.borders(atlas.edges,owners,atlas.outer);
  const fills=ids.map((id,i)=>[new Path2D(atlas.paths[i]),GameMapLandscape.pigment(owners[i],colors[owners[i]]),owners[i]]);
  const waters=[];
  for(const [key,[kind,p,event]] of Object.entries(GameGISData.paths)){
   const opens=GameCanalData[event]?.opens;
   if(event&&(!opens||opens[0]*100+opens[1]>date))continue;
   for(const [media,pts] of GameSurveyView.reaches(GameMapSurvey,key,kind,p)){
    waters.push([kind==='explore',media,pts]);
   }
  }
  snapshot={sites,fills,waters,border:new Path2D(frontier+internal),
   previous:new Path2D(ids.map(id=>old[sites[id][3]]).join(''))};
  schedule();
 }
 dates.onchange=selectDate;
 selectDate();
}
function surveyDraw(){
 ctx.save();
 ctx.lineJoin=ctx.lineCap='round';
 ctx.setLineDash([]);
 for(const [path,ink,owner] of snapshot.fills){
  if($('#realm').checked&&owner!=='neutral'){
   ctx.globalAlpha=.35;ctx.fillStyle=ink;ctx.fill(path,'evenodd');ctx.globalAlpha=1;
  }
  if($('#district').checked){
   ctx.lineWidth=1/k;ctx.strokeStyle='#fff1bd9c';ctx.stroke(path);
  }
 }
 if($('#realm').checked){
  ctx.lineWidth=3.3/k;ctx.strokeStyle='#35281c';ctx.stroke(snapshot.border);
  ctx.lineWidth=1.6/k;ctx.strokeStyle='#ffdb87';ctx.stroke(snapshot.border);
 }
 if($('#old').checked){
  ctx.lineWidth=1.5/k;ctx.strokeStyle='#fff';ctx.setLineDash([5/k,5/k]);ctx.stroke(snapshot.previous);
 }
 if($('#lanes').checked){
  for(const [explore,kind,p] of snapshot.waters){
   if(explore&&!$('#explore').checked)continue;
   line(p,explore?'#f0a9bc':'#a8f6ff',2,kind==='sea'||kind==='explore'?[7,6]:[1,5]);
  }
  for(const {gate,node} of gates){
   if(gate)line(gate,'#ff9547',2);
   else dot(node,'#ff9547',3);
  }
 }
 ctx.restore();
}
