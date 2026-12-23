// Recompute the inventory from both the game's registration and the art input.
// Coordinates here are agreed display anchors, never measurements of ancient ruins.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict'),path=require('node:path');
const root=path.resolve(__dirname,'../../..'),game=path.join(root,'game'),dir=path.join(root,'build/m316');
const read=f=>fs.readFileSync(f,'utf8'),json=f=>JSON.parse(read(f));
const write=(name,rows)=>fs.writeFileSync(path.join(dir,name),rows.map(a=>a.join('\t')).join('\n')+'\n');
for(const tag of ['map-registration','map-geography','map-canal-data','map-canal-art','world-chart','land-chart','map-river-curves','project-map','map-geo-bridges','map-extent','map-history-data','map-road-field','map-road-fit','map-bridge-banks','map-bridge-fit','map-fort-sites','map-chronology'])
 require(path.join(game,tag+'.js'));
const e=GameMapExtent;
e.select(true);
GameMapChronology.select({id:'mainland208-10'});
const chart=GameMapRegistration,wet=GameBridgeFit.banks('eqc');
// The campaign uses the Kinai variant. Do not overwrite it with the alternative Kyushu sites.
const history=new Map(GameHistoricalPlaces.filter(p=>p.region!=='Q').map(p=>[p.id,p]));
for(const row of read(path.join(game,'config/atlas/frontiers.txt')).trim().split('\n')){
 if(row.startsWith('#')||!row)continue;
 const [region,id,name,seat,locality,x,y]=row.split('|')[0].trim().split(/\s+/);
 if(!history.has(id))history.set(id,{id,name,seat,locality,ll:[+x,+y],source:region+'?',region});
}
const ref=GameMapChronology.seats(20810);
const coord=p=>e.inverse(p).map(n=>n.toFixed(4));
const toKm=(a,b)=>111.195*Math.hypot((a[0]-b[0])*Math.cos((a[1]+b[1])*Math.PI/360),a[1]-b[1]);
const places=[['ID','區域名稱','跨期參考','參考地點','原表分類','原圖經度','原圖緯度','原圖與參考差km','208參照點','208經度','208緯度','路口經度','路口緯度','路口偏移km','判讀','城圖X','城圖Y','圖示比例']];
const review=[];
for(const [id,old] of Object.entries(GameMapGeography.cities)){
 const r=history.get(id);assert(r,id);
 const original=e.inverse(e.fromBase(old)),p=chart.position({id}),target=ref[id]?.slice(1,3)||original;
 const distance=toKm(original,r.ll);
 if(distance>20)review.push(id);
 assert(!wet(...p),'submerged '+id);
 const note=r.region!=='C'?'外圍示意':r.source.startsWith('P')||id==='zhuya'?'代用點':ref[id]?'見分期考證':r.source.includes('?')?'原表存疑':'沿用原表定位';
 places.push([id,r.name,r.seat,r.locality,r.source,...coord(e.fromBase(old)),distance.toFixed(1),ref[id]?.[0]||'—',
  ...target.map(n=>n.toFixed(4)),...coord(p),toKm(target,e.inverse(p)).toFixed(1),note,
  ...GameFortSites[id+':'+p.join(',')]]);
}
write('places.tsv',places);
const dated=[['劇本','年月',...Object.keys(ref)]];
for(const file of [...json(path.join(game,'data/campaigns/index.json')).catalogs,'supplements/279-11.json']){
 const scene=json(path.join(game,'data',file));
 const stamp=GameMapChronology.opening(scene),entries=GameMapChronology.seats(stamp);
 dated.push([scene.id,stamp,...Object.keys(ref).map(k=>scene.active_cities.includes(k)?entries[k][0]:'—')]);
}
write('epochs.tsv',dated);
assert.equal(places.length,215);
assert.equal(dated.length,31);
console.log('Cities',places.length-1,'openings',dated.length-1,'cross-period reference delta >20km',review.join(','));
