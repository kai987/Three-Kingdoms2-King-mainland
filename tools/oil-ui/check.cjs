'use strict';
// Verify the built game without creating orders or modifying the asset tree.
const assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
const fs=require('node:fs'),path=require('node:path');
const build=process.argv[2]||'build/oil-ui/web';
const html=fs.readFileSync(path.join(build,'index.html'),'utf8');
assert.match(html,/data-oil-set="[a-f0-9]{64}"/);
const dims=new Map([['relief',[4368,4200]],['lambert',[1352,1024]]]);
const sheet=fs.readFileSync('tools/oil-ui/sprites.sh','utf8').split("<<'RECTS'\n")[1].split('\nRECTS')[0];
for(const row of sheet.split('\n')){
 const [,key,x,y,r,b]=row.split(' ');
 assert.ok(!dims.has(key));
 dims.set(key,[r-x,b-y]);
}
assert.equal(dims.size,38);
assert.equal(fs.readdirSync(path.join(build,'assets/oil')).length,dims.size);
for(const [name,[w,h]] of dims){
 const file='assets/oil/'+name+'.webp';
 const deployed=path.join(build,file);
 assert.ok(fs.readFileSync(deployed).equals(fs.readFileSync(path.join('game',file))),name);
 const info=execFileSync('webpinfo',[deployed],{encoding:'utf8'});
 assert.match(info,new RegExp('Width: +'+w+'\\b'));
 assert.match(info,new RegExp('Height: +'+h+'\\b'));
 assert.match(info,/Alpha: 1/);
 execFileSync('dwebp',['-quiet',deployed,'-o','/dev/null']);
 console.log(file,w,h,'alpha decode package OK');
}
global.window={GameMarchSupply:require('../../game/march-supply.js')};
const grain=require('../../game/map-grain.js');
const modes=['land','river','sea'],icons=['wagon','merchant-river','merchant-sea'];
const active=['a','b','c','d'].map((id,x)=>({id,x:x*100}));
const cities=Object.fromEntries(active.map(({id})=>[id,{owner:'wu',grain:50}]));
const voyage={id:1,owner:'wu',source:'a',target:'d',cargo:{grain:10},
 quote:{days:12,path:active.map(a=>a.id),routes:modes.map(mode=>({days:4,mode}))},supply:{}};
const game={player:'wu',cities,extension:{logistics:{convoys:[voyage]}}};
const routes={};
const stage={dataset:{},querySelector:id=>id==='#grain-routes'?routes:{insertAdjacentHTML(){}}};
for(const [i,mode] of modes.entries()){
 voyage.supply.route_days=i*4+2;
 const before=JSON.stringify(game);
 const report=grain.prepare({active,game,catalog:{}});
 assert.equal(report.teams[0].mode,mode);
 grain.paint({stage,position:site=>[site.x,33],escape:String},report,'stock',{});
 assert.ok(routes.innerHTML.includes('href="#oil-'+icons[i]+'"'));
 assert.ok(routes.innerHTML.includes('cx="'+(100*i+50)+'" cy="33"'));
 assert.equal(JSON.stringify(game),before);
 console.log('Synthetic convoy',mode,icons[i],'midpoint and campaign state OK');
}
