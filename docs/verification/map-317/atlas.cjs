// Recompute the inventory from both the game's registration and the art input.
// Coordinates here are agreed display anchors, never measurements of ancient ruins.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict'),path=require('node:path');
const root=path.resolve(__dirname,'../../..'),game=path.join(root,'game'),dir=path.join(root,'build/m317');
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

const raw=read(path.join(dir,'native/extent.json'));
const sha=require('node:crypto').createHash('sha256').update(raw).digest('hex');
assert.equal(sha,json(path.join(game,'map-source/extent.json')).grid);
const lines=JSON.parse(raw).geography.riverArt.lines;
const waters=[['圖層鍵','類型','起經','起緯','訖經','訖緯','點數','首寬','尾寬','幾何檢查','處理']];
const channels=new Map();
for(const {key,points} of lines){
 const first=points[0],last=points.at(-1);
 assert(points.length>=2&&points.every(([x,y,w])=>x>=0&&x<=1872&&y>=0&&y<=1800&&Number.isFinite(w)&&w>=0),key);
 const type=first[2]===0?'航線定位':(['baigou','hangou','pinglu','quanzhou'].includes(key)?'渠':'水面');
 channels.set(key,points);
 const edited=['yellow:wei-jin-mouth','964 199:995 186','Yangtze','han:upper','710 426:845 525'].includes(key)?'208河口調整':
  /^(xia:|yong:|yunmeng:)/.test(key)?'江漢湖汊':'沿用';
 waters.push([key,type,...coord(first),...coord(last),points.length,first[2].toFixed(2),last[2].toFixed(2),'範圍及有限值通過',edited]);
}
for(const river of ['yellow','yangtze']){
 const course=[...channels.keys()].filter(k=>k.startsWith(river+':')&&!k.endsWith('mouth'));
 if(river==='yellow')course.splice(0,course.length,...['tongguan:hongnong','hongnong:hedong','hedong:henan','henan:henei','henei:wei','wei:dongjun','dongjun:qinghe','qinghe:pingyuan','pingyuan:jinan','wei-jin-mouth'].map(k=>'yellow:'+k));
 for(let i=1;i<course.length;i++){
  const a=channels.get(course[i-1]).at(-1),b=channels.get(course[i])[0];
  assert(Math.hypot(a[0]-b[0],a[1]-b[1])<.01,course[i]);
 }
}
// Test the painting as well as the zero-width Yangtze navigation chain.
// Two separate Jinsha polylines share a key. Never merge by name here.
const main=lines.filter(r=>['Tongtian','Jinsha','Chang Jiang','Yangtze','1067 403:1105 409','estuary'].includes(r.key));
assert.equal(main.length,7);
const joins=[['上段','下段','中心距','兩端半寬和','覆蓋']];
for(let i=1;i<main.length;i++){
 const a=main[i-1].points.at(-1),b=main[i].points[0];
 const gap=Math.hypot(a[0]-b[0],a[1]-b[1]),reach=(a[2]+b[2])/2;
 assert(gap<reach,main[i].key);
 joins.push([main[i-1].key,main[i].key,gap.toFixed(3),reach.toFixed(3),'相接']);
}
assert.equal(places.length,215);
assert.equal(dated.length,31);
assert.equal(lines.length,220);
write('joins.tsv',joins);
write('water.tsv',waters);
console.log('Cities',places.length-1,'openings',dated.length-1,'art records',lines.length,'cross-period reference delta >20km',review.join(','));
