'use strict';
const sharp=require('sharp'),fs=require('node:fs'),cp=require('node:child_process'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const report='docs/verification/map-510/',dir='game/assets/map-426/';
const sha=p=>crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex');
const json=p=>JSON.parse(fs.readFileSync(report+'atlas/'+p+'.geojson','utf8')).features;
const panels=json('panels'),sites=json('places');
require('../../game/map-rim-data.js');
const {markers,routes}=globalThis.GameRimData;
const points=new Map(sites.map(s=>[s.properties.id,s.properties]));
for(const site of sites){
 const p=site.properties,[lon,lat]=site.geometry.coordinates;
 assert(Math.abs((lon-72)*26-p.gameX)<.001&&Math.abs((50-lat)*30-p.gameY)<.001);
}
function match(id,[x,y]){
 const p=points.get(id);
 assert(Math.abs((p.displayX??p.gameX)-x)<.001&&Math.abs((p.displayY??p.gameY)-y)<.001,id);
}
for(const [id,,x,y] of markers)match(id,[x,y]);
for(const [id,,line] of routes){
 const [a,b]=id.split('-');match(a,line[0]);match(b,line.at(-1));
}
assert.deepEqual([panels.length,sites.length,json('ranges').length,markers.length,routes.length,json('crossings').length],[196,38,8,14,16,6]);
const file=(x,y)=>dir+'eqc-'+x+'-'+y+'.webp';
const indexes=new Set();
async function edge(x,y,horizontal,end){
 const rect=horizontal?{left:1,top:end?2400:1,width:2496,height:1}:{left:end?2496:1,top:1,width:1,height:2400};
 return sharp(file(x,y)).extract(rect).raw().toBuffer();
}
(async()=>{
 const rows=['tile\ttype\tsha256'],diffs=[];
 for(const {properties:p} of panels){
  const i=p.x/156,j=p.y/150,k=file(i,j);
  const digest=sha(k);
  const m=await sharp(k).metadata();
  assert.deepEqual([m.width,m.height],[2498,2402]);
  const old=i>=0&&j>=0;
  if(old)assert.equal(cp.execFileSync('git',['diff','--name-only','4056f31b3','--',k]).length,0);
  rows.push([p.tile,old?'original':'new',digest].join('\t'));
  indexes.add(digest);
  if(old)continue;
  for(const horizontal of [true,false]){
   const x=i+(horizontal?0:1),y=j+(horizontal?1:0);
   if(x>11||y>11)continue;
   const [a,b]=await Promise.all([edge(i,j,horizontal,true),edge(x,y,horizontal,false)]);
   const d=a.reduce((total,c,n)=>total+Math.abs(c-b[n]),0)/a.length;
   diffs.push([p.tile,'eqc-'+x+'-'+y,x>=0&&y>=0?'join':'rim',d.toFixed(4)]);
  }
 }
 assert.equal(indexes.size,196);
 fs.writeFileSync(report+'panels.tsv',rows.join('\n')+'\n');
 fs.writeFileSync(report+'seams.tsv',['first\tsecond\ttype\tmean_absolute_RGB',...diffs.map(r=>r.join('\t'))].join('\n')+'\n');
 for(const key of ['join','rim']){
  const a=diffs.filter(r=>r[2]===key).map(r=>+r[3]);
  console.log(key,a.length,'seams, mean',a.reduce((v,w)=>v+w)/a.length,'max',Math.max(...a));
 }
 console.log('196 distinct panels, unchanged core, 38 projected sites, 14 new markers, all 16 paths anchored');
})().catch(e=>{console.error(e);process.exitCode=1});
