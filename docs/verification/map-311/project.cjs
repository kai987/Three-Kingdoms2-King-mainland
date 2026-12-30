const root=process.cwd()+'/game/';
for (const m of ['map-corridors','map-registration','map-geography','land-chart','world-chart','project-map']) require(root+m+'.js')
const reg=GameMapRegistration, source=require(root+'config/route-geometry.json').routes;
const lines={};
for(const [id,r] of Object.entries(source)){
  const parts=s=>s.parts.map(p=>({mode:p.mode,d:reg.path(p.d,s.to)}));
  lines[id]=parts(r);
  if(r.city_sections?.length>1) for(let i=0;i<r.city_sections.length;i++)for(let j=i+1;j<=r.city_sections.length;j++)lines[id+'@'+i+'-'+j]=r.city_sections.slice(i,j).flatMap(parts);
}
console.log(JSON.stringify(lines));
