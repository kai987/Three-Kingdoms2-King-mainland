const painting=new Image();
let features=[];
function overlay(){
 const water=$('#water').checked,roads=$('#roads').checked,panels=$('#panels').checked;
 ctx.save();ctx.lineJoin='round';
 function stroke(coords){
  ctx.beginPath();
  for(const [i,p] of coords.entries()){
   const [x,y]=screen(origin(p));
   if(i===0)ctx.moveTo(x,y);else ctx.lineTo(x,y);
  }
  ctx.stroke();
 }
 for(const {geometry:g,properties:p} of features){
  const type=p.layer||p.kind;
  if(type==='land')continue;
  if(p.tile){
   if(!panels)continue;
  }else if(['roads','trail','road','crossing'].includes(type)?!roads:!water)continue;
  const track=type==='trail',core=type==='roads'||type==='navigable';
  ctx.setLineDash(track?[3,4]:[]);
  ctx.lineWidth=p.tile?.8:core?1:1.5;
  ctx.strokeStyle=p.tile?'#fff2c984':type==='roads'?'#fce3af88':type==='road'||track?'#ffd276':type==='navigable'?'#53d7fbad':'#64d6ec';
  if(type==='crossing'){
   const [x,y]=screen(origin(g.coordinates[0]));
   ctx.strokeStyle='#ff885d';ctx.beginPath();ctx.arc(x,y,4,0,2*Math.PI);ctx.stroke();
  }else if(g.type==='LineString')stroke(g.coordinates);
  else if(g.type==='MultiLineString'||g.type==='Polygon')g.coordinates.forEach(stroke);
  else if(g.type==='MultiPolygon')g.coordinates.forEach(poly=>poly.forEach(stroke));
 }
 ctx.restore();
}
