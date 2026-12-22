'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs');
const {detail}=require('../game/map-landscape.js');
const receipt=require('../game/map-source/extent.json');
for(const [projection,n,w,h] of [['eqc',6,312,300],['laea',4,338,256]]){
 let reads=0,writes=0;
 const layer={children:[],get firstChild(){return this.children[0]},
  replaceChildren(){this.children=[];writes++},append(el){this.children.push(el);writes++}};
 const ships={firstChild:null,set innerHTML(s){this.firstChild=s}};
 const air={transform:'scale(0)',getAttribute(k){return this[k]},setAttribute(k,v){this[k]=v;writes++}};
 const box={x:0,y:0,width:w,height:h};
 const svg={viewBox:{baseVal:box},dataset:{projection},
  querySelector:s=>s==='#map-detail'?layer:s==='#map-horizon'?air:ships,
  querySelectorAll:()=>{reads++;return [{getTotalLength:()=>50,getPointAtLength:()=>({x:24,y:48})}]},
  ownerDocument:{createElementNS:()=>({dataset:{},setAttribute(k,v){this[k]=v},addEventListener(){},remove(){layer.children.splice(layer.children.indexOf(this),1);writes++}})}};
 for(let row=0;row<n;row++)for(let col=0;col<n;col++){
  box.x=col*w;box.y=row*h;
  detail(svg,8);
  assert.equal(layer.children.length,1);
  assert.equal(air.transform,`translate(${box.x} ${box.y}) scale(${w} ${h*.35})`);
  const tile=layer.firstChild;
  const path='assets/map-detail/'+projection+'-'+col+'-'+row+'.webp';
  assert.equal(tile.href,'/'+path);
  assert.deepEqual([tile.x,tile.y,tile.width,tile.height],[box.x-.125,box.y-.125,w+.25,h+.25]);
  const bytes=fs.readFileSync(__dirname+'/../game/'+path);
  assert.equal(require('node:crypto').createHash('sha256').update(bytes).digest('hex'),receipt.outputs[path]);
  assert.equal(bytes.toString('ascii',12,16),'VP8X');
  assert.deepEqual([bytes.readUIntLE(24,3)+1,bytes.readUIntLE(27,3)+1],[w*8+2,h*8+2]);
  const before=writes;
  detail(svg,9);
  assert.equal(writes,before);
  assert.equal(layer.firstChild,tile);
 }
 assert.equal(reads,1);
 assert.match(ships.firstChild,/translate\(24 48\)/);
 box.x=w/2;box.y=h/2;
 detail(svg,7);
 assert.equal(layer.children.length,4);
 detail(svg,1);
 assert.equal(air.transform,'scale(0)');
 assert.equal(layer.children.length,0);
 assert.equal(reads,1);
 console.log(projection,n*n,'verified tiles, one shipping pass, no repeated writes, four-way seam and zoom-out passed');
}
