const fs=require('node:fs');
for(const f of ['map-road-field','map-road-fit','map-bridge-banks','map-bridge-fit'])require('../../../game/'+f+'.js');
const water=GameBridgeFit.banks('eqc'),field=GameRoadFit.survey('eqc');
const survey=JSON.parse(fs.readFileSync(0,'utf8')).map(([x,y])=>{
 let common=0,one=0,strip=0,grade=0;
 for(let i=0;i<x.length;i++){
  const p=x[i],q=y[i],a=water(...p),b=water(...q);
  if(a&&b)common++;
  else if(a||b)one++;
  else if([.2,.4,.6,.8].some(t=>water(p[0]+(q[0]-p[0])*t,p[1]+(q[1]-p[1])*t)))strip++;
  else if(!field.water(p)&&!field.water(q)&&!field.corridor(p,q))grade++;
 }
 if(common>=3)return '两路过水';
 if(one||common||strip)return '局部临水';
 if(grade)return '有坡坎';
 return '陆地';
});
console.log(JSON.stringify(survey));
