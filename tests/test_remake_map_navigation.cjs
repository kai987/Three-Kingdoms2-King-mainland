/* Dependency-free invariants for the map's presentation-only camera. */
'use strict';
const assert=require('node:assert/strict');
const{Camera,MIN_ZOOM,MAX_ZOOM,attach,sceneMotion,nearCities}=require('../game/map-navigation.js');
const points=[['west',200,150],['east',245,150],['far',400,150]];
assert.deepEqual(nearCities(points,230,150,.25),['east','west']);
assert.deepEqual(nearCities(points,230,150,1),['east']);
assert.deepEqual(nearCities(points,0,0,.25),[]);
assert.deepEqual(nearCities(points,200,150,2),['west']);
const near=(a,b)=>assert(Math.abs(a-b)<1e-7,`${a} != ${b}`);
function bounded(c){const b=c.box(),w=c.world;assert(c.zoom>=MIN_ZOOM&&c.zoom<=MAX_ZOOM);for(const n of Object.values(b))assert(Number.isFinite(n));if(b.width<w.width){assert(b.x>=w.x-1e-7);assert(b.x+b.width<=w.x+w.width+1e-7)}else near(c.x,w.x+w.width/2);if(b.height<w.height){assert(b.y>=w.y-1e-7);assert(b.y+b.height<=w.y+w.height+1e-7)}else near(c.y,w.y+w.height/2);}
const world={x:-120,y:45,width:1352,height:1024};
for(const size of [[1280,720],[390,844],[844,390],[320,720]]){
 const view=new Camera(world,...size).fill(0,0);
 bounded(view);
 assert(view.box().width<=world.width+1e-7&&view.box().height<=world.height+1e-7);
 const restored=new Camera(world,size[1],size[0],view.snapshot());
 view.resize(size[1],size[0]);bounded(view);
 assert.deepEqual(view.snapshot(),restored.snapshot());
 assert(view.box().width<=world.width+1e-7&&view.box().height<=world.height+1e-7);
 view.zoomAt(2);view.resize(...size);near(view.zoom,2);
 view.reset();near(view.zoom,1);bounded(view);
}
const emptyInitial=new Camera(world,1000,500,null);near(emptyInitial.zoom,1);bounded(emptyInitial);
const c=new Camera(world,1000,500);near(c.box().height,1024);near(c.box().width,2048);near(c.zoom,1);bounded(c);
c.panPixels(1e8,-1e8);bounded(c);near(c.x,556);near(c.y,557);
c.focus(556,557,2);const anchor=c.point(.6,.4);c.zoomAt(3,.6,.4);near(c.point(.6,.4).x,anchor.x);near(c.point(.6,.4).y,anchor.y);bounded(c);
c.zoomAt(1e12);near(c.zoom,4);c.panPixels(1e10,-1e10);bounded(c);near(c.box().x,world.x);near(c.box().y+c.box().height,world.y+world.height);
c.zoomAt(-100);near(c.zoom,1);bounded(c);c.focus(1e20,-1e20,4);bounded(c);
c.focus(556,557,3);const snapshot=c.snapshot();c.resize(500,1000);near(c.zoom,snapshot.zoom);bounded(c);c.resize(1500,800);near(c.zoom,3);bounded(c);
for(const viewport of [[390,360],[1500,650],[1,1],[0,NaN]])for(const zoom of [0,1,2,4,999,NaN]){const camera=new Camera(world,...viewport,{zoom});camera.panPixels(-1e8,1e8);bounded(camera);camera.reset();near(camera.zoom,1);near(camera.x,556);near(camera.y,557);}
assert.throws(()=>new Camera({width:0,height:10},100,100),/Invalid map bounds/);

/* Pointer gesture completion must not steal the next intentional city tap. */
class Surface{
 constructor(){this.listeners=new Map();this.dataset={};this.captured=new Set();this.classes=new Set();this.classList={add:s=>this.classes.add(s),remove:s=>this.classes.delete(s)};}
 addEventListener(name,fn){if(!this.listeners.has(name))this.listeners.set(name,new Set());this.listeners.get(name).add(fn);}
 removeEventListener(name,fn){this.listeners.get(name)?.delete(fn);}
 fire(name,event={}){const e={pointerId:1,pointerType:'mouse',button:0,clientX:400,clientY:250,detail:1,preventDefault(){this.prevented=true},stopImmediatePropagation(){this.stopped=true},...event};for(const fn of this.listeners.get(name)||[])fn(e);return e;}
 setAttribute(name,value){this[name]=value;}
 getBoundingClientRect(){return{left:0,top:0,width:1000,height:500};}
 setPointerCapture(id){this.captured.add(id);}
 hasPointerCapture(id){return this.captured.has(id);}
 releasePointerCapture(id){this.captured.delete(id);}
}
const win=new Surface();win.performance={now:()=>100};const svg=new Surface();svg.ownerDocument={defaultView:win};
let changes=0;const nav=attach(svg,{world,initial:null,onChange:()=>changes++});near(nav.snapshot().zoom,1);nav.focus(556,557,3);
let commits=0;
svg.setAttribute=function(name,value){if(name==='viewBox')commits++;this[name]=value;};
nav.focus(556,557,3);nav.resize();assert.equal(commits,0,'identical camera');
nav.focus(557,557,3);assert.equal(commits,1);near(nav.snapshot().x,557);
nav.focus(556,557,3);assert.equal(commits,2);
svg.fire('pointerdown');win.fire('pointermove',{clientX:403});assert(!svg.captured.size);win.fire('pointerup',{clientX:403});assert(!nav.shouldSuppressClick({detail:1}));
svg.fire('pointerdown');win.fire('pointermove',{clientX:440});assert(svg.captured.has(1));win.fire('pointerup',{clientX:440});assert(nav.shouldSuppressClick({detail:1}));assert(!nav.shouldSuppressClick({detail:0}));assert(svg.fire('click').stopped);
svg.fire('pointerdown');win.fire('pointerup');assert(!nav.shouldSuppressClick({detail:1}));
const touch=(pointerId,x,y)=>({pointerId,pointerType:'touch',clientX:x,clientY:y});
svg.fire('pointerdown',touch(1,350,250));svg.fire('pointerdown',touch(2,650,250));const before=nav.snapshot().zoom;win.fire('pointermove',touch(2,750,250));assert(nav.snapshot().zoom>before);win.fire('pointerup',touch(2,750,250));const remain=nav.snapshot();win.fire('pointermove',touch(1,350,250));assert.deepEqual(nav.snapshot(),remain);win.fire('pointercancel',touch(1,350,250));assert(nav.shouldSuppressClick({detail:1}));
svg.fire('pointerdown',touch(3,300,200));win.fire('pointerup',touch(3,300,200));assert(!nav.shouldSuppressClick({detail:1}));
let taps=0;nav.actions.tap=()=>taps++;
svg.fire('click',{pointerType:'mouse',detail:1});
svg.fire('click',{pointerType:'touch',detail:0});
assert.equal(taps,0);
svg.fire('click',{pointerType:'touch',detail:1});assert.equal(taps,1);
svg.fire('pointerdown',touch(4,350,250));win.fire('pointermove',touch(4,400,250));win.fire('pointerup',touch(4,400,250));
svg.fire('click',{pointerType:'touch',detail:1});assert.equal(taps,1,'Panning never opens the picker');
svg.hasAttribute=name=>name==='data-districts';
svg.ownerDocument.elementFromPoint=(x,y)=>({dataset:{district:x===350&&y===250?'changsha':'wuling'}});
const districts=[];nav.actions.district=id=>districts.push(id);
svg.fire('pointerdown',touch(5,350,250));win.fire('pointerup',touch(5,350,250));
svg.fire('click',touch(5,346,254));assert.deepEqual(districts,['changsha']);
svg.fire('pointerdown',touch(6,350,250));win.fire('pointermove',touch(6,400,250));win.fire('pointerup',touch(6,400,250));
svg.fire('click',touch(6,400,250));assert.deepEqual(districts,['changsha'],'Pan must not select');
svg.ownerDocument.elementFromPoint=()=>({dataset:{districtHit:'xinggu'}});
svg.fire('pointerdown',touch(7,350,250));win.fire('pointerup',touch(7,350,250));
svg.fire('click',touch(7,346,254));assert.deepEqual(districts,['changsha','xinggu']);
svg.hasAttribute=()=>false;
const realms=[];
nav.actions.realm=(id,title)=>realms.push([id,title]);
svg.ownerDocument.elementFromPoint=()=>({closest:()=>({dataset:{realmHit:'lujiang'}})});
svg.fire('pointerdown',touch(8,350,250));win.fire('pointerup',touch(8,350,250));
svg.fire('click',touch(8,346,254));
assert.deepEqual(realms,[['lujiang',undefined]]);
svg.fire('pointerdown',touch(9,350,250));win.fire('pointermove',touch(9,400,250));
win.fire('pointerup',touch(9,400,250));svg.fire('click',touch(9,400,250));
assert.equal(realms.length,1);
nav.zoomBy(1e6);near(nav.snapshot().zoom,4);nav.zoomBy(1e-6);near(nav.snapshot().zoom,1);const final=changes;nav.destroy();svg.fire('wheel',{deltaY:-100});win.fire('pointermove',{clientX:600});assert.equal(changes,final);assert(!svg.captured.size);
console.log('map navigation: fit/anchor/zoom/pan/resize bounds, drag-versus-click, pinch transition, cancel and listener cleanup passed');

// Check both the number of composite submissions and their world coordinates.
{
 const surface=new Surface(),frames=new Map(),timers=new Map();
 surface.ownerDocument={defaultView:win};
 let seq=0,layer=null,moves=0,paints=0,allowed=true;
 win.requestAnimationFrame=f=>{frames.set(++seq,f);return seq};
 win.cancelAnimationFrame=id=>frames.delete(id);
 win.setTimeout=f=>{timers.set(++seq,f);return seq};
 win.clearTimeout=id=>timers.delete(id);
 const flush=queue=>{
  assert.equal(queue.size,1);
  const [[id,f]]=queue;queue.delete(id);f();
 };
 const initial={x:600,y:500,zoom:3},reference=new Camera(world,1000,500,initial);
 const motion={
  active:()=>allowed,rect:()=>layer&&surface.getBoundingClientRect(),
  move(box){moves++;layer=box;return true;},reset(){layer=null;}
 };
 const n=attach(surface,{world,initial,motion,onChange(){paints++}});
 surface.fire('pointerdown');
 for(const clientX of [412,430,470])win.fire('pointermove',{clientX});
 reference.panPixels(70,0);
 flush(frames);assert.equal(moves,1);assert.equal(paints,1);near(layer.x,reference.box().x);
 surface.fire('lostpointercapture',{type:'lostpointercapture',target:{}});
 win.fire('pointermove',{clientX:490});reference.panPixels(20,0);
 win.fire('pointerup');assert.equal(frames.size,0);assert.equal(layer,null);
 near(n.snapshot().x,reference.x);assert.equal(paints,2);
 const wheel=()=>surface.fire('wheel',{deltaY:-10,clientX:500});
 for(let i=0;i<3;i++){wheel();reference.zoomAt(reference.zoom*Math.exp(.025),.5,.5);}
 flush(frames);near(layer.width,reference.box().width);assert.equal(moves,2);
 flush(timers);assert.equal(layer,null);assert.equal(paints,3);
 near(Number(surface.viewBox.split(' ')[2]),reference.box().width);
 wheel();flush(frames);n.reset();assert.equal(timers.size,0);near(n.snapshot().zoom,1);
 allowed=false;wheel();assert.equal(frames.size,0);assert.equal(paints,5);
 allowed=true;wheel();n.destroy();assert.equal(frames.size,0);assert.equal(timers.size,0);
 console.log('map motion: burst, world position, settle, command, fallback and disposal passed');
}

// Main SVG zoom bursts integrate every delta, then paint once before the
// next frame or synchronously on an intervening tap, release or command.
{
 const surface=new Surface(), frames=new Map();
 let seq=0, paints=0;
 win.requestAnimationFrame=f=>{frames.set(++seq,f);return seq};
 win.cancelAnimationFrame=id=>frames.delete(id);
 surface.id='world-map';
 surface.ownerDocument={defaultView:win,createElement:()=>({append(){}})};
 surface.before=()=>{};
 surface.parentElement={classList:{contains:name=>name==='map-frame'}};
 const n=attach(surface,{world,onChange:()=>paints++}), reference=new Camera(world,1000,500);
 const geometry=surface.getBoundingClientRect.bind(surface);
 let layouts=0;
 surface.getBoundingClientRect=()=>{layouts++;return geometry();};
 function burst(){
  const before=layouts;
  for(const x of [600,350,500]){
   surface.fire('wheel',{deltaY:-25,clientX:x});
   reference.zoomAt(reference.zoom*Math.exp(.0625),x/1000,.5);
  }
  assert.equal(frames.size,1);
  assert.equal(layouts-before,1,'a wheel burst measures once at its first sample');
  near(n.snapshot().x,reference.x);near(n.snapshot().zoom,reference.zoom);
 }
 burst();assert.equal(paints,1);
 const fn=frames.values().next().value;frames.clear();fn();
 assert.equal(paints,2);near(Number(surface.viewBox.split(' ')[2]),reference.box().width);
 burst();surface.fire('pointerdown',touch(1,350,250));
 assert.equal(paints,3);assert.equal(frames.size,0);
 surface.fire('pointerdown',touch(2,650,250));
 win.fire('pointermove',touch(1,300,250));win.fire('pointermove',touch(2,700,250));
 assert.equal(paints,3);assert.equal(frames.size,1);
 win.fire('pointerup',touch(2,700,250));win.fire('pointerup',touch(1,300,250));
 assert.equal(paints,4);assert.equal(frames.size,0);
 near(Number(surface.dataset.zoom),reference.zoom*4/3);
 surface.fire('wheel',{deltaY:50});n.destroy();assert.equal(frames.size,0);
 console.log('map SVG: wheel and pinch batching, tap, release and cancellation passed');
}

// The WebGL index never removes or reorders selectable city nodes. Endpoints
// alone cannot decide visibility when a route crosses both sides of a view.
{
 const layers=require('../game/map-layers.js');
 const box={x:20,y:20,width:15,height:10};
 const parts=layers.segments('M0 25L50 25M41 23L47 25M-1,-1L-3,12');
 assert.deepEqual(parts.filter(p=>layers.overlaps(p,box)).map(p=>p.d),['M0 25L50 25']);
 assert.deepEqual(layers.segments('M0 2C1 0 2 0 1 2'),[{d:'M0 2C1 0 2 0 1 2'}]);
 assert.ok(layers.contains(layers.frame(box),{...box,x:26}));
 assert.ok(!layers.contains(layers.frame(box),{...box,x:40}));
 let changes=0,hidden;
 const node={dataset:{roadTown:'430 225 430 220'},toggleAttribute(name,v){
  assert.equal(name,'data-off-map');changes++;hidden=v;
 }};
 const cull=layers.cityIndex({querySelectorAll:()=>[node]});
 cull(box,4);cull(box,4);
 assert.equal(hidden,true);assert.equal(changes,1);
 cull({...box,x:425,y:215},4);
 assert.equal(hidden,false);assert.equal(changes,2);
 cull(null);assert.equal(changes,2);
}

// DPR can change in a fixed-size window. A media notification followed by a
// resize needs a single paint, no camera rewrite, and a fresh listener.
{
 const screen=new Surface(),surface=new Surface(),queries=[];
 screen.devicePixelRatio=1;
 screen.matchMedia=query=>{
  const monitor=new Surface();
  monitor.query=query;
  queries.push(monitor);
  return monitor;
 };
 surface.ownerDocument={defaultView:screen};
 let paints=0;
 const navigation=attach(surface,{world,onChange:()=>paints++});
 const before=navigation.snapshot();
 assert.equal(paints,1);
 screen.devicePixelRatio=3;
 queries[0].fire('change');screen.fire('resize');
 assert.equal(paints,2);
 assert.equal(queries[1].query,'(resolution: 3dppx)');
 assert.equal(queries[0].listeners.get('change').size,0);
 assert.deepEqual(navigation.snapshot(),before);
 navigation.destroy();
 assert.equal(queries[1].listeners.get('change').size,0);
 assert.equal(screen.listeners.get('resize').size,0);
}
{
 const {terrainDensity}=require('../game/map-layers.js');
 const view=(width,height)=>({x:0,y:0,width,height});
 // No quality step when the padded width crosses 850 CSS px.
 for(const width of [402,424,425,440]){
  near(terrainDensity(view(width,650),1,3),3);
 }
 const large=view(3840,2160);
 const ratio=terrainDensity(large,1,1);
 assert.ok(ratio<1&&ratio*ratio*7680*(2160+2*Math.ceil(2160*.32))<=9000000.01);
 near(terrainDensity(large,1,1,{}),1);
 near(terrainDensity(view(5000,40),1,2),6144/10000);
}

// Consecutive compositor frames reuse a snapshot, never a live SVGRect.
{
 let reads=0,writes=0,dx=10;
 const svg={dataset:{gpu:'webgl2'},viewBox:{get baseVal(){reads++;return {x:dx,y:0,width:100}}},
  getBoundingClientRect:()=>({width:100,height:100}),
  style:{set transform(v){writes++},removeProperty(){}}};
 const m=sceneMotion(svg,{classList:{add(){},remove(){}}},()=>true);
 const move=x=>m.move({x,y:0,width:100,height:100},100,100);
 assert.ok(move(5)&&move(5)&&move(6));
 assert.equal(reads,1);assert.equal(writes,2);
 m.reset();dx=15;assert.ok(move(6));assert.equal(reads,2);assert.equal(writes,3);
 assert.equal(move(70),false);
}

// Native scroll carries a pan. Pinching or committing returns the viewport
// to zero, without dropping fractional movement from the logical camera.
{
 const svg={dataset:{gpu:'webgl2'},viewBox:{baseVal:{x:0,y:0,width:100}},
  getBoundingClientRect:()=>({width:100,height:100})};
 const points=[];
 const viewport={classList:{remove(){}},scrollTo({left,top}){points.push([left,top]);},
  setAttribute(name){this.mode=name;},removeAttribute(){this.mode=null;}};
 let writes=0,pan=true;
 const surface={style:{set transform(value){writes++;},removeProperty(){}}};
 const m=sceneMotion(svg,viewport,()=>pan,()=>true,surface);
 for(const x of [5,-6.5])assert.ok(m.move({x,y:0,width:100,height:100},100,100));
 assert.deepEqual(points,[[55,32],[43.5,32]]);
 assert.equal(viewport.mode,'data-scroll-drag');assert.equal(writes,1);
 pan=false;
 assert.ok(m.move({x:0,y:0,width:90,height:90},100,100));
 assert.equal(viewport.mode,null);assert.equal(writes,2);assert.deepEqual(points.at(-1),[0,0]);
 m.reset();
}
