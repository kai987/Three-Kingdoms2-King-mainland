/* The survey is authoritative. Everything here is a disposable projection. */
(function(root){
 'use strict';
 const W=496,H=304,S=4,clamp=(x,a,b)=>Math.min(b,Math.max(a,x));
 const center=i=>[i%31*16+8,Math.floor(i/31)*16+8];
 const rng=seed=>()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296);
 const files=new Map(),script=root?.document?.currentScript?.src;
 function asset(key){
  if(!files.has(key)){
   const im=new Image(),path='/assets/warfield/'+key+'.webp';
   files.set(key,new Promise(resolve=>{
    const timer=root.setTimeout(()=>{files.delete(key);resolve(null);},12000);
    im.onload=()=>{root.clearTimeout(timer);resolve(im);};
    im.onerror=()=>{root.clearTimeout(timer);files.delete(key);resolve(null);};
    im.src=root.GamePaths?.asset(path)||(script?new URL('.'+path,script).href:path);
   }));
  }
  return files.get(key);
 }
 function load(keys){return Promise.all(keys.map(asset)).then(list=>list.every(Boolean)?Object.fromEntries(keys.map((k,i)=>[k,list[i]])):null);}
 function sheet(w=W,h=H,scale=S){
  const c=document.createElement('canvas');
  c.width=w*scale;c.height=h*scale;
  const g=c.getContext('2d');
  g.scale(scale,scale);
  return g;
 }
 function stamp(g,image,rect,x,y,w,h,flip=false){
  g.save();g.translate(x,y);if(flip)g.scale(-1,1);
  g.drawImage(image,...rect,-w/2,-h,w,h);g.restore();
 }
 function shade(g,x,y,w,h,alpha=.38){
  g.save();g.translate(x,y);g.scale(w,h);
  const gradient=g.createRadialGradient(0,0,0,0,0,1);
  gradient.addColorStop(0,'rgba(22,25,13,'+alpha+')');gradient.addColorStop(1,'rgba(22,25,13,0)');
  g.fillStyle=gradient;g.fillRect(-1,-1,2,2);g.restore();
 }
 function camera(){
  let scale=1,x=0,y=0;
  const set=(k,cx,cy)=>{
   scale=clamp(k,1,3);
   x=clamp(cx-W/(2*scale),0,W-W/scale);
   y=clamp(cy-H/(2*scale),0,H-H/scale);
  };
  return {set,get scale(){return scale;},get x(){return x;},get y(){return y;},
   pan(dx,dy){set(scale,x+(W/2-dx)/scale,y+(H/2-dy)/scale);},
   project(u,v){return [(u-x)*scale,(v-y)*scale];},
   pick(u,v){return {x:Math.floor((u/scale+x)/16),y:Math.floor((v/scale+y)/16)};},
   begin(g){g.save();g.beginPath();g.rect(0,0,W,H);g.clip();g.scale(scale,scale);g.translate(-x,-y);},
   end(g){g.restore();}};
 }
 function survey(field){
  if(field.survey)return field.survey;
  if(field.classes?.length!==19)return null;
  return {tiles:field.classes.flat().join(''),roads:[],crossings:[],climate:'central'};
 }
 // Sample bilinear terrain weights, not the class integer. Every cell centre
 // retains its price class. Height normals and bank falloff are shaded once.
 const fragment=`#version 300 es
 precision highp float;
 in vec2 v;
 out vec4 frag;
 uniform sampler2D grass;
 uniform sampler2D weight;
 uniform vec3 tint;
 float hash(vec2 a){return fract(sin(dot(a,vec2(51.71,937.63)))*42753.7);}
 float noise(vec2 p){
  vec2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f);
  return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);
 }
 void main(){
  vec2 p=v*vec2(31.,19.);
  float a=noise(p*1.8)-.5;
  float b=noise(p*8.)-.5;
  vec2 uv=v+vec2(a*.13+b*.05,b*.11+a*.05)/vec2(31.,19.);
  vec3 t=texture(weight,uv).rgb;
  float w=smoothstep(.335,.545,t.r+.1*a+.05*b);
  float relief=t.g*.25+noise(p*.72)*.33+a*.06;
  vec3 normal=normalize(vec3(-dFdx(relief)*32.,dFdy(relief)*32.,1.));
  float light=dot(normal,normalize(vec3(-.62,-.5,.83)));
  vec3 land=texture(grass,v).rgb*tint*clamp(.82+light*.29-t.g*.18,.53,1.2);
  land=mix(land,land*vec3(1.2,.91,.68),t.b);
  vec3 sand=mix(land,vec3(.67,.54,.32)+a*.28+b*.22,smoothstep(.18,.41,t.r));
  float wave=noise(vec2(p.x*6.,p.y*64.+sin(p.x*5.)*1.7+a*5.));
  vec3 river=mix(vec3(.18,.57,.54),vec3(.025,.26,.32),smoothstep(.45,.9,t.r));
  river+=vec3(.16,.23,.21)*(wave*.55+a*.31+b*.28)+.35*smoothstep(.83,.99,wave);
  vec3 col=mix(sand,river,w)+vec3(.57,.67,.55)*smoothstep(.18,.25,w*(1.-w))*(wave+.2);
  frag=vec4(col,1.);
 }`;
 let glState;
 function createGPU(){
  const canvas=document.createElement('canvas');
  const gl=canvas.getContext('webgl2',{alpha:false,depth:false,antialias:false,failIfMajorPerformanceCaveat:true});
  if(!gl)return null;
  const program=gl.createProgram();
  for(const [type,code] of [[gl.VERTEX_SHADER,`#version 300 es
   out vec2 v;
   void main(){vec2 a=vec2((gl_VertexID<<1)&2,gl_VertexID&2);v=vec2(a.x,1.-a.y);gl_Position=vec4(a*2.-1.,0.,1.);}`],[gl.FRAGMENT_SHADER,fragment]]){
   const shader=gl.createShader(type);gl.shaderSource(shader,code);gl.compileShader(shader);
   gl.attachShader(program,shader);gl.deleteShader(shader);
  }
  gl.linkProgram(program);
  if(!gl.getProgramParameter(program,gl.LINK_STATUS))return null;
  gl.useProgram(program);
  canvas.addEventListener('webglcontextlost',()=>{glState=null;});
  for(const [i,key] of ['grass','weight'].entries()){
   gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,gl.createTexture());
   for(const wrap of [gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T])gl.texParameteri(gl.TEXTURE_2D,wrap,gl.CLAMP_TO_EDGE);
   gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);
   gl.uniform1i(gl.getUniformLocation(program,key),i);
  }
  return {gl,program};
 }
 function gpu(g,tiles,grass,tint){
  if(glState===undefined)glState=createGPU();
  if(!glState||glState.gl.isContextLost())return false;
  const {gl,program}=glState,weights=new Uint8Array(589*4);
  tiles.forEach((v,i)=>{weights[4*i]=v==='3'?255:0;weights[4*i+1]=v==='4'?255:v==='0'?125:0;weights[4*i+2]=v==='1'?255:0;weights[4*i+3]=255;});
  gl.canvas.width=g.canvas.width;gl.canvas.height=g.canvas.height;
  gl.viewport(0,0,gl.canvas.width,gl.canvas.height);
  gl.activeTexture(gl.TEXTURE0);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,grass);
  gl.activeTexture(gl.TEXTURE1);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,31,19,0,gl.RGBA,gl.UNSIGNED_BYTE,weights);
  gl.uniform3fv(gl.getUniformLocation(program,'tint'),tint);
  gl.drawArrays(gl.TRIANGLES,0,3);
  if(gl.getError()!==gl.NO_ERROR)return false;
  g.drawImage(gl.canvas,0,0,W,H);
  return true;
 }
 function neighbors(i){
  return [i-31,i+31,i-1,i+1].filter(j=>j>=0&&j<589&&Math.abs(j%31-i%31)<=1);
 }
 function water(g,tiles,grass,random,climate){
  g.drawImage(grass,0,0,W,H);
  g.fillStyle=({steppe:'#c3a65752',dry:'#ca935e87',south:'#00823822'})[climate]||'#86681410';g.fillRect(0,0,W,H);
  const wet=tiles.flatMap((v,i)=>v==='3'?[i]:[]);
  g.lineCap='round';
  for(const [r,c] of [[11.1,'#726747'],[10.3,'#dfbf87'],[9.45,'#b3ccc0'],[9,'#449490'],[8.2,'#116473']]){
   g.fillStyle=g.strokeStyle=c;g.lineWidth=r*2;
   for(const i of wet){
    const [x,y]=center(i);
    g.beginPath();g.arc(x,y,r+.38,0,7);g.fill();
    for(const j of neighbors(i))if(j>i&&tiles[j]==='3'){
     g.beginPath();g.moveTo(x,y);g.lineTo(...center(j));g.stroke();
    }
   }
  }
  for(const i of wet){
   const [x,y]=center(i);
   for(let n=0;n<45;n++){
    g.fillStyle=n%2?'#002e3a35':'#ccfff92c';g.fillRect(x+random()*15-8,y+random()*15-8,random()*4,.42);
   }
  }
 }
 function roads(g,keys,bridges){
  const links=new Map(),occupied=new Set(keys);
  for(const i of keys){
   const [x,y]=center(i),ends=[];
   for(const j of [i-32,i-31,i-30,i-1,i+1,i+30,i+31,i+32]){
    if(!occupied.has(j)||Math.abs(j%31-i%31)>1)continue;
    const dy=Math.sign(j-i)*31;
    if([30,32].includes(Math.abs(j-i))&&(occupied.has(i+dy)||occupied.has(j-dy)))continue;
    const [u,v]=center(j);ends.push([(x+u)/2,(y+v)/2]);
   }
   links.set(i,ends);
  }
  g.lineCap='round';
  for(const [w,c] of [[6.3,'#8a67394a'],[4.4,'#b68955'],[3.8,'#d9ac70'],[2.1,'#edc585']]){
   g.strokeStyle=c;g.lineWidth=w;g.beginPath();
   for(const [i,ends] of links){
    const p=center(i);
    if(ends.length===2&&!bridges.has(i)){
     g.moveTo(...ends[0]);g.quadraticCurveTo(...p,...ends[1]);
    }else for(const q of ends){g.moveTo(...p);g.lineTo(...q);}
   }
   g.stroke();
  }
  for(const i of bridges){
   const [x,y]=center(i);
   for(const [u,v] of links.get(i)||[]){
    g.save();g.translate(x,y);g.rotate(Math.atan2(v-y,u-x));
    const len=Math.hypot(v-y,u-x);
    g.fillStyle='#502f19';g.fillRect(0,-2.7,len,5.4);
    for(let j=0;j<len;j+=1.25){g.fillStyle=j%2?'#c69761':'#cda66d';g.fillRect(j,-2.2,1.08,4.4);}
    for(const dy of [-2.55,2.15]){g.fillStyle='#ffe1a1';g.fillRect(0,dy,len,.35);}
    g.restore();
   }
  }
  return links;
 }
 const props=[[15,38,490,437],[525,32,479,444],[1020,49,505,430],[5,522,503,445],[517,516,500,450],[1023,570,510,380]];
 function bake(id,data,art,scale=S,useGPU=true){
  const g=sheet(W,H,scale),random=rng([...id].reduce((v,c)=>v*31+c.charCodeAt(0)|0,17));
  const tiles=Array.from(data.tiles),crossings=new Set(data.crossings);
  for(const i of crossings)tiles[i]='3';
  const tint=({dry:[1.12,.92,.79],steppe:[1,.98,.89],south:[.87,1.03,.92]})[data.climate]||[1,1,1];
  const accelerated=useGPU&&gpu(g,tiles,art.ground,tint);
  if(!accelerated)water(g,tiles,art.ground,random,data.climate);
  for(let i=0;i<589;i++){
   const [x,y]=center(i),tile=tiles[i];
   if(tile==='3'){
    for(let n=0;n<6;n++){
     const u=x+random()*13-7,v=y+random()*14-7;
     g.beginPath();g.moveTo(u,v);g.quadraticCurveTo(u+2,v+.56,u+2+random()*2,v-.33);
     g.lineWidth=.18+random()*.23;g.strokeStyle='#cafafa83';g.stroke();
    }
   }else if(tile==='0'||tile==='4'||tile==='1'){
    const mountain=tile==='4',shore=neighbors(i).some(j=>tiles[j]==='3');
    const k=mountain?(random()<.42?3:4):tile==='1'?5:shore?1:random()<.6?0:2;
    const size=(mountain?15:13)+random()*(mountain?14:12);
    const px=x+random()*3-1.5,py=y+6+random()*3;
    shade(g,px+3,py-2,size*.8,6,.64);
    stamp(g,art.terrain,props[k],px,py,size,size*(mountain?.82+random()*.4:.62+random()*.26),random()>.5);
   }
  }
  roads(g,data.roads,crossings);
  return {image:g.canvas,backend:accelerated?'webgl2':'canvas2d',tiles};
 }
 function create(redraw){
  let last=null,assets=null,pending=false,active=false,builds=0;
  const lens=camera();
  function get(id,data){
   active=true;
   if(last?.id===id)return last;
   if(!assets){
    if(!pending){pending=true;load(['terrain','ground']).then(a=>{assets=a;if(active&&a)redraw();});}
    return null;
   }
   lens.set(1,0,0);
   const scale=root.innerWidth<600?3:S;
   // Classic 31×19 class grids are immutable by map id. Flatten only when
   // constructing the plate, never on a camera update or cache hit.
   const board=data.classes?survey(data):data;
   if(!board)return null;
   builds++;last={id,...bake(id,board,assets,scale)};
   return last;
  }
  return {get,lens,get builds(){return builds;},reset(){last=null;active=false;lens.set(1,0,0);}};
 }
 const api={props,sheet,asset,load,stamp,shade,rng,center,neighbors,camera,create,bake,survey,roads,W,H};
 if(typeof module==='object'&&module.exports)module.exports=api;
 if(root)root.GameBattleLand=api;
})(typeof window==='object'?window:null);
