// Use the game's dated topology, palette, labels and river-edge splits unmodified.
// Replace only cubic commands by signed references. A reverse use is never refitted.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict'),path=require('node:path'),crypto=require('node:crypto');
const root=path.resolve('game'),work=path.resolve('build/border-slider'),out=work+'/site';
const save=(file,data)=>fs.writeFileSync(file,JSON.stringify(data)+'\n');
const checksum=data=>crypto.createHash('sha256').update(JSON.stringify(data)).digest('hex');
fs.mkdirSync(out+'/dates',{recursive:true});
for(const name of ['map-relief','map-corridors','map-registration','map-geography','map-canal-data','world-chart','land-chart',
 'map-river-curves','project-map','map-geo-bridges','map-extent','map-administration','map-rim-districts','map-rim-data','map-rim',
 'map-gis-data','map-survey','map-india','map-silk-road','map-zhouhu','map-xiyu','map-coasts','map-shores','map-border-curves',
 'map-survey-view','map-gis','map-chronology'])require(path.join(root,name+'.js'));
global.window={GameMapLandscape:require(root+'/map-landscape.js')};
const pack=require(work+'/pack.json'),rows=require(work+'/openings.json');
GameMapExtent.select(true);
GameMapRim.prepare(pack);
GameMapRegistration.registerWorld(pack);
const R=require(root+'/map-realms.js'),realms=R.create(GameMapRelief),world={projection:'eqc',...GameMapRim.bounds};
const signatures=new Map(),segments=new Map(),arcs={};
for(const [key,ctrl] of Object.entries(GameBorderCurves)){
 const raw=GameMapSurvey.arcs[key-1];
 assert(!GameShores.riverStrokes[key]);
 arcs[key]=[raw,ctrl];
 const points=(v,n)=>Array.from({length:v.length/2},(_,i)=>v[2*i]/n+' '+v[2*i+1]/n);
 const curve=points(ctrl,64),line=points(raw,32);
 for(const ref of [+key,-key]){
  assert.equal(curve[0],line[0]);
  const draw='C'+curve.slice(1).join(' ');
  assert(!signatures.has(draw));
  signatures.set(draw,ref);
  segments.set(ref,{draw,raw:'L'+line.slice(1).join('L')});
  curve.reverse();line.reverse();
 }
}
save(work+'/arcs.json',arcs);
function template(d){
 const parts=d.split(/(C[^MLCZ]+)/);
 return parts.map((s,i)=>{
  if(!(i%2))return s;
  const k=signatures.get(s); assert(k,'unknown cubic');
  return k;
 }).filter(Boolean);
}
function expand(parts,type){
 return parts.map(s=>typeof s==='number'?segments.get(s)[type]:s).join('');
}
function bounds(d){
 const nums=d.match(/-?[\d.]+/g).map(Number);
 let a=Infinity,b=Infinity,c=-Infinity,e=-Infinity;
 for(let i=0;i<nums.length;i+=2){
  a=Math.min(a,nums[i]);b=Math.min(b,nums[i+1]);
  c=Math.max(c,nums[i]);e=Math.max(e,nums[i+1]);
 }
 return [a,b,c,e];
}
function faction(row){
 const polity=row.world_realm||['goguryeo','wuhuan'].includes(row.id);
 const name=polity?row.name:row.display_name||(/[势勢]力/.test(row.name)?row.captain:row.name);
 return name.replace(/帝?[國国]$/u,'')||name;
}
const reports=[],menu=[];
for(const row of rows){
 const {id,wide,opening,active,month,year,title}=row;
 const key=id+(wide?'-full':'-core');
 if(!wide)menu.push({id,year,month,title});
 GameMapChronology.select(row,wide);
 const position=GameMapRegistration.position,ctx={active,position,world};
 const mesh=realms.districts(ctx);
 const names=new Map(row.factions.map(r=>[r.id,faction(r)]));
 const owner=k=>names.get(opening[k])||row.city_history[k]?.neutral_label||'无主';
 const groups={};
 const stage={dataset:{},querySelector:s=>({cloneNode:()=>({}),replaceWith:el=>{groups[s]=el.innerHTML;}})};
 realms.paint({...ctx,stage,catalog:row,opening,owner,escape:s=>s});
 const painted=Array.from(groups['#realm-areas'].matchAll(/data-territory="([^"]+)" data-faction="([^"]+)" fill="([^"]+)"/g));
 assert.equal(painted.length,active.length);
 const owners=painted.map(r=>r[2]),tints=R.districtColours(mesh);
 const used=new Map();
 const cities=active.map((city,i)=>{
  assert.equal(painted[i][1],city.id);
  const fill=template(mesh.paths[i]);
  assert.equal(expand(fill,'raw'),mesh.hitPaths[i],city.id);
  assert.equal(expand(fill,'draw'),mesh.paths[i]);
  for(const k of fill)if(typeof k==='number'){
   const a=Math.abs(k);
   if(!used.has(a))used.set(a,[]);
   used.get(a).push(k);
  }
  const [x,y]=position(city);
  return {...city,x,y,owner:owner(city.id),side:owners[i],realm:painted[i][3],district:tints[i],fill,box:bounds(mesh.hitPaths[i])};
 });
 for(const pair of used.values())assert(pair.length===1||pair.length===2&&pair[0]===-pair[1]);
 const expected=R.realmStrokes(mesh,owners);
 let land='',river='';
 const edges=[];
 for(const {a,b,d,ink} of [...mesh.edges,...mesh.outer]){
  const boundary=owners[a] !== (owners[b]??'neutral');
  const line=boundary&&ink?ink.land:d;
  const water=boundary&&ink?ink.water.map(w=>w.d).join(''):'';
  if(boundary){land+=line;river+=water;}
  edges.push({a,b,boundary,line:template(line),water,box:bounds(d)});
 }
 assert.equal(land,expected.solid);
 assert.equal(river,expected.river);
 const labels=R.titleSites(mesh,active.map(c=>[c.id,...position(c)]),owners,cities.map(c=>c.side==='neutral'?'':c.owner));
 save(out+'/dates/'+key+'.json',{cities,edges,labels,month,wide,year,title,id});
 reports.push({key,cities:cities.length,curves:used.size,shared:[...used.values()].filter(v=>v.length===2).length,
  hit:checksum(mesh.hitPaths),shape:checksum(mesh.paths),realm:checksum(land),river:checksum(river)});
}
assert.equal(reports.length,60);
save(out+'/menu.json',menu.sort((a,b)=>a.year-b.year||a.month-b.month));
save(work+'/verified.json',reports);
console.log('Openings',reports.length,'cities',reports.reduce((s,r)=>s+r.cities,0),'maps fully matched');
