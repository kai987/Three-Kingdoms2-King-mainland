// Run from the repository root with Node 20+. Add --bridges for the full
// road fitter pass (all available routes together, without scenario filters).
'use strict';
const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const base=path.resolve(__dirname,'../game');
const read=name=>fs.readFileSync(path.join(base,name),'utf8');
const root={atob};
root.window=root;
vm.createContext(root);
for(const name of ['map-registration','map-geography','map-canal-data','map-canal-art',
 'world-chart','land-chart','map-river-curves','project-map','map-geo-bridges','map-extent',
 'map-road-field','map-road-fit','map-bridge-banks','map-bridge-fit','map-chronology','map-landscape']){
 vm.runInContext(read(name+'.js'),root,{filename:name+'.js'});
}
const names=[...JSON.parse(read('data/campaigns/index.json')).catalogs,'supplements/279-11.json'];
const scenes=names.map(name=>{
 const {id,start_year,start_month,active_cities}=JSON.parse(read('data/'+name));
 return {id,start_year,start_month,active_cities};
});
const {routes}=JSON.parse(read('config/route-geometry.json'));
const deep=process.argv.includes('--bridges');
const rows=verify(root,scenes,routes,deep);
if(deep){
 console.log('scenario\tactive\tprojection\tepoch\tbroken\tdryRiver\tland\triver\tsea\triverPoints\tdecks\tmaxDeck');
 for(const row of rows)console.log(row.join('\t'));
}else console.log('Map 3.15 · '+rows.length+' opening/projection pairs, '+Object.keys(routes).length+' routes each');


function survey(root,routes){
 const chart=root.GameMapRegistration,extent=root.GameMapExtent;
 const wet=root.GameBridgeFit.banks(extent.active?'eqc':'laea');
 const close=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1])<.02;
 const errors=[],dry=[],land=new Set(),legs={};
 let visits=0;
 for(const [id,{from,to,mode,parts}] of Object.entries(routes)){
  let at=chart.position({id:from});
  legs[mode]=(legs[mode]||0)+1;
  for(const [i,part] of parts.entries()){
   const d=chart.path(part.d,i===parts.length-1?to:null);
   if(part.mode==='land'&&d)land.add(d);
   for(const stroke of d.split(/(?=M)/)){
    if(!stroke)continue;
    const ps=Array.from(stroke.matchAll(/(-?[\d.]+) (-?[\d.]+)/g),m=>[+m[1],+m[2]]);
    if(!close(at,ps[0]))errors.push([id,i,part.mode,at,ps[0]]);
    if(part.mode==='river'){
     visits+=ps.length;
     for(const p of ps)if(!wet(...p))dry.push([id,i,p]);
    }
    at=ps.at(-1);
   }
  }
  const end=chart.position({id:to});
  if(!close(at,end))errors.push([id,'end',mode,at,end]);
 }
 return {errors,dry,visits,land,legs};
}

function fit(root,land){
 const projection=root.GameMapExtent.active?'eqc':'laea';
 const roads=[],seen=new Set();
 const node=d=>({
  d,attrs:{},style:{setProperty(k,v){this[k]=v;}},
  getAttribute(k){return k==='d'?this.d:this.attrs[k];},
  setAttribute(k,v){if(k==='d')this.d=v;else this.attrs[k]=v;},
  append(child){this.children.push(child);},children:[]
 });
 for(const full of land){
  const d=root.GameMapRegistration.uniqueSegments(full,seen);
  if(d)roads.push(node(d));
 }
 const bridges=Object.values(root.GameMapGeoBridges.bridges).map(b=>node(b.d));
 const layer={...node(''),ownerDocument:{createElementNS(){return node('');}}};
 const svg={dataset:{projection},querySelectorAll:s=>s.startsWith('#map-land-geometry')?roads:bridges,
  querySelector:k=>k==='#bridge-layer'?layer:null};
 root.GameMapLandscape.prepareRoads(svg,true);
 root.GameMapLandscape.prepareRoads(svg,false);
 const d=layer.children[0].children.at(-1).d;
 if(!d||/NaN|Infinity/.test(d)||layer.children.length!==1)throw Error('invalid bridge drawing');
 const decks=d.match(/M/g).length;
 let maximum=0;
 for(const piece of d.split('M').slice(1)){
  const line=piece.split('L').map(p=>p.split(' ').map(Number));
  const length=line.slice(1).reduce((s,p,i)=>s+Math.hypot(p[0]-line[i][0],p[1]-line[i][1]),0);
  maximum=Math.max(maximum,length);
 }
 return {decks,maximum:+maximum.toFixed(2)};
}

function verify(root,scenes,routes,deep=false){
 const E=root.GameMapExtent,T=root.GameMapChronology;
 const ids=Object.keys(root.GameMapGeography.cities);
 const geometry=new Map(),summary=[];
 const check=(b,msg)=>{if(!b)throw Error(msg);};
 check(Object.keys(routes).length===569,'check coverage when the route catalogue changes');
 check(scenes.length===30,'check scenario coverage');
 check(ids.length===214,'check city coverage');
 check(T.seats(20810).danyang[0]==='宛陵'&&T.seats(22107).danyang[0].includes('建業'),'Danyang');
 check(T.seats(20810).jiangxia[0].includes('沙羨')&&T.seats(20906).jiangxia[0].includes('石陽'),'Jiangxia');
 check(T.seats(18402).lujiang[0].includes('舒')&&T.seats(20810).lujiang[0].includes('皖'),'Lujiang');
 check(T.opening({id:'mainland211-07-tongguan',year:234,month:5})===21107,'campaign epoch');
 const openings=[['825 273:873 245','873 245:932 218'],['873 245:932 218','932 218:964 199'],['932 218:964 199','964 199:995 187']];
 const original=JSON.stringify(root.GameMapGeography.cities);
 for(const scene of scenes){
  for(const wide of [true,false]){
   E.select(wide);
   T.select(scene);
   const chart=root.GameMapRegistration;
   T.select(scene);
   check(chart===root.GameMapRegistration,'idempotence');
   check(chart.epoch===scene.start_year*100+scene.start_month,scene.id+' opening');
   const projection=wide?'eqc':'laea',wet=root.GameBridgeFit.banks(projection);
   for(const [left,right] of openings){
    const anchor=left.split(':')[1].split(' ').map(Number);
    const point=chart.point(anchor);
    const c=root.GameRiverCurves;
    check(c[left].at(-1).join()===c[right][0].join(),'Yellow discontinuity');
    check(wet(...point)&&point.join()===(wide?E.fromBase(c[right][0]):c[right][0]).join(),'misplaced wharf');
   }
   const ps=ids.map(id=>{
    const p=chart.position({id});
    check(p.every(Number.isFinite)&&!wet(...p),scene.id+' wet seat '+id);
    const eq=E.fromBase(chart.regional[id]);
    if(wide)check(Math.hypot(eq[0]-p[0],eq[1]-p[1])<.005,id+' projection drift');
    return p;
   });
   const {errors,dry,visits,land,legs}=survey(root,routes);
   check(legs.land===303&&legs.river===85&&legs.sea===181,'route mix '+JSON.stringify(legs));
   check(!errors.length,scene.id+' disconnected '+JSON.stringify(errors[0]));
   check(!dry.length,scene.id+' dry river '+JSON.stringify(dry[0]));
   check(visits>=3900,scene.id+' missing reaches');
   check(!Object.keys(routes).some(k=>/^(shangyong:badong|badong:shangyong):river/.test(k)),'spurious through waterway');
   const signature=projection+JSON.stringify(ps);
   if(deep&&!geometry.has(signature))geometry.set(signature,fit(root,land));
   const known=geometry.get(signature);
   summary.push([scene.id,scene.active_cities.length,projection,chart.epoch,errors.length,dry.length,legs.land,legs.river,legs.sea,visits,known?.decks,known?.maximum]);
  }
 }
 check(JSON.stringify(root.GameMapGeography.cities)===original,'source atlas changed');
 return summary;
}
