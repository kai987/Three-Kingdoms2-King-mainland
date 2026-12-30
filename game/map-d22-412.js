/* D2-2 at the 208-10 opening. The graph and all campaign state stay in
 * the scenario. Only this dated EQC chart receives the revised geometry. */
'use strict';
(function(root){
 const data=root.GameD22Data;
 if(!data)return;
 const mode=new URLSearchParams(root.location?.search||'').get('map4');
 let mask;
 function banks(outside){
  mask??=atob(data.mask);
  return (x,y)=>{
   if(x<1092||x>=1248||y<300||y>=450)return outside(x,y);
   const i=Math.floor((y-300)*8)*1248+Math.floor((x-1092)*8);
   return !!(mask.charCodeAt(i>>3)&(128>>(i&7)));
  };
 }
 // Follow the 208 river tangent out of the delta. The first offshore
 // segment previously doubled back toward the former mouth. Both voyages
 // use the same curve and the same northern fork in either direction.
 const mouthKey='995,187:1017,177';
 function outlet(){
  const start=data.lanes['964,199:995,187'].at(-1);
  const points=[start];
  function arc(b,c,d){
   const a=points.at(-1);
   for(let i=1;i<=40;i++){
    const t=i/40,u=1-t;
    points.push(a.map((v,j)=>+(u*u*u*v+3*u*u*t*b[j]+3*u*t*t*c[j]+t*t*t*d[j]).toFixed(5)));
   }
  }
  arc([1208.1,374.59],[1209.5,368.8],[1207.9,362.4]);
  arc([1205.5,352.8],[1203.8,342.5],[1208.312,336.688]);
  return points;
 }
 const offshore=outlet();
 function register(base){
  return {...base,lanes:{...base.lanes,...data.lanes,[mouthKey]:offshore},roads:{...base.roads,...data.roads}};
 }
 function ground(){
  const url='/assets/map-d22-412.webp';
  return '<image id="d22-412" x="1092" y="300" width="156" height="150" pointer-events="none" href="'+(root.GamePaths?.asset(url)||url)+'"/>';
 }
 const pair=p=>p.join(' ');
 const dist=(p,q)=>Math.hypot(p[0]-q[0],p[1]-q[1]);
 const between=(p,q,t)=>p.map((v,i)=>v+(q[i]-v)*t);
 // Sample the final fitted roads once per scene, after shared branches
 // and gates have settled. Only look for a spur on the same dry bank.
 function landings(layer,trails,water){
  const candidates=[];
  const probe=layer.ownerDocument.createElementNS(layer.namespaceURI,'path');
  for(const trail of trails)for(const part of trail.split('M')){
   if(!part||!/(?:^|[LQ ])1(?:0[89]|1[0-5])\d(?:\.\d+)? (?:39|4[0-5])\d/.test(part))continue;
   probe.setAttribute('d','M'+part);
   const length=probe.getTotalLength();
   for(let i=0;i<=Math.ceil(length*4);i++){
    const {x,y}=probe.getPointAtLength(i/4);
    if(x>1085&&x<1165&&y>390&&y<450&&!water(x,y))candidates.push([x,y]);
   }
  }
  function spur(p){
   const near=candidates.filter(q=>dist(p,q)<26).sort((u,v)=>dist(p,u)-dist(p,v));
   for(const q of near){
    const d=dist(p,q),mid=between(p,q,.5);
    for(const bend of [.13,-.13,0,.28,-.28]){
     const control=[mid[0]+bend*(q[1]-p[1]),mid[1]-bend*(q[0]-p[0])];
     let clear=true;
     for(let i=1;i<d*34;i++){
      const t=i/(d*34);
      if(water(...between(between(p,control,t),between(control,q,t),t))){clear=false;break}
     }
     if(clear)return 'M'+pair(p)+'Q'+pair(control)+' '+pair(q);
    }
   }
  }
  const names={yanjin:'延津',baima:'白馬',cangting:'倉亭'};
  for(const [id,[a,b]] of Object.entries(data.ferries)){
   const paths=[spur(a),spur(b)];
   if(!paths.every(Boolean))continue;
   const d=paths.join(''),[x,y]=between(a,b,.5);
   const angle=Math.atan2(b[1]-a[1],b[0]-a[0])*180/Math.PI;
   const piers=[a,b].map(p=>'<g transform="translate('+pair(p)+') rotate('+angle+')"><path fill="#a5753c" stroke="#52341d" stroke-width=".1" d="M-.52 -.52H.52V.52H-.52Z"/><path stroke="#efd39b" stroke-width=".09" d="M-.24 -.45V.45M0 -.45V.45M.24 -.45V.45"/></g>').join('');
   layer.insertAdjacentHTML('beforeend','<g data-ferry="'+id+'"><title>'+names[id]+'渡</title>'+
    '<path class="road-underlay" d="'+d+'"/><path class="road-line" d="'+d+'"/>'+
    '<path stroke="#ffebaa" stroke-width=".105" stroke-dasharray=".22 .2" d="M'+pair(a)+'L'+pair(b)+'"/>'+piers+
    '<g transform="translate('+x+' '+y+') rotate(-17)"><path fill="#804827" stroke="#482e1c" stroke-width=".1" d="M-1.05 -.17Q0 .02 1.05 -.24Q.62 .72 -1.05 -.17"/><path fill="#cd9c59" stroke="#724720" stroke-width=".08" d="M-.5 -.1Q-.38 -.95 .42 -.54L.54 -.1Z"/></g></g>');
  }
 }
 root.GameD22={enabled:mode!=='d22'&&mode!=='326',register,ground,banks,landings};
 if(mode!=='412'&&mode!=='326')return;
 const views=[['D2-2',1170,375,8],['延津',1098,441,24],['白馬',1108,431,24],['倉亭',1139,415,24],
              ['清河',1150,392,23],['河口',1202,378,23],['新河',1200,312,22],['魯',1170,431,24],['琅邪',1208,445,24]];
 let first=true,review=mode==='412';
 // Independent review labels avoid displacing the campaign's hit targets.
 const notes=[
  ['魏郡港','wei@811,278',-7,-2],['清河港','qinghe@873,245',7,2.4],
  ['魯港','lu@945,286',5,-4],['琅邪港','langya@1001,287',-6.2,-2],
  ['漁陽港','yuyang@117.2,39.87',-6.5,-3.6],['右北平港','youbeiping@118.72,39.7',7.6,3],
  ['延津','yanjin',-6,2],['白馬津','baima',2,5.5],['倉亭津','cangting',1,-5.6]
 ];
 function reviewMarks(svg){
  const list=[];
  for(const [label,key,dx,dy] of notes){
   const pin=data.ferries[key];
   const pt=pin?between(...pin,.5):root.GameMapRegistration.harbourRoad(key)?.position;
   if(!pt)continue;
   const w=label.length*2.5+2;
   list.push('<g transform="translate('+pair(pt)+')"><path stroke="#ffdf93" stroke-width=".16" d="M0 0L'+dx+' '+dy+'"/>'+
    '<circle r=".39" fill="#ffe29b" stroke="#4e2c13" stroke-width=".12"/>'+
    '<g transform="translate('+dx+' '+dy+')"><rect x="'+(-w/2)+'" y="-1.87" width="'+w+'" height="3.74" rx=".6" stroke="#eac075" stroke-width=".16" fill="'+(pin?'#542819':'#062925')+'"/>'+
    '<text y=".84" font-size="2.42" text-anchor="middle" fill="#ffebbc">'+label+'</text></g></g>');
  }
  svg.insertAdjacentHTML('beforeend','<g id="delta-notes" pointer-events="none" aria-hidden="true">'+list.join('')+'</g>');
 }
 const bound=new WeakMap();
 root.GameMapCanvas={scenario:'mainland208-10',bind(svg,{opening,fullWorld,action,focus}){
  if(!fullWorld||opening!==this.scenario||action)return;
  if(bound.has(svg))return bound.get(svg);
  const panel=document.createElement('div');
  panel.className='map-study';
  const picker=document.createElement('select');
  picker.id='delta-view';
  picker.setAttribute('aria-controls','world-map');
  picker.setAttribute('aria-label','定位水陸接駁');
  picker.add(new Option(mode==='412'?'4.12 巡覽':'舊圖巡覽',''));
  for(const [i,[name]] of views.entries())picker.add(new Option(name,i));
  picker.onchange=()=>{
   if(!picker.value)return;
   const [,x,y,zoom]=views[picker.value];
   focus({x,y,zoom});picker.value='';
  };
  panel.append(picker);
  let draw=()=>false;
  if(svg.querySelector('#d22-412')){
   reviewMarks(svg);
   const toggle=document.createElement('button');
   toggle.id='delta-ports';toggle.type='button';toggle.textContent='港渡';
   toggle.title='對照六港與三渡';toggle.setAttribute('aria-controls','world-map');
   let visible=true;
   const show=()=>{
    svg.toggleAttribute('data-port-review',review&&visible);
    toggle.setAttribute('aria-pressed',String(review));
   };
   toggle.onclick=()=>{review=!review;show()};show();
   panel.append(toggle);
   const notes=svg.querySelector('#delta-notes');
   draw=scale=>{
    const box=svg.viewBox.baseVal;
    const inSheet=box.width<430&&box.x<1248&&box.y<450&&box.x+box.width>1092&&box.y+box.height>300;
    if(visible!==inSheet){visible=inSheet;show()}
    notes.style.setProperty('--pin-size',Math.min(1.64,Math.max(1,5.9/scale)));
    return false;
   };
  }
  svg.after(panel);
  const api={draw,motion:{active:()=>false,reset(){},rect:()=>null,move:()=>false},
   initial:first?{x:1170,y:375,zoom:8}:null};
  first=false;bound.set(svg,api);
  return api;
 }};
})(globalThis);
