// Verify absolute survey coordinates, projection changes and dated visual state.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
const src=__dirname+'/../game/';
const html=fs.readFileSync(src+'index.html','utf8');
let last=-1;
for(const name of ['map-relief','map-corridors','map-registration','map-geography','map-canal-data',
 'map-canal-art','map-canals','world-chart','land-chart','map-river-curves','project-map','map-geo-bridges','map-extent']){
 const pos=html.indexOf('/'+name+'.js');
 assert(pos>last,name);last=pos;
 require(src+name+'.js');
}
const works=Object.entries(GameCanalData),extent=GameMapExtent;
assert.equal(works.length,14);
assert.equal(Object.keys(GameCanalArt).length,10);
let reads=0;
const routes=works.map(([id,w])=>{
 const [from,to]=w.route.split(':');
 return {from,to,get mode(){reads++;return 'river'},
  canal:w.course.length?id.slice('historical_canal_'.length):null,
  draw:[{mode:'river',points:w.course.length?w.course:[[812,277],[836,249]]}]};
});
const path=ps=>'M'+ps.map(p=>p.join(' ')).join('L');
const prev=([y,m])=>m>1?[y,m-1]:[y-1,12];
let renders=0;
function render([year,month],day=1){
 reads=0;
 const svg=GameCanals.layer(routes,{year,month,day},path);
 assert.equal(reads,14,'one route scan per render');
 renders++;
 return svg;
}
for(const view of ['eqc','laea']){
 extent.select(view==='eqc');
 const reg=GameMapRegistration;
 for(const [id,w] of works){
  const cut=w.course.length>0,art=GameCanalArt[w.route];
  assert.equal(Boolean(art),cut);
  const mark='data-work-channel="'+id+'"',image='data-canal="'+id+'"';
  assert(!render(prev(w.start),21).includes(mark));
  for(const svg of [render(w.start),render(prev(w.opens),21)]){
   assert(svg.includes(mark+' class="excavation"'));
   assert(!svg.includes(image));
  }
  const opened=render(w.opens);
  assert(opened.includes(mark+' class="'+(cut?'canal-bed':'canal-dredged')+'"'));
  assert.equal(opened.includes(image),cut);
  if(cut){
   const {rect:[x,y,width,height],file,hash}=art[view];
   assert(opened.includes(image+' href="/'+file+'?v='+hash+'" x="'+x+'" y="'+y+'" width="'+width+'" height="'+height+'"'));
   assert.equal(require('node:crypto').createHash('sha256').update(fs.readFileSync(src+file)).digest('hex'),hash);
   for(const pts of [art.line,art.line.slice().reverse()]){
    const survey=pts===art.line?w.course:w.course.slice().reverse();
    const expected=view==='eqc'?extent.convert(path(pts)):path(pts);
    assert.equal(reg.path(path(survey)),expected);
    for(const end of [0,-1])assert.deepEqual(pts.at(end),extent.equalArea(...survey.at(end)).map(v=>+v.toFixed(3)));
    if(pts===art.line)assert(opened.includes('d="'+expected+'" '+mark));
   }
  }
  assert(!render(prev(w.start)).includes(mark),'earlier save restores terrain');
 }
 const all=render([249,1]);
 assert.equal(all.match(/data-canal=/g).length,10);
 assert.equal(all.match(/class="canal-dredged"/g).length,4);
 assert.equal(render([184,2]),'');
}
console.log('canal survey, stages and one route scan verified',works.length,'works, 2 projections,',renders,'renders');
