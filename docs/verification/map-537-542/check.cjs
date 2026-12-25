'use strict';
// Browser sandbox serves only shipped modules and art; no campaign state writes.
const {chromium}=require(process.cwd()+'/tools/browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const atlas=require('../../../game/config/battle-survey.json');
const {camera,center,neighbors}=require('../../../game/battle-land.js');
const version=Number(process.argv[2]||542);
fs.mkdirSync('build/m542',{recursive:true});
const lens=camera();
let hits=0;
for(const zoom of [1,1.8,3])for(let i=0;i<589;i++){
 const [x,y]=center(i);
 lens.set(zoom,x,y);
 const [u,v]=lens.project(x,y);
 assert(u>=0&&u<496&&v>=0&&v<304);
 assert.deepEqual(lens.pick(u,v),{x:i%31,y:Math.floor(i/31)});
 assert(neighbors(i).every(j=>Math.abs(j%31-i%31)+Math.abs(Math.floor(j/31)-Math.floor(i/31))===1));
 hits++;
}
function plan(id){
 const [key,roads]=atlas.boards[id],[climate,str]=atlas.tiles[key];
 assert.equal(str.length,589);
 const tiles=Array.from(str),crossings=[];
 for(const i of roads){
  assert(i>=0&&i<589);
  if(tiles[i]==='3')crossings.push(i);
  if(i!==294)tiles[i]='2';
 }
 return {climate,tiles:tiles.join(''),roads,crossings};
}
const boards=atlas.boards.map((_,i)=>plan(i));
console.log('projected centres',hits,'valid layouts',boards.length);
async function main(){
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{
  const page=await browser.newPage({viewport:{width:1280,height:900}});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.route('http://localhost/**',route=>{
   const path=new URL(route.request().url()).pathname;
   if(path==='/')return route.fulfill({contentType:'text/html',body:'<!doctype html><meta charset=utf-8><body style="margin:0">'});
   return /^\/(assets\/warfield\/[a-z]+\.webp|battle-[a-z]+\.js)$/.test(path)?route.fulfill({path:'game'+path}):route.abort();
  });
  await page.goto('http://localhost/');
  for(const name of ['land','companies','encounter','castle','flotilla'])if(fs.existsSync('game/battle-'+name+'.js'))await page.addScriptTag({url:'/battle-'+name+'.js'});
  const stats=await page.evaluate(async({boards,danyang,version})=>{
   const L=GameBattleLand,art=await L.load(['ground','terrain']);
   if(!art)throw Error('missing atlases');
   const board=boards[danyang],t=L.bake('gis-'+danyang,board,art,2);
   const g=L.sheet(496,304,2);
   document.body.appendChild(g.canvas);
   g.drawImage(t.image,0,0,496,304);
   let redraw;
   const ready=new Promise(resolve=>{redraw=resolve;});
   const cache=L.create(redraw);cache.get('dan',board);await ready;
   const first=cache.get('dan',board);
   for(let i=0;i<50;i++)if(first!==cache.get('dan',board))throw Error('static re-build');
   if(cache.builds!==1)throw Error('cache miss');
   const fallback=L.bake('gis-'+danyang,board,art,1,false);
   if(fallback.backend!=='canvas2d')throw Error('no fallback');
   const pixel=g.getImageData(9,9,1,1).data;
   if(!pixel[3]||!(pixel[0]+pixel[1]+pixel[2]))throw Error('empty target');
   if(version>=538){
    const C=GameBattleCompanies,im=await L.asset('companies');
    for(const [x,y,w,h] of C.frames)if(x+w>im.width||y+h>im.height)throw Error('bad source');
    const rows=C.frames.map((_,i)=>({x:200+36*(i%4),y:i<4?148:90,blue:i>=4,flip:i>=4,
     letter:'孫周黃甘曹夏張許'[i],kind:C.models[i%4],commander:i%4===3,teams:i+2,selected:i===1}));
    C.tactical(g,im,rows,.4);
    console.log('eight models');
   }
   let row,opts,art2;
   if(version>=539){
    art2=await L.load(['companies','valley']);
    row={mode:'field',stage:'orders',round:3,units:[]};
    opts={leaders:{attackers:'孫',defenders:'曹'},battle:{attacker:'wu',defender:'wei'},own:'attackers',selected:'a3'};
    for(const side of ['attackers','defenders']){
     for(let j=0;j<11;j++){
      const x=[1,2,2,2,3,3,3,4,4,5,3][j],y=[5,1,2,3,4,5,6,7,8,9,9][j];
      row.units.push({side,id:side[0]+j,x:side==='attackers'?x:15-x,y,kind:j?GameBattleCompanies.models[j%3]:'general',health:99,troops:100});
     }
    }
    const E=GameBattleEncounter,raw=JSON.stringify(row);
    for(const kind of ['move','surround','retreat','melee','arrow']){
     const event={actor:'a7',target:'d3',kind,from:{x:4,y:7},to:{x:5,y:6},loss:5};
     opts.motion={event,progress:.5};
     const units=E.positions(row,opts);
     if(units.some((u,i)=>i>0&&u.y<units[i-1].y))throw Error('depth order');
     if(kind==='move'&&units.find(p=>p.id==='a7').x!==E.project(4.5,6.5)[0])throw Error('path');
     E.paint(g,art2,row,opts);
    }
    if(JSON.stringify(row)!==raw)throw Error('mutated soldiers');
    console.log('22 soldiers 5 event kinds unchanged');
   }
   if(version>=540){
    const A=GameBattleCastle,layer=A.create(()=>{});
    await L.asset('works');layer.ready();await Promise.resolve();
    row.mode='siege';opts.castle=layer.castle;opts.motion=null;
    for(const mirrored of [true,false])for(const engine of ['ram','ladder','parley','stone'])for(const opened of [true,false]){
     row.works={moat:true,grade:3,opened,engine};opts.mirrored=mirrored;
     const walls=A.walls(row.works,mirrored);
     if(walls.length!==(opened?engine==='ladder'?16:18:23))throw Error('wall lanes');
     if(walls.some(([x,y])=>x===(mirrored?9:6)&&y===5)===opened)throw Error('gate');
     GameBattleEncounter.paint(g,art2,row,opts);
     GameBattleEncounter.paint(g,art2,row,opts);
    }
    if(layer.builds!==16)throw Error('plate invalidation');
   }
   if(version>=541){
    const art=await L.load(['river','fleet']),F=GameBattleFlotilla;
    for(const formation of ['linked','line','wedge'])for(const order of ['land','volley','board','fire']){
     const log={formation,order,weather:{wind:1,flow:-1,storm:order==='fire'?0:1},owner:'wu',enemy:'wei',stages:[2,1,-1]};
     const src=JSON.stringify(log);
     for(const p of [0,.34,.94,.49]){
      const {phase,delta}=F.paint(g,art,log,p,{attackers:'周',defenders:'曹'});
      if(phase!==Math.floor(p*3)||delta!==log.stages[phase]||JSON.stringify(log)!==src)throw Error('stage mapping');
     }
    }
   }
   const samples=[];
   if(version>=542){
    const E=GameBattleEncounter,cursor=E.cursor(),before=structuredClone(row),after=structuredClone(row);
    const from={x:1,y:1},to={x:2,y:2};
    after.events=[{kind:'move',actor:'a1',from,to},{kind:'melee',actor:'a1',from,to,target:'d1',loss:22}];
    const source={before,after},value=JSON.stringify(source);
    for(const [t,n] of [[.1,100],[.52,100],[.88,78],[.99,78],[.81,100],[.88,78]]){
     const {row}=cursor.at(source,t,.65);
     if(row.units.find(u=>u.id==='d1').troops!==n||JSON.stringify(source)!==value)throw Error('replay cursor');
    }
    cursor.reset();
    // Paired build + draw vs reuse + draw. Sync the CPU readout at end of every group.
    // Both sides use the same seed, 2D backend, backing size, destination and draw count.
    const buffer=L.sheet(496,304,2),id='gis-'+danyang;
    const build=()=>L.bake(id,board,art,2,false).image,plate=build();
    function measure(reuse){
     const start=performance.now();
     for(let pass=0;pass<4;pass++){
      buffer.drawImage(reuse?plate:build(),0,0,496,304);
      buffer.getImageData(477,201,1,1);
     }
     return (performance.now()-start)/4;
    }
    measure(true);measure(false);
    for(let i=0;i<3;i++){
     const pair={};
     for(const hit of i%2?[true,false]:[false,true])pair[hit?'reuseMs':'rebuildMs']=measure(hit);
     samples.push(pair);
    }
   }
   return {samples,backend:t.backend,builds:cache.builds,pixel:Array.from(pixel),fallback:fallback.backend};
  },{boards,danyang:atlas.dates['20810'].danyang,version});
  console.log(JSON.stringify(stats));
  await page.locator('canvas').first().screenshot({path:'build/m542/'+version+'.png'});
  assert.deepEqual(errors,[]);
 }finally{await browser.close();}
}
main().catch(e=>{console.error(e);process.exitCode=1;});
